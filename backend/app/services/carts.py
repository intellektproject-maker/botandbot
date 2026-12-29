"""Guest and customer carts. A cart stores what the shopper wants, never what it costs."""
from datetime import timedelta
from typing import Any

from fastapi import Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..errors import ApiError, not_found
from ..models import Cart, CartItem, Product, ProductVariant, User, utcnow
from ..security.core import CART_COOKIE, SECURE, new_token, sha256
from . import catalog, pricing, store_settings


def _expiry(db: Session):
    return utcnow() + timedelta(days=int(store_settings.get(db, "checkout")["cart_days"]))


def find(db: Session, request: Request, user: User | None) -> Cart | None:
    if user:
        cart = db.scalar(select(Cart).where(Cart.user_id == user.id))
    else:
        token = request.cookies.get(CART_COOKIE)
        cart = db.scalar(select(Cart).where(Cart.token_hash == sha256(token))) if token else None
    return cart if cart and cart.expires_at > utcnow() else None


def ensure(db: Session, request: Request, response: Response, user: User | None) -> Cart:
    cart = find(db, request, user)
    if not cart:
        if user:
            if old := db.scalar(select(Cart).where(Cart.user_id == user.id)):
                db.delete(old)
                db.flush()
            cart = Cart(user_id=user.id, expires_at=_expiry(db))
        else:
            token = new_token()
            cart = Cart(token_hash=sha256(token), expires_at=_expiry(db))
            response.set_cookie(CART_COOKIE, token, max_age=86400 * int(store_settings.get(db, "checkout")["cart_days"]),
                                httponly=True, secure=SECURE, samesite="lax", path="/")
        db.add(cart)
        db.flush()
    cart.expires_at = _expiry(db)
    cart.reminded_at = None
    return cart


def merge_on_login(db: Session, request: Request, response: Response, user: User) -> None:
    token = request.cookies.get(CART_COOKIE)
    guest = db.scalar(select(Cart).where(Cart.token_hash == sha256(token))) if token else None
    if guest and guest.expires_at > utcnow() and guest.items:
        mine = ensure(db, request, response, user)
        for item in list(guest.items):
            _put(db, mine, item.variant, item.qty, item.kit_config, add=True, clamp=True, saved=item.saved_for_later)
        mine.coupon_code = mine.coupon_code or guest.coupon_code
    if guest:
        db.delete(guest)
    response.delete_cookie(CART_COOKIE, path="/")
    db.flush()


def _put(db: Session, cart: Cart, variant: ProductVariant, qty: int, config: list[dict] | None, *, add: bool, clamp: bool = False,
         saved: bool = False) -> CartItem:
    existing = next((i for i in cart.items if i.variant_id == variant.id and i.kit_config == config and i.saved_for_later == saved), None)
    total = qty + (existing.qty if existing and add else 0)
    if clamp:
        total = max(variant.min_qty, min(total, variant.max_qty))
    if total < variant.min_qty:
        raise ApiError(422, "min_qty", f"The minimum order for this item is {variant.min_qty}.")
    if total > variant.max_qty:
        raise ApiError(422, "max_qty", f"You can order up to {variant.max_qty} of this item online. For more, request a quotation.")
    if existing:
        existing.qty = total
        return existing
    if len(cart.items) >= 100:
        raise ApiError(422, "cart_full", "A cart can hold up to 100 different items.")
    item = CartItem(variant=variant, variant_id=variant.id, qty=total, kit_config=config, saved_for_later=saved)
    cart.items.append(item)
    return item


def sellable(db: Session, variant_id: int) -> ProductVariant:
    v = db.get(ProductVariant, variant_id)
    if not v or not v.is_active or v.product.status != "active":
        raise not_found("That product")
    return v


def add(db: Session, cart: Cart, variant_id: int, qty: int, config: list[dict] | None = None) -> CartItem:
    v = sellable(db, variant_id)
    if v.product.kind == "kit":
        config = pricing.validate_kit_config(v.product, config)
        comps = catalog.kit_components(v.product, config)
        free = catalog.kit_stock(comps, catalog.stock_map(db, [c for c, _ in comps]))
    else:
        config = None
        free = catalog.stock_map(db, [v.id]).get(v.id, 0)
    if free < v.min_qty:
        raise ApiError(409, "out_of_stock", f"{v.label} is out of stock right now.")
    item = _put(db, cart, v, qty, config, add=True)
    if item.qty > free:
        raise ApiError(409, "out_of_stock", f"Only {free} of {v.label} available, and your cart would hold {item.qty}.")
    db.flush()
    return item


