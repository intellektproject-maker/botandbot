"""Catalogue search on PostgreSQL: weighted full text, trigram typo tolerance, synonyms and plain-language constraints."""
import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from sqlalchemy import Float, String, and_, case, cast, exists, func, literal, literal_column, or_, select
from sqlalchemy.orm import Session

from ..india import rupees
from ..models import (
    Brand,
    Category,
    InventoryLevel,
    Product,
    ProductSpec,
    ProductVariant,
    SearchLog,
    SearchSynonym,
    SpecDefinition,
    Warehouse,
    product_tags,
)
from . import catalog

STOP = set("a an and are at best buy can cheap component components detect do find for from get good have i in india is "
           "it kit's me my need of on online or part parts please price some that the to use used want which with work "
           "works you your robot's something small new about".split())
_AMOUNT = r"(?:₹|rs\.?|inr)?\s*([\d,]+(?:\.\d+)?)\s*(k)?\b(?!\s*(?:v|ma|mah|rpm|w|kg|g|mm|cm|ohm)\b)"
_BELOW = re.compile(r"\b(?:below|under|less than|within|upto|up to|max|maximum)\s*" + _AMOUNT, re.I)
_ABOVE = re.compile(r"\b(?:above|over|more than|min|minimum|from)\s*" + _AMOUNT, re.I)
_BETWEEN = re.compile(r"\bbetween\s*" + _AMOUNT + r"\s*(?:and|to|-)\s*" + _AMOUNT, re.I)
_VOLT = re.compile(r"\b(\d+(?:\.\d+)?)\s*(?:v|volts?)\b", re.I)


@dataclass
class Parsed:
    terms: list[str] = field(default_factory=list)
    expansions: list[str] = field(default_factory=list)
    min_price: Decimal | None = None
    max_price: Decimal | None = None
    voltage: str | None = None
    text: str = ""


def _money(num: str, k: str | None) -> Decimal:
    return Decimal(num.replace(",", "")) * (1000 if k else 1)


def parse_query(db: Session, q: str) -> Parsed:
    p, rest = Parsed(), " " + q.strip().lower() + " "
    if m := _BETWEEN.search(rest):
        p.min_price, p.max_price = _money(m[1], m[2]), _money(m[3], m[4])
        rest = rest.replace(m[0], " ")
    if m := _BELOW.search(rest):
        p.max_price, rest = _money(m[1], m[2]), rest.replace(m[0], " ")
    if m := _ABOVE.search(rest):
        p.min_price, rest = _money(m[1], m[2]), rest.replace(m[0], " ")
    if m := _VOLT.search(rest):
        p.voltage, rest = m[1], rest.replace(m[0], " ")
    p.text = " ".join(rest.split())
    synonyms = {s.term: s.expansions for s in db.scalars(select(SearchSynonym))}
    for phrase, more in synonyms.items():
        if re.search(rf"\b{re.escape(phrase)}s?\b", p.text):
            p.expansions += [str(x).lower() for x in more]
    p.terms = [t for t in re.findall(r"[a-z0-9][a-z0-9.\-]*", p.text) if t not in STOP and len(t) > 1]
    return p


def _tsquery(words: list[str]) -> str:
    parts = []
    for w in dict.fromkeys(words):
        bits = [b for b in re.split(r"[^a-z0-9]+", w) if b]
        if bits:
            parts.append("(" + " & ".join(f"{b}:*" for b in bits) + ")")
    return " | ".join(parts)


def price_expr():
    """Lowest list or sale price of a product's variants. Kits are priced from their parts."""
    from ..models import KitItem
    simple = (select(func.min(func.coalesce(ProductVariant.sale_price, ProductVariant.price)))
              .where(ProductVariant.product_id == Product.id, ProductVariant.is_active).correlate(Product).scalar_subquery())
    part = ProductVariant.__table__.alias("part")
    kit = (select(func.sum(func.coalesce(part.c.sale_price, part.c.price) * KitItem.qty))
           .select_from(KitItem.__table__.join(part, part.c.id == KitItem.variant_id))
           .where(KitItem.kit_id == Product.id, KitItem.is_optional.is_(False)).correlate(Product).scalar_subquery())
    return case((Product.kind == "kit", kit * (1 - Product.kit_discount_pct / 100)), else_=simple)


