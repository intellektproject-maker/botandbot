"""Read side of the catalogue: serialisers, stock, promotions and effective prices."""
import re
from collections import defaultdict
from collections.abc import Iterable
from decimal import Decimal
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from ..india import rupees
from ..models import (
    Category,
    InventoryLevel,
    KitItem,
    Product,
    ProductLink,
    ProductVariant,
    Promotion,
    Warehouse,
    utcnow,
)

PRODUCT_LOAD = (selectinload(Product.specs), selectinload(Product.documents), selectinload(Product.tags),
                selectinload(Product.kit_items).joinedload(KitItem.variant))


def stock_map(db: Session, variant_ids: Iterable[int]) -> dict[int, int]:
    ids = list(set(variant_ids))
    if not ids:
        return {}
    rows = db.execute(select(InventoryLevel.variant_id, func.sum(InventoryLevel.on_hand - InventoryLevel.reserved))
                      .join(Warehouse).where(InventoryLevel.variant_id.in_(ids), Warehouse.is_active)
                      .group_by(InventoryLevel.variant_id)).all()
    return defaultdict(int, {v: int(q) for v, q in rows})


def active_promotions(db: Session) -> list[Promotion]:
    now = utcnow()
    return list(db.scalars(select(Promotion).where(Promotion.is_active, Promotion.starts_at <= now, Promotion.ends_at > now)))


def category_tree(db: Session) -> dict[int, Category]:
    return {c.id: c for c in db.scalars(select(Category))}


def ancestors(tree: dict[int, Category], category_id: int) -> list[Category]:
    chain, seen = [], set()
    while category_id in tree and category_id not in seen:
        seen.add(category_id)
        chain.insert(0, tree[category_id])
        category_id = tree[category_id].parent_id or 0
    return chain


def descendants(tree: dict[int, Category], category_id: int) -> set[int]:
    found = {category_id}
    grew = True
    while grew:
        more = {c.id for c in tree.values() if c.parent_id in found} - found
        grew = bool(more)
        found |= more
    return found


class Pricer:
    """Resolves the unit price a customer pays for a variant at a quantity. One instance per request."""

    def __init__(self, db: Session):
        self.promotions = active_promotions(db)
        self.tree = category_tree(db) if any(p.category_id for p in self.promotions) else {}

    def unit(self, v: ProductVariant, qty: int = 1) -> tuple[Decimal, Promotion | None]:
        base = v.sale_price if v.sale_price is not None else v.price
        for tier in v.tiers:
            if qty >= tier.min_qty:
                base = min(base, tier.unit_price)
        best, applied = base, None
        for p in self.promotions:
            if qty < p.min_qty or not self._matches(p, v.product):
                continue
            off = base * p.value / 100 if p.kind == "percent" else p.value
            candidate = max(rupees(base - off), Decimal(0))
            if candidate < best:
                best, applied = candidate, p
        return best, applied

    def _matches(self, p: Promotion, product: Product) -> bool:
        if p.product_id:
            return p.product_id == product.id
        if p.category_id:
            return any(c.id == p.category_id for c in ancestors(self.tree, product.category_id))
        return True


def kit_components(kit: Product, config: list[dict] | None = None) -> list[tuple[int, int]]:
    """(variant_id, qty per kit). With no configuration, the kit ships its required parts."""
    if config is None:
        return [(i.variant_id, i.qty) for i in kit.kit_items if not i.is_optional]
    return [(int(c["variant_id"]), int(c["qty"])) for c in config]


def kit_unit_price(kit: Product, components: list[tuple[int, int]], variants: dict[int, ProductVariant],
                   pricer: Pricer) -> Decimal:
    total = sum((pricer.unit(variants[v], 1)[0] * q for v, q in components), Decimal(0))
    return rupees(total * (1 - kit.kit_discount_pct / 100))


