"""The only place an order total is calculated. The browser never supplies a price."""
from dataclasses import dataclass, field
from decimal import ROUND_DOWN, Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..india import UT_WITHOUT_LEGISLATURE, inr, rupees
from ..models import Coupon, CouponRedemption, LoyaltyTransaction, Order, Product, ProductVariant, User, utcnow
from . import catalog, store_settings

ZERO = Decimal(0)


@dataclass
class Line:
    """One physical SKU. A kit becomes one line per component, so HSN, GST, stock and weight stay correct."""
    variant: ProductVariant
    qty: int
    list_price: Decimal
    unit_price: Decimal
    kit_name: str = ""
    discount: Decimal = ZERO
    taxable: Decimal = ZERO
    tax: Decimal = ZERO

    @property
    def gross(self) -> Decimal:
        return rupees(self.unit_price * self.qty)

    @property
    def total(self) -> Decimal:
        return self.gross - self.discount


@dataclass
class Totals:
    lines: list[Line]
    items_total: Decimal = ZERO
    coupon: Coupon | None = None
    coupon_discount: Decimal = ZERO
    points: int = 0
    points_discount: Decimal = ZERO
    shipping: Decimal = ZERO
    shipping_before_offer: Decimal = ZERO
    cod_fee: Decimal = ZERO
    tax: Decimal = ZERO
    grand_total: Decimal = ZERO
    breakup: dict[str, Any] = field(default_factory=dict)
    savings: Decimal = ZERO


def validate_kit_config(kit: Product, config: list[dict] | None) -> list[dict] | None:
    """Accept only parts this kit offers, within the quantities staff allowed, with every required slot filled."""
    if config is None:
        return None
    chosen: dict[int, int] = {}
    for c in config:
        try:
            vid, qty = int(c["variant_id"]), int(c["qty"])
        except (KeyError, TypeError, ValueError):
            raise ApiError(422, "bad_kit", "That kit configuration is not valid.") from None
        if qty > 0:
            chosen[vid] = chosen.get(vid, 0) + qty
    used: set[int] = set()
    for item in kit.kit_items:
        slot = {item.variant_id, *[int(a) for a in item.alternatives]} - used
        picks = [v for v in chosen if v in slot]
        if len(picks) > 1:
            raise ApiError(422, "bad_kit", f"Choose one option for {item.variant.label}.")
        if not picks and not item.is_optional:
            raise ApiError(422, "bad_kit", f"This kit needs {item.variant.label} or one of its alternatives.")
        if picks:
            qty = chosen[picks[0]]
            if qty > item.max_qty or (qty < item.qty and not item.is_optional):
                raise ApiError(422, "bad_kit",
                               f"Quantity for {item.variant.label} must be between {item.qty} and {item.max_qty}.")
            used.add(picks[0])
    if set(chosen) - used:
        raise ApiError(422, "bad_kit", "That kit contains a part it does not support.")
    return [{"variant_id": v, "qty": q} for v, q in chosen.items()]


def build_lines(db: Session, entries: list[tuple[ProductVariant, int, list[dict] | None]],
                pricer: catalog.Pricer | None = None) -> list[Line]:
    pricer = pricer or catalog.Pricer(db)
    lines: list[Line] = []
    for variant, qty, config in entries:
        product = variant.product
        if product.kind == "kit":
            comps = catalog.kit_components(product, config)
            parts = catalog.load_variants(db, [v for v, _ in comps])
            factor = 1 - product.kit_discount_pct / 100
            kit_lines = [Line(parts[v], q * qty, parts[v].price, pricer.unit(parts[v], 1)[0] * factor, product.name)
                         for v, q in comps]
            # Land exactly on the advertised kit price; the largest line absorbs the rounding paise.
            target = catalog.kit_unit_price(product, comps, parts, pricer) * qty
            drift = target - sum((ln.gross for ln in kit_lines), ZERO)
            if drift and kit_lines:
                biggest = max(kit_lines, key=lambda ln: ln.gross)
                biggest.unit_price = (biggest.gross + drift) / biggest.qty
            lines += kit_lines
        else:
            lines.append(Line(variant, qty, variant.price, pricer.unit(variant, qty)[0]))
    return lines