def view(db: Session, cart: Cart | None, user: User | None) -> dict[str, Any]:
    cfg, loyalty = store_settings.get(db, "checkout"), store_settings.get(db, "loyalty")
    empty = {"items": [], "saved": [], "count": 0, "totals": None, "coupon_error": None, "can_checkout": False,
             "free_shipping_above": cfg["free_shipping_above"], "points": None}
    if not cart:
        return empty
    pricer = catalog.Pricer(db)
    configs = {i.id: catalog.kit_components(i.variant.product, i.kit_config) for i in cart.items if i.variant.product.kind == "kit"}
    stock = catalog.stock_map(db, [i.variant_id for i in cart.items] + [v for c in configs.values() for v, _ in c])
    parts = catalog.load_variants(db, [v for c in configs.values() for v, _ in c])
    items, saved, entries, ok = [], [], [], True
    wanted: dict[int, int] = {}
    for i in cart.items:
        v, p = i.variant, i.variant.product
        is_kit = p.kind == "kit"
        comps = configs.get(i.id, [])
        free = catalog.kit_stock(comps, stock) if is_kit else max(0, stock.get(v.id, 0))
        unit = catalog.kit_unit_price(p, comps, parts, pricer) if is_kit else pricer.unit(v, i.qty)[0]
        regular = sum(pricer.unit(parts[c])[0] * q for c, q in comps) if is_kit else v.price
        problem = None
        if p.status != "active" or not v.is_active:
            problem = "No longer available. Remove it to continue."
        elif free <= 0:
            problem = "Out of stock"
        elif i.qty > free:
            problem = f"Only {free} left"
        if not i.saved_for_later and not problem:
            for c, q in (comps if is_kit else [(v.id, 1)]):
                wanted[c] = wanted.get(c, 0) + q * i.qty
        row = {"id": i.id, "variant_id": v.id, "product_id": p.id, "name": v.label, "slug": p.slug, "sku": v.sku, "kind": p.kind, "qty": i.qty,
               "min_qty": v.min_qty, "max_qty": min(v.max_qty, max(free, v.min_qty)), "unit_price": unit, "regular_price": regular,
               "line_total": unit * i.qty, "stock": free, "problem": problem, "image": p.images[0].url if p.images else None,
               "art": p.art or p.category.art, "gst_rate": None if is_kit else p.tax_class.rate,
               "parts": [{"name": parts[c].label, "qty": q} for c, q in comps], "tiers": [
                   {"min_qty": t.min_qty, "unit_price": t.unit_price} for t in v.tiers]}
        if i.saved_for_later:
            saved.append(row)
        else:
            items.append(row)
            entries.append((v, i.qty, i.kit_config))
            ok = ok and not problem
    for c, q in wanted.items():  # the same part can be in the cart loose and inside kits
        if q > stock.get(c, 0) and ok:
            ok = False
            name = (parts.get(c) or db.get(ProductVariant, c)).label
            for row in items:
                if row["variant_id"] == c or any(x["name"] == name for x in row["parts"]):
                    row["problem"] = f"Your cart needs {q} of {name}, and {max(0, stock.get(c, 0))} are left"
    out = {**empty, "items": items, "saved": saved, "count": sum(r["qty"] for r in items), "can_checkout": ok and bool(items)}
    if entries:
        lines = pricing.build_lines(db, entries, pricer)
        try:
            totals = pricing.compute(db, lines, user=user, coupon_code=cart.coupon_code)
        except ApiError as e:
            out["coupon_error"] = e.message
            totals = pricing.compute(db, pricing.build_lines(db, entries, pricer), user=user)
        out["totals"] = pricing.totals_json(totals)
        out["coupon_code"] = cart.coupon_code
        if user and loyalty["enabled"]:
            out["points"] = {"balance": pricing.points_balance(db, user.id), "point_value": loyalty["point_value"],
                             "min_redeem": loyalty["min_redeem"], "max_redeem_pct": loyalty["max_redeem_pct"]}
    return out


def entries(cart: Cart) -> list[tuple[ProductVariant, int, list[dict] | None]]:
    return [(i.variant, i.qty, i.kit_config) for i in cart.items if not i.saved_for_later]


def products(db: Session, lines: list[pricing.Line]) -> list[tuple[Product, int]]:
    return [(ln.variant.product, ln.qty) for ln in lines]