def kit_stock(components: list[tuple[int, int]], stock: dict[int, int]) -> int:
    return max(0, min((stock.get(v, 0) // q for v, q in components), default=0))


def load_variants(db: Session, ids: Iterable[int]) -> dict[int, ProductVariant]:
    ids = list(set(ids))
    return {v.id: v for v in db.scalars(select(ProductVariant).where(ProductVariant.id.in_(ids)))} if ids else {}


def key_specs(p: Product, n: int = 3) -> list[dict[str, str]]:
    """The few facts that decide between two parts. Bare numbers stay out, because they mean nothing without their label."""
    if p.kind == "kit":
        n_parts = sum(1 for i in p.kit_items if not i.is_optional)
        return [{"label": "In the kit", "value": f"{n_parts} parts"}]
    facts = [{"label": "Voltage", "value": p.voltage}] if p.voltage else []
    seen = {p.voltage.replace(" ", "")}
    for s in sorted(p.specs, key=lambda s: s.definition.position):
        value = f"{s.value} {s.definition.unit}".strip()
        if p.voltage and re.fullmatch(r"[\d. to-]+V", value):
            continue  # the voltage is already there
        if re.search("[A-Za-z]", value) and len(value) <= 24 and value.replace(" ", "") not in seen:
            seen.add(value.replace(" ", ""))
            facts.append({"label": s.definition.label, "value": value})
    return facts[:n]


def card(p: Product, pricer: Pricer, stock: dict[int, int]) -> dict[str, Any]:
    """Compact product shape used by grids, search and carousels."""
    live = [v for v in p.variants if v.is_active] or list(p.variants)
    if not live:
        return {}
    if p.kind == "kit":
        v, comps = live[0], kit_components(p)
        variants = {i.variant_id: i.variant for i in p.kit_items}
        price, promo = kit_unit_price(p, comps, variants, pricer), None
        regular = rupees(sum((pricer.unit(variants[i])[0] * q for i, q in comps), Decimal(0)))  # the parts bought one by one today
        available = kit_stock(comps, stock)
    else:
        v = min(live, key=lambda x: (stock.get(x.id, 0) <= 0, pricer.unit(x)[0]))
        price, promo = pricer.unit(v)
        regular, available = v.price, sum(max(0, stock.get(x.id, 0)) for x in live)
    return {
        "id": p.id, "name": p.name, "slug": p.slug, "kind": p.kind, "sku": v.sku, "variant_id": v.id,
        "variant_count": len(live), "brand": p.brand.name if p.brand else None,
        "category": {"name": p.category.name, "slug": p.category.slug},
        "short_description": p.short_description, "image": p.images[0].url if p.images else None,
        "image_2": p.images[1].url if len(p.images) > 1 else None, "key_specs": key_specs(p),
        "image_alt": (p.images[0].alt if p.images else "") or p.name, "art": p.art or p.category.art,
        "price": price, "regular_price": regular,
        "discount_pct": int((1 - price / regular) * 100) if regular > price else 0,
        "promo_label": promo.label if promo else None, "promo_ends_at": promo.ends_at if promo else None,
        "stock": available, "in_stock": available >= v.min_qty, "low_stock": 0 < available <= v.low_stock_threshold,
        "min_qty": v.min_qty, "max_qty": v.max_qty, "voltage": p.voltage, "current": p.current,
        "rating": p.rating_avg, "rating_count": p.rating_count, "is_new": bool(
            p.published_at and (utcnow() - p.published_at).days < 30), "is_demo": p.is_demo,
    }


def _stock_ids(products: Iterable[Product]) -> list[int]:
    ids = []
    for p in products:
        ids += [i.variant_id for i in p.kit_items] if p.kind == "kit" else [v.id for v in p.variants]
    return ids


def cards(db: Session, products: list[Product], pricer: Pricer | None = None) -> list[dict]:
    pricer = pricer or Pricer(db)
    stock = stock_map(db, _stock_ids(products))
    return [c for c in (card(p, pricer, stock) for p in products) if c]


def fetch_products(db: Session, ids: list[int], active_only: bool = True) -> list[Product]:
    """Products in the order of ids, with what a card needs already loaded."""
    if not ids:
        return []
    stmt = select(Product).where(Product.id.in_(ids)).options(
        selectinload(Product.specs),
        selectinload(Product.kit_items).joinedload(KitItem.variant).joinedload(ProductVariant.product))
    if active_only:
        stmt = stmt.where(Product.status == "active")
    found = {p.id: p for p in db.scalars(stmt).unique()}
    return [found[i] for i in ids if i in found]


def detail(db: Session, p: Product) -> dict[str, Any]:
    pricer = Pricer(db)
    stock = stock_map(db, _stock_ids([p]) + [a for i in p.kit_items for a in i.alternatives])
    tree = category_tree(db)
    data = card(p, pricer, stock)
    links: dict[str, list[int]] = defaultdict(list)
    for link in db.scalars(select(ProductLink).where(ProductLink.product_id == p.id)):
        links[link.kind].append(link.target_id)
    related = links["related"] or list(db.scalars(select(Product.id).where(
        Product.category_id == p.category_id, Product.id != p.id, Product.status == "active")
        .order_by(Product.sold_count.desc(), Product.id).limit(8)))
    bought = links["bundle"] or bought_together(db, p.id)

    def some(ids: list[int]) -> list[dict]:
        return cards(db, fetch_products(db, ids[:8]), pricer)

    data.update({
        "description": p.description, "video_url": p.video_url, "model_number": p.model_number,
        "brand_slug": p.brand.slug if p.brand else None, "power_rating": p.power_rating, "dimensions": p.dimensions,
        "weight": p.weight, "material": p.material, "compatibility": p.compatibility,
        "package_contents": p.package_contents, "pin_configuration": p.pin_configuration, "sample_code": p.sample_code,
        "manufacturer": p.manufacturer, "country_of_origin": p.country_of_origin, "importer": p.importer, "net_quantity": p.net_quantity, "warranty": p.warranty,
        "hsn_code": p.hsn_code, "gst_rate": p.tax_class.rate, "shipping_class": p.shipping_class,
        "images": [{"url": i.url, "alt": i.alt or p.name} for i in p.images],
        "documents": [{"kind": d.kind, "title": d.title, "url": d.url} for d in p.documents],
        "tags": [{"name": t.name, "slug": t.slug} for t in p.tags],
        "specs": [{"key": s.definition.key, "label": s.definition.label, "value": s.value, "unit": s.definition.unit,
                   "group": s.definition.group}
                  for s in sorted(p.specs, key=lambda s: (s.definition.group, s.definition.position))],
        "breadcrumb": [{"name": c.name, "slug": c.slug} for c in ancestors(tree, p.category_id)],
        "variants": [{
            "id": v.id, "sku": v.sku, "title": v.title, "options": v.options, "price": pricer.unit(v)[0],
            "regular_price": v.price, "stock": max(0, stock.get(v.id, 0)), "min_qty": v.min_qty, "max_qty": v.max_qty,
            "tiers": [{"min_qty": t.min_qty, "unit_price": min(t.unit_price, pricer.unit(v, t.min_qty)[0])}
                      for t in v.tiers],
        } for v in p.variants if v.is_active],
        "kit": kit_detail(db, p, pricer, stock) if p.kind == "kit" else None,
        "related": some(related), "accessories": some(links["accessory"]), "bought_together": some(bought)[:3],
        "replacements": some(links["replacement"]), "seo_title": p.seo_title, "seo_description": p.seo_description,
        "updated_at": p.updated_at,
    })
    if p.kind == "kit":  # a kit has no price or stock of its own, so its one variant repeats what the parts add up to
        data["variants"][0].update({k: data[k] for k in ("price", "regular_price", "stock")})
    return data


def kit_detail(db: Session, p: Product, pricer: Pricer, stock: dict[int, int]) -> dict:
    alts = load_variants(db, [a for i in p.kit_items for a in i.alternatives])

    def option(v: ProductVariant) -> dict:
        return {"variant_id": v.id, "name": v.label, "sku": v.sku, "slug": v.product.slug, "price": pricer.unit(v)[0],
                "stock": max(0, stock.get(v.id, 0)), "art": v.product.art or v.product.category.art,
                "image": v.product.images[0].url if v.product.images else None}

    return {"discount_pct": p.kit_discount_pct, "items": [{
        **option(i.variant), "qty": i.qty, "max_qty": i.max_qty, "is_optional": i.is_optional, "note": i.note,
        "alternatives": [option(alts[a]) for a in i.alternatives if a in alts and alts[a].is_active
                         and alts[a].product.status == "active"],
    } for i in p.kit_items]}


def bought_together(db: Session, product_id: int, limit: int = 3) -> list[int]:
    """Real co-purchases from paid orders."""
    from ..models import Order, OrderItem
    a, b = OrderItem.__table__.alias("a"), OrderItem.__table__.alias("b")
    rows = db.execute(select(b.c.product_id, func.count()).select_from(
        a.join(b, a.c.order_id == b.c.order_id).join(Order.__table__, Order.id == a.c.order_id))
        .where(a.c.product_id == product_id, b.c.product_id != product_id, b.c.product_id.is_not(None),
               or_(Order.payment_status == "paid", Order.payment_method == "cod"))
        .group_by(b.c.product_id).order_by(func.count().desc()).limit(limit)).all()
    return [r[0] for r in rows]


def get_product(db: Session, slug: str, active_only: bool = True) -> Product | None:
    stmt = select(Product).where(Product.slug == slug).options(*PRODUCT_LOAD, joinedload(Product.category))
    if active_only:
        stmt = stmt.where(Product.status == "active")
    return db.scalars(stmt).unique().first()