def _allocate(amount: Decimal, lines: list[Line]) -> None:
    """Spread a discount over lines in proportion to value, to the paisa."""
    base = sum((ln.total for ln in lines), ZERO)
    if amount <= 0 or base <= 0:
        return
    left = min(amount, base)
    amount = left
    for ln in lines[:-1]:
        share = min((amount * ln.total / base).quantize(Decimal("0.01"), ROUND_DOWN), ln.total)
        ln.discount += share
        left -= share
    for ln in reversed(lines):
        take = min(left, ln.total)
        ln.discount += take
        left -= take
        if left <= 0:
            break


def check_coupon(db: Session, code: str, lines: list[Line], user: User | None, email: str | None,
                 lock: bool = False) -> tuple[Coupon, list[Line], Decimal]:
    def no(message: str) -> ApiError:
        return ApiError(422, "coupon_invalid", message)

    stmt = select(Coupon).where(func.upper(Coupon.code) == code.strip().upper())
    c = db.scalars(stmt.with_for_update().execution_options(populate_existing=True) if lock else stmt).first()
    now = utcnow()
    if not c or not c.is_active or (c.starts_at and c.starts_at > now):
        raise no("That coupon code is not valid.")
    if c.ends_at and c.ends_at <= now:
        raise no("That coupon has expired.")
    if c.usage_limit is not None and c.used_count >= c.usage_limit:
        raise no("That coupon has been fully used.")
    tree = catalog.category_tree(db) if c.category_id else {}
    allowed = catalog.descendants(tree, c.category_id) if c.category_id else None
    eligible = [ln for ln in lines if (not c.product_id or ln.variant.product_id == c.product_id)
                and (allowed is None or ln.variant.product.category_id in allowed)]
    if not eligible:
        raise no("That coupon does not apply to anything in your cart.")
    subtotal = sum((ln.gross for ln in lines), ZERO)
    if subtotal < c.min_order:
        raise no(f"Add {inr(c.min_order - subtotal)} more to use this coupon.")
    email = (user.email if user else email or "").lower()
    if c.first_order_only or c.per_customer_limit is not None:
        if email:
            if c.first_order_only and db.scalar(select(Order.id).where(
                    func.lower(Order.email) == email,
                    Order.status.not_in(["pending_payment", "payment_failed", "cancelled"])).limit(1)):
                raise no("That coupon is for first orders only.")
            used = db.scalar(select(func.count()).select_from(CouponRedemption).where(
                CouponRedemption.coupon_id == c.id, CouponRedemption.email == email, CouponRedemption.status != "released"))
            if c.per_customer_limit is not None and used >= c.per_customer_limit:
                raise no("You have already used this coupon.")
    base = sum((ln.total for ln in eligible), ZERO)
    amount = ZERO
    if c.kind == "percent":
        amount = rupees(base * c.value / 100)
    elif c.kind == "fixed":
        amount = c.value
    if c.max_discount is not None:
        amount = min(amount, c.max_discount)
    return c, eligible, min(amount, base)


def points_balance(db: Session, user_id: int) -> int:
    return db.scalar(select(func.coalesce(func.sum(LoyaltyTransaction.points), 0))
                     .where(LoyaltyTransaction.user_id == user_id)) or 0


def split_tax(tax: Decimal, seller_state: str, place_of_supply: str) -> dict[str, Decimal]:
    if seller_state != place_of_supply:
        return {"cgst": ZERO, "sgst": ZERO, "igst": tax}
    return {"cgst": tax / 2, "sgst": tax / 2, "igst": ZERO}


def included_tax(amount: Decimal, rate: Decimal) -> tuple[Decimal, Decimal]:
    """(taxable value, tax) inside a GST-inclusive amount. The tax is always an even number of paise, so CGST equals SGST."""
    tax = 2 * rupees(amount * rate / (2 * (100 + rate)))
    return amount - tax, tax