def in_stock_expr():
    from ..models import KitItem
    def free(variant_col):
        return (select(func.coalesce(func.sum(InventoryLevel.on_hand - InventoryLevel.reserved), 0)).join(Warehouse)
                .where(InventoryLevel.variant_id == variant_col, Warehouse.is_active).scalar_subquery())
    simple = exists().where(ProductVariant.product_id == Product.id, ProductVariant.is_active,
                            free(ProductVariant.id) >= ProductVariant.min_qty)
    short = exists().where(KitItem.kit_id == Product.id, KitItem.is_optional.is_(False), free(KitItem.variant_id) < KitItem.qty)
    return case((Product.kind == "kit", ~short), else_=simple)


def reindex(db: Session, product: Product) -> None:
    db.flush()
    tree = catalog.category_tree(db)
    cats = " ".join(c.name for c in catalog.ancestors(tree, product.category_id))
    brand = db.get(Brand, product.brand_id).name if product.brand_id else ""
    tags = " ".join(t.name for t in product.tags)
    skus = " ".join(v.sku for v in product.variants)
    specs = " ".join(f"{db.get(SpecDefinition, s.definition_id).label} {s.value}" for s in product.specs)
    plain = re.sub(r"<[^>]+>", " ", product.description)
    a = f"{product.name} {product.model_number} {skus} {brand}"
    b = f"{cats} {tags}"
    product.search_text = f"{a} {b}".lower()[:1500]

    def vec(text: str, weight: str):
        return func.setweight(func.to_tsvector("english", func.unaccent(text)), literal_column(f"'{weight}'::\"char\""))
    product.search_vector = (vec(a, "A").op("||")(vec(b, "B")).op("||")(vec(f"{product.short_description} {specs}", "C"))
                             .op("||")(vec(f"{plain} {product.compatibility}", "D")))
    db.flush()