def compute(db: Session, lines: list[Line], *, user: User | None = None, email: str | None = None,
            coupon_code: str | None = None, state_code: str | None = None, shipping_quote: Decimal | None = None,
            free_shipping_eligible: bool = True, payment_method: str = "razorpay", redeem_points: int = 0,
            lock_coupon: bool = False) -> Totals:
    cfg, seller = store_settings.get(db, "checkout"), store_settings.get(db, "seller")
    t = Totals(lines=lines, items_total=sum((ln.gross for ln in lines), ZERO))
    t.savings = sum((max(ZERO, ln.list_price * ln.qty - ln.gross) for ln in lines), ZERO)
    if coupon_code:
        t.coupon, eligible, amount = check_coupon(db, coupon_code, lines, user, email, lock_coupon)
        _allocate(amount, eligible)
        t.coupon_discount = sum((ln.discount for ln in lines), ZERO)
    if redeem_points:
        loyalty = store_settings.get(db, "loyalty")
        if not user or not loyalty["enabled"]:
            raise ApiError(422, "points_unavailable", "Sign in to use reward points.")
        if redeem_points < loyalty["min_redeem"]:
            raise ApiError(422, "points_minimum", f"Redeem at least {loyalty['min_redeem']} points.")
        if redeem_points > points_balance(db, user.id):
            raise ApiError(422, "points_balance", "You do not have that many reward points.")
        value = Decimal(str(loyalty["point_value"]))
        cap = (t.items_total - t.coupon_discount) * Decimal(str(loyalty["max_redeem_pct"])) / 100
        t.points = min(redeem_points, int(cap / value)) if value else 0
        before = sum((ln.discount for ln in lines), ZERO)
        _allocate(rupees(t.points * value), lines)
        t.points_discount = sum((ln.discount for ln in lines), ZERO) - before
    goods = sum((ln.total for ln in lines), ZERO)
    if shipping_quote is not None:
        t.shipping = t.shipping_before_offer = rupees(shipping_quote)
        threshold = Decimal(str(cfg["free_shipping_above"]))
        if (t.coupon and t.coupon.kind == "free_shipping") or (free_shipping_eligible and threshold and goods >= threshold):
            t.shipping = ZERO
    if payment_method == "cod":
        t.cod_fee = rupees(Decimal(str(cfg["cod_fee"])))
    rates: dict[str, dict[str, Decimal]] = {}

    def tally(rate: Decimal, taxable: Decimal, tax: Decimal) -> None:
        row = rates.setdefault(f"{rate:.2f}", {"taxable": ZERO, "tax": ZERO})
        row["taxable"] += taxable
        row["tax"] += tax
    for ln in lines:
        rate = ln.variant.product.tax_class.rate
        ln.taxable, ln.tax = included_tax(ln.total, rate)
        tally(rate, ln.taxable, ln.tax)
    extras = t.shipping + t.cod_fee
    ship_rate = Decimal(str(cfg["shipping_gst_rate"]))
    ship_taxable, ship_tax = included_tax(extras, ship_rate)
    if extras:
        tally(ship_rate, ship_taxable, ship_tax)
    t.tax = sum((r["tax"] for r in rates.values()), ZERO)
    t.grand_total = goods + extras
    place = state_code or seller["state_code"]
    split = split_tax(t.tax, seller["state_code"], place)
    t.breakup = {
        "place_of_supply": place, "interstate": place != seller["state_code"],
        "sgst_label": "UTGST" if place in UT_WITHOUT_LEGISLATURE else "SGST",
        **{k: str(v) for k, v in split.items()},
        "rates": [{"rate": k, "taxable": str(v["taxable"]), "tax": str(v["tax"])} for k, v in sorted(rates.items())],
        "shipping": {"rate": str(ship_rate), "taxable": str(ship_taxable), "tax": str(ship_tax)},
    }
    return t


def totals_json(t: Totals) -> dict[str, Any]:
    return {"items_total": t.items_total, "savings": t.savings, "coupon_code": t.coupon.code if t.coupon else None,
            "coupon_discount": t.coupon_discount, "points": t.points, "points_discount": t.points_discount,
            "shipping": t.shipping, "shipping_before_offer": t.shipping_before_offer, "cod_fee": t.cod_fee,
            "tax": t.tax, "tax_breakup": t.breakup, "grand_total": t.grand_total}