def search(db: Session, *, q: str = "", category: str | None = None, brand: list[str] | None = None,
           tag: str | None = None, collection: str | None = None, kind: str | None = None, min_price: Decimal | None = None,
           max_price: Decimal | None = None, in_stock: bool = False, min_rating: float | None = None,
           on_offer: bool = False, voltage: str | None = None, current: str | None = None,
           origin: list[str] | None = None, specs: dict[str, list[str]] | None = None, sort: str = "relevance", page: int = 1, per_page: int = 24,
           log_for: Any = None, facets: bool = True) -> dict[str, Any]:
    where: list[Any] = [Product.status == "active"]
    price, parsed, score = price_expr(), None, literal(0.0)
    applied: dict[str, Any] = {}

    if q.strip():
        parsed = parse_query(db, q[:200])
        min_price = min_price if min_price is not None else parsed.min_price
        max_price = max_price if max_price is not None else parsed.max_price
        if parsed.voltage:
            applied["voltage"] = parsed.voltage
        words = parsed.terms + parsed.expansions
        if words:
            tsq = func.to_tsquery("english", _tsquery(words))
            strict = func.to_tsquery("english", _tsquery(parsed.terms).replace(" | ", " & ")) if parsed.terms else tsq
            similarity = func.word_similarity(" ".join(parsed.terms), Product.search_text) if parsed.terms else literal(0.0)
            code = q.strip().lower()
            is_code = or_(func.lower(Product.model_number) == code, exists().where(
                ProductVariant.product_id == Product.id, func.lower(ProductVariant.sku) == code))
            # One close typo match per term, so "ardunio" and "ultrasnic" still land.
            fuzzy = [literal(t).op("<%")(Product.search_text) for t in parsed.terms if len(t) > 3]
            where.append(or_(Product.search_vector.op("@@")(tsq), is_code, *fuzzy))
            score = (func.ts_rank_cd(Product.search_vector, tsq) + similarity * 2
                     + case((Product.search_vector.op("@@")(strict), 4.0), else_=0.0)
                     + case((is_code, 100.0), else_=0.0)
                     + case((func.lower(Product.name).like("%" + parsed.text.replace("%", "") + "%"), 3.0), else_=0.0)
                     + cast(func.least(Product.sold_count, 100), Float) / 400)
        if parsed.voltage:
            v = re.escape(parsed.voltage)
            near = Product.voltage.op("~*")(rf"(^|[^0-9.]){v}\s*v?([^0-9.]|$)")
            low, high = _elec("supply_min_v"), _elec("supply_max_v")
            fits = or_(near, and_(low <= float(parsed.voltage), high >= float(parsed.voltage)))
            score = score + case((fits, 5.0), else_=0.0)
            if words:
                where.append(or_(fits, Product.voltage == ""))
            else:
                where.append(fits)

    if category:
        tree = catalog.category_tree(db)
        node = next((c for c in tree.values() if c.slug == category), None)
        where.append(Product.category_id.in_(catalog.descendants(tree, node.id)) if node else literal(False))
    if tag:
        from ..models import Tag
        where.append(Product.id.in_(select(product_tags.c.product_id).join(Tag).where(Tag.slug == tag)))
    if collection:
        from ..models import Collection, collection_products
        where.append(Product.id.in_(select(collection_products.c.product_id).join(Collection)
                                    .where(Collection.slug == collection, Collection.is_active)))
    if kind:
        where.append(Product.kind == kind)
    if on_offer:
        where.append(_on_offer(db))
    base = list(where)  # facets describe the result set before the shopper narrows it

    if brand:
        where.append(Product.brand_id.in_(select(Brand.id).where(Brand.slug.in_(brand))))
    if min_price is not None:
        where.append(price >= min_price)
        applied["min_price"] = min_price
    if max_price is not None:
        where.append(price <= max_price)
        applied["max_price"] = max_price
    if in_stock:
        where.append(in_stock_expr())
    if min_rating:
        where.append(Product.rating_avg >= min_rating)
    if voltage:
        where.append(Product.voltage == voltage)
    if current:
        where.append(Product.current == current)
    if origin:  # Legal Metrology (Packaged Commodities) Rules 2011, rule 6(10A): shoppers can filter and sort by country of origin
        where.append(func.lower(Product.country_of_origin).in_([o.strip().lower()[:60] for o in origin[:20]]))
    for key, values in (specs or {}).items():
        where.append(exists().where(ProductSpec.product_id == Product.id, ProductSpec.definition_id == SpecDefinition.id,
                                    SpecDefinition.key == key, ProductSpec.value.in_(values)))

    order = {"newest": [Product.published_at.desc().nulls_last()], "price_asc": [price.asc()], "price_desc": [price.desc()],
             "popularity": [Product.sold_count.desc()],
             "origin": [case((Product.country_of_origin == "", 1), else_=0), func.lower(Product.country_of_origin), Product.name],
             "rating": [Product.rating_avg.desc(), Product.rating_count.desc()]}.get(
        sort, [score.desc(), Product.sold_count.desc()])
    total = db.scalar(select(func.count()).select_from(Product).where(*where)) or 0
    ids = list(db.scalars(select(Product.id).where(*where).order_by(*order, Product.id)
                          .limit(per_page).offset((page - 1) * per_page)))
    if q.strip() and page == 1 and log_for is not False:
        db.add(SearchLog(query=" ".join(q.lower().split())[:200], result_count=total,
                         user_id=getattr(log_for, "id", None)))
        db.commit()
    return {"items": catalog.cards(db, catalog.fetch_products(db, ids)), "total": total, "page": page,
            "per_page": per_page, "pages": -(-total // per_page), "understood": applied,
            "facets": _facets(db, base, price) if facets else None}


def _elec(key: str):
    return cast(func.nullif(Product.electrical[key].astext, ""), Float)


def _on_offer(db: Session):
    now_ids = []
    promos = catalog.active_promotions(db)
    tree = catalog.category_tree(db) if any(p.category_id for p in promos) else {}
    for p in promos:
        if p.product_id:
            now_ids.append(Product.id == p.product_id)
        elif p.category_id:
            now_ids.append(Product.category_id.in_(catalog.descendants(tree, p.category_id)))
        else:
            return literal(True)
    sale = exists().where(ProductVariant.product_id == Product.id, ProductVariant.is_active,
                          ProductVariant.sale_price < ProductVariant.price)
    return or_(sale, and_(Product.kind == "kit", Product.kit_discount_pct > 0), *now_ids)


def _facets(db: Session, where: list, price) -> dict[str, Any]:
    ids = select(Product.id).where(*where).scalar_subquery()
    brands = db.execute(select(Brand.slug, Brand.name, func.count()).join(Product, Product.brand_id == Brand.id)
                        .where(*where).group_by(Brand.id).order_by(func.count().desc(), Brand.name).limit(30)).all()
    cats = db.execute(select(Category.slug, Category.name, func.count()).join(Product, Product.category_id == Category.id)
                      .where(*where).group_by(Category.id).order_by(func.count().desc(), Category.name).limit(30)).all()
    lo, hi = db.execute(select(func.min(price), func.max(price)).select_from(Product).where(*where)).one()

    def column(col):
        rows = db.execute(select(col, func.count()).where(*where, col != "").group_by(col)
                          .order_by(func.count().desc()).limit(20)).all()
        return [{"value": v, "count": c} for v, c in rows]
    rows = db.execute(select(SpecDefinition.key, SpecDefinition.label, SpecDefinition.unit, ProductSpec.value, func.count())
                      .join(ProductSpec, ProductSpec.definition_id == SpecDefinition.id)
                      .where(SpecDefinition.is_filterable, ProductSpec.product_id.in_(ids))
                      .group_by(SpecDefinition.id, ProductSpec.value)
                      .order_by(SpecDefinition.position, func.count().desc(), cast(ProductSpec.value, String))).all()
    spec: dict[str, dict] = {}
    for key, label, unit, value, count in rows:
        entry = spec.setdefault(key, {"key": key, "label": label, "unit": unit, "values": []})
        if len(entry["values"]) < 15:
            entry["values"].append({"value": value, "count": count})
    return {"brands": [{"slug": s, "name": n, "count": c} for s, n, c in brands],
            "categories": [{"slug": s, "name": n, "count": c} for s, n, c in cats],
            "price": {"min": rupees(lo or 0), "max": rupees(hi or 0)}, "voltage": column(Product.voltage), "current": column(Product.current), "origins": column(Product.country_of_origin),
            "specs": list(spec.values())}


def suggest(db: Session, q: str) -> dict[str, Any]:
    q = q.strip()[:80]
    if len(q) < 2:
        return {"products": [], "categories": [], "queries": []}
    found = search(db, q=q, per_page=6, log_for=False, facets=False)
    like = "%" + q.replace("%", "").replace("_", "") + "%"
    cats = db.execute(select(Category.name, Category.slug).where(Category.is_active, Category.name.ilike(like)).limit(4)).all()
    queries = db.scalars(select(SearchLog.query).where(SearchLog.query.like(like.lower()), SearchLog.result_count > 0)
                         .group_by(SearchLog.query).having(func.count() > 2).order_by(func.count().desc()).limit(4))
    return {"products": found["items"], "categories": [{"name": n, "slug": s} for n, s in cats], "queries": list(queries)}
