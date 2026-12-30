"""Admin modules with real workflows. Each route names the permission it needs."""
import csv
import io
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Header, Query, Request, Response, UploadFile
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from ..ai import providers
from ..config import config
from ..errors import ApiError, not_found
from ..india import inr
from ..integrations import shipping as carriers
from ..integrations import storage
from ..integrations.shipping import Parcel, ShippingError
from ..models import (
    AIDraft,
    AuditLog,
    Campaign,
    Category,
    CreditNote,
    InventoryLevel,
    InventoryTransaction,
    Invoice,
    KitItem,
    NewsletterSubscriber,
    Notification,
    Order,
    Payment,
    PaymentEvent,
    Permission,
    PriceTier,
    Product,
    ProductDocument,
    ProductImage,
    ProductLink,
    ProductSpec,
    ProductVariant,
    ProjectTemplate,
    ProjectTemplateItem,
    PurchaseOrder,
    PurchaseOrderItem,
    Question,
    Quotation,
    QuotationItem,
    Refund,
    ReturnRequest,
    Review,
    Role,
    SecurityEvent,
    Shipment,
    SpecDefinition,
    Supplier,
    SupportTicket,
    Tag,
    TicketMessage,
    User,
    UserSession,
    Warehouse,
    collection_products,
    utcnow,
)
from ..security import events
from ..security.core import PERMISSIONS, audit, hash_password, new_token, require, require_staff, sign
from ..security.vault import finder
from ..services import (
    catalog,
    clean,
    inventory,
    invoicing,
    notify,
    orders,
    payments,
    privacy,
    reports,
    search,
    shipping,
    store_settings,
)
from .auth import issue_token, new_user
from .buying import order_json, pdf, quotation_document, quotation_json, ticket_json
from .deps import Db, Page, paginate
from .shop import update_rating

router = APIRouter(prefix="/admin", tags=["admin"])


def P(*codes: str) -> Any:
    return Depends(require(*codes))


def who(u: User) -> str:
    return f"{u.name} ({u.email})"


# --- overview ------------------------------------------------------------------------------------------------------
def _range(start: date | None, end: date | None) -> tuple[date, date]:
    end = end or utcnow().astimezone(invoicing.IST).date()
    start = start or end - timedelta(days=29)
    if start > end or (end - start).days > 1100:
        raise ApiError(422, "bad_range", "Choose a start date before the end date, up to three years apart.")
    return start, end


@router.get("/dashboard")
def dashboard(db: Db, start: date | None = None, end: date | None = None, user: User = P("reports.view")) -> dict[str, Any]:
    a, b = _range(start, end)
    data = reports.dashboard(db, a, b)
    todo = {"tickets": db.scalar(select(func.count()).select_from(SupportTicket).where(SupportTicket.status == "open")), "reviews": db.scalar(select(func.count()).select_from(Review).where(Review.status == "pending")),
            "questions": db.scalar(select(func.count()).select_from(Question).where(Question.status == "pending")), "returns": db.scalar(select(func.count()).select_from(ReturnRequest).where(ReturnRequest.status == "requested")),
            "quotes": db.scalar(select(func.count()).select_from(Quotation).where(Quotation.status == "requested"))}
    return {**data, "todo": todo, "start": a, "end": b}


@router.get("/setup")
def setup(request: Request, db: Db, user: User = Depends(require_staff)) -> dict[str, Any]:
    """What still needs doing before launch. Says whether a key is present, never what it is."""
    from ..models import ContentPage
    s = store_settings.all_settings(db)
    ticked = set(s["launch"]["ticked"])
    live = select(func.count()).select_from(Product).where(Product.status == "active")
    return {"integrations": [
        {"name": "Razorpay", "state": config.razorpay_mode, "ok": config.razorpay_mode in ("test", "live"), "detail": {"disabled": "Add the key ID and secret on the server.", "test": "Test mode. No real money moves.", "live": "Live mode. Real payments.", "simulator": "A local test double, not Razorpay."}[config.razorpay_mode]},
        {"name": "Razorpay webhook", "state": "set" if config.razorpay_webhook_secret else "missing", "ok": bool(config.razorpay_webhook_secret), "detail": f"{config.site_url}/api/v1/webhooks/razorpay"},
        {"name": "Shiprocket", "state": "set" if carriers.configured("shiprocket") else "missing", "ok": carriers.configured("shiprocket"), "detail": "Without it, staff enter the courier and AWB by hand."},
        {"name": "Email", "state": "set" if config.email_ready else "missing", "ok": config.email_ready, "detail": "Needed for order emails, email verification and password resets."},
        {"name": "AI", "state": providers.provider_name() or "missing", "ok": bool(providers.provider_name()), "detail": "Without a key, the assistant answers from project templates and search."},
        {"name": "WhatsApp", "state": "set" if config.whatsapp_token else "missing", "ok": bool(config.whatsapp_token), "detail": "Optional. Needs approved templates."},
        {"name": "Google sign-in", "state": "set" if config.google_client_id else "missing", "ok": bool(config.google_client_id), "detail": "Optional."},
        {"name": "Robot check (Turnstile)", "state": "set" if config.turnstile_secret_key else "missing", "ok": bool(config.turnstile_site_key and config.turnstile_secret_key), "detail": "Free from Cloudflare. Guards sign-up, password reset, support and quotations."},
        {"name": "File storage", "state": config.storage_backend, "ok": config.storage_backend == "s3" or bool(config.uploads_backup_bucket), "detail": "Pictures are on the server's disk and copied to a private bucket every six hours." if config.storage_backend == "local" and config.uploads_backup_bucket else "Pictures are in a storage bucket." if config.storage_backend == "s3" else "Pictures are only on the server's disk. Add a bucket for copies."}],
        "tasks": [{"label": "Add your GSTIN, so invoices are valid tax invoices", "done": bool(s["seller"]["gstin"]), "link": "/admin/settings"},
                  {"key": "gst", "label": "Confirm HSN codes and GST rates with your accountant", "done": "gst" in ticked, "link": "/admin/r/tax-classes"},
                  {"label": "Read the policy pages with a lawyer, then approve them", "done": not db.scalar(select(func.count()).select_from(ContentPage).where(ContentPage.needs_review)), "link": "/admin/r/pages"},
                  {"label": "Replace the demo products with your own catalogue", "done": not db.scalar(select(func.count()).select_from(Product).where(Product.is_demo, Product.status == "active")), "link": "/admin/products"},
                  {"label": "Name a grievance officer for consumer complaints", "done": bool(s["seller"]["grievance_officer"]), "link": "/admin/settings"},
                  {"label": "Give every product a country of origin and a manufacturer", "done": not db.scalar(live.where(or_(Product.country_of_origin == "", Product.manufacturer == ""))), "link": "/admin/products"},
                  {"key": "keys", "label": "Copy DATA_KEY and BACKUP_KEY from the host into your password manager", "done": "keys" in ticked, "link": "/admin/security"},
                  {"key": "domain", "label": "Connect the domain through Cloudflare, which adds the firewall", "done": "cf-ray" in request.headers or "domain" in ticked, "link": "/admin/security"},
                  {"key": "pentest", "label": "Have someone independent try to break in", "done": "pentest" in ticked, "link": "/admin/security"},
                  {"label": "Turn on two-step sign-in for every staff account", "done": not db.scalar(select(func.count()).select_from(User).where(User.is_staff, User.is_active, User.totp_enabled.is_(False))), "link": "/admin/staff"}]}


# --- products ------------------------------------------------------------------------------------------------------
class TierIn(BaseModel):
    min_qty: int = Field(ge=2)
    unit_price: Decimal = Field(ge=0)


class VariantIn(BaseModel):
    id: int | None = None
    sku: str = Field(min_length=1, max_length=60)
    barcode: str | None = Field(None, max_length=60)
    title: str = Field("", max_length=120)
    options: dict[str, str] = {}
    price: Decimal = Field(ge=0)
    sale_price: Decimal | None = Field(None, ge=0)
    cost_price: Decimal | None = Field(None, ge=0)
    min_qty: int = Field(1, ge=1)
    max_qty: int = Field(100, ge=1)
    low_stock_threshold: int = Field(5, ge=0)
    is_active: bool = True
    tiers: list[TierIn] = []


class KitItemIn(BaseModel):
    variant_id: int
    qty: int = Field(1, ge=1)
    is_optional: bool = False
    max_qty: int = Field(10, ge=1)
    alternatives: list[int] = []
    note: str = Field("", max_length=200)


class DocIn(BaseModel):
    kind: str = Field(pattern="^(datasheet|manual|circuit|code|other)$")
    title: str = Field(min_length=1, max_length=160)
    url: str = Field(max_length=500, pattern=r"^(https?://|/)")


class ImageIn(BaseModel):
    url: str = Field(max_length=500, pattern=r"^(https?://|/)")
    alt: str = Field("", max_length=200)


class LinkIn(BaseModel):
    target_id: int
    kind: str = Field(pattern="^(related|accessory|bundle|replacement)$")


class ProductIn(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    slug: str = Field("", max_length=220)
    kind: str = Field("simple", pattern="^(simple|kit)$")
    status: str = Field("draft", pattern="^(draft|active|archived)$")
    brand_id: int | None = None
    category_id: int
    tax_class_id: int
    hsn_code: str = Field("", pattern=r"^(\d{4}|\d{6}|\d{8})?$")
    model_number: str = Field("", max_length=80)
    short_description: str = Field("", max_length=400)
    description: str = Field("", max_length=60000)
    video_url: str | None = Field(None, max_length=500)
    voltage: str = Field("", max_length=60)
    current: str = Field("", max_length=60)
    power_rating: str = Field("", max_length=60)
    dimensions: str = Field("", max_length=80)
    weight: str = Field("", max_length=40)
    material: str = Field("", max_length=80)
    compatibility: str = Field("", max_length=5000)
    electrical: dict[str, Any] = {}
    package_contents: list[str] = []
    pin_configuration: list[dict[str, str]] = []
    sample_code: str = Field("", max_length=30000)
    manufacturer: str = Field("", max_length=1000)
    country_of_origin: str = Field("", max_length=60)
    importer: str = Field("", max_length=1000)
    net_quantity: str = Field("", max_length=60)
    warranty: str = Field("", max_length=300)
    art: str | None = None
    ship_weight_g: int = Field(100, ge=1, le=100000)
    ship_length_cm: Decimal = Field(Decimal(10), gt=0, le=300)
    ship_width_cm: Decimal = Field(Decimal(10), gt=0, le=300)
    ship_height_cm: Decimal = Field(Decimal(5), gt=0, le=300)
    shipping_class: str = Field("standard", pattern="^(standard|lithium|hazardous)$")
    kit_discount_pct: Decimal = Field(Decimal(0), ge=0, le=90)
    seo_title: str | None = Field(None, max_length=120)
    seo_description: str | None = Field(None, max_length=300)
    variants: list[VariantIn] = Field(min_length=1, max_length=100)
    images: list[ImageIn] = Field(default_factory=list, max_length=20)
    documents: list[DocIn] = Field(default_factory=list, max_length=20)
    specs: dict[str, str] = {}
    tags: list[str] = Field(default_factory=list, max_length=30)
    collections: list[int] = []
    kit_items: list[KitItemIn] = Field(default_factory=list, max_length=60)
    links: list[LinkIn] = Field(default_factory=list, max_length=60)


def kit_prices(db: Any, items: list[Product]) -> dict[int, Decimal]:
    """What each kit costs with its required parts. Kits have no price of their own."""
    parts = {p.id: catalog.kit_components(p) for p in items if p.kind == "kit"}
    if not parts:
        return {}
    variants, pricer = catalog.load_variants(db, (v for c in parts.values() for v, _ in c)), catalog.Pricer(db)
    return {p.id: catalog.kit_unit_price(p, parts[p.id], variants, pricer) for p in items if p.id in parts}


def product_row(p: Product, stock: dict[int, int], costs: bool, kits: dict[int, Decimal]) -> dict[str, Any]:
    v = p.variants[0] if p.variants else None
    return {"id": p.id, "name": p.name, "slug": p.slug, "kind": p.kind, "status": p.status, "category": p.category.name, "brand": p.brand.name if p.brand else "", "sku": v.sku if v else "", "variants": len(p.variants), "price": kits.get(p.id, v.price if v else 0),
            "sale_price": v.sale_price if v else None, "stock": sum(stock.get(x.id, 0) for x in p.variants) if p.kind == "simple" else None, "low": any(stock.get(x.id, 0) <= x.low_stock_threshold for x in p.variants) if p.kind == "simple" else False,
            "image": p.images[0].url if p.images else None, "art": p.art or p.category.art, "is_demo": p.is_demo, "updated_at": p.updated_at, **({"cost_price": v.cost_price if v else None} if costs else {})}


@router.get("/products")
def products(db: Db, q: str = "", status: str = "", category_id: int | None = None, kind: str = "", page: Page = 1, user: User = Depends(require_staff)) -> dict[str, Any]:
    if not {"products.manage", "inventory.manage", "quotes.manage"} & user.permission_codes:
        raise ApiError(403, "forbidden", "Your role does not allow this action.")
    stmt = select(Product).order_by(Product.id.desc())
    if q:
        like = f"%{q[:80]}%"
        stmt = stmt.where(or_(Product.name.ilike(like), Product.model_number.ilike(like), Product.variants.any(or_(ProductVariant.sku.ilike(like), ProductVariant.barcode == q))))
    if status:
        stmt = stmt.where(Product.status == status)
    if kind:
        stmt = stmt.where(Product.kind == kind)
    if category_id:
        stmt = stmt.where(Product.category_id.in_(catalog.descendants(catalog.category_tree(db), category_id)))
    out = paginate(db, stmt, page, 30, lambda p: p)
    stock = catalog.stock_map(db, [v.id for p in out["items"] for v in p.variants])
    kits = kit_prices(db, out["items"])
    out["items"] = [product_row(p, stock, "costs.view" in user.permission_codes, kits) for p in out["items"]]
    return out


@router.get("/variants")
def variants(db: Db, q: str = "", ids: str = "", product_id: int | None = None, user: User = Depends(require_staff)) -> list[dict[str, Any]]:
    """Picker used by kits, purchase orders, quotations, stock and promotions."""
    stmt = select(ProductVariant).join(Product).where(Product.status != "archived").order_by(Product.name).limit(20)
    if product_id:
        stmt = stmt.where(ProductVariant.product_id == product_id)
    elif ids:
        stmt = stmt.where(ProductVariant.id.in_([int(x) for x in ids.split(",") if x.isdigit()][:100])).limit(100)
    elif q:
        like = f"%{q[:80]}%"
        stmt = stmt.where(or_(Product.name.ilike(like), ProductVariant.sku.ilike(like), ProductVariant.barcode == q))
    rows = db.scalars(stmt).all()
    stock = catalog.stock_map(db, [v.id for v in rows])
    return [{"id": v.id, "product_id": v.product_id, "sku": v.sku, "name": v.label, "price": v.sale_price or v.price, "stock": stock.get(v.id, 0), "kind": v.product.kind} for v in rows]


REFS = {"brands": "brands", "suppliers": "suppliers", "warehouses": "warehouses", "tax-classes": "tax_classes", "collections": "collections"}


@router.get("/refs/{name}")
def refs(name: str, db: Db, user: User = Depends(require_staff)) -> list[dict[str, Any]]:
    """Names for pickers. Any staff member may read these, because many modules point at them."""
    if name == "categories":
        tree = catalog.category_tree(db)

        def path(c: Category) -> str:
            return f"{path(tree[c.parent_id])} / {c.name}" if c.parent_id in tree else c.name
        return sorted(({"id": c.id, "label": path(c), "slug": c.slug} for c in tree.values()), key=lambda x: x["label"])
    if name not in REFS:
        raise not_found("That list")
    from ..models import Base
    model = next(m.class_ for m in Base.registry.mappers if m.class_.__tablename__ == REFS[name])
    return [{"id": r.id, "label": r.name} for r in db.scalars(select(model).order_by(model.name))]


@router.get("/products/{product_id}")
def get_product(product_id: int, db: Db, user: User = P("products.manage")) -> dict[str, Any]:
    p = db.scalars(select(Product).where(Product.id == product_id).options(*catalog.PRODUCT_LOAD)).unique().first()
    if not p:
        raise not_found("That product")
    cols = [f for f in ProductIn.model_fields if f not in ("variants", "images", "documents", "specs", "tags", "collections", "kit_items", "links")]
    costs = "costs.view" in user.permission_codes
    stock = catalog.stock_map(db, [v.id for v in p.variants])
    return {"id": p.id, "is_demo": p.is_demo, **{c: getattr(p, c) for c in cols}, "variants": [{"id": v.id, **{k: getattr(v, k) for k in VariantIn.model_fields if k not in ("id", "tiers", "cost_price")}, "cost_price": v.cost_price if costs else None, "stock": stock.get(v.id, 0),
            "tiers": [{"min_qty": t.min_qty, "unit_price": t.unit_price} for t in v.tiers]} for v in p.variants], "images": [{"url": i.url, "alt": i.alt} for i in p.images], "documents": [{"kind": d.kind, "title": d.title, "url": d.url} for d in p.documents],
            "specs": {s.definition.key: s.value for s in p.specs}, "tags": [t.name for t in p.tags], "collections": list(db.scalars(select(collection_products.c.collection_id).where(collection_products.c.product_id == p.id))),
            "kit_items": [{**{k: getattr(i, k) for k in KitItemIn.model_fields}, "name": i.variant.label, "sku": i.variant.sku} for i in p.kit_items],
            "links": [{"target_id": x.target_id, "kind": x.kind, "name": n} for x, n in db.execute(select(ProductLink, Product.name).join(Product, Product.id == ProductLink.target_id).where(ProductLink.product_id == p.id))]}


def save_product(db: Any, p: Product, body: ProductIn, user: User | None, costs: bool = True) -> Product:
    for f in ProductIn.model_fields:
        if f not in ("variants", "images", "documents", "specs", "tags", "collections", "kit_items", "links", "slug", "description"):
            setattr(p, f, getattr(body, f))
    p.slug = clean.slugify(body.slug or body.name)
    p.description = clean.html(body.description)
    if p.status == "active" and not p.published_at:
        p.published_at = utcnow()
    if body.kind == "kit" and not any(not i.is_optional for i in body.kit_items):
        raise ApiError(422, "kit_empty", "A kit needs at least one required component.", {"field": "kit_items"})
    if body.kind == "kit" and len(body.variants) != 1:
        raise ApiError(422, "kit_variants", "A kit has one SKU of its own.", {"field": "variants"})
    with db.no_autoflush:
        current = {v.id: v for v in p.variants}
        keep = []
        for n, vi in enumerate(body.variants):
            if vi.sale_price is not None and vi.sale_price > vi.price:
                raise ApiError(422, "bad_price", f"{vi.sku}: the sale price is above the regular price.", {"field": "variants"})
            if vi.max_qty < vi.min_qty:
                raise ApiError(422, "bad_qty", f"{vi.sku}: the maximum quantity is below the minimum.", {"field": "variants"})
            v = current.get(vi.id) if vi.id else None
            if vi.id and not v:
                raise ApiError(422, "bad_variant", "That variant belongs to another product.")
            v = v or ProductVariant()
            for f in ("sku", "title", "options", "price", "sale_price", "min_qty", "max_qty", "low_stock_threshold", "is_active"):
                setattr(v, f, getattr(vi, f))
            v.barcode = vi.barcode or None
            if costs:
                v.cost_price = vi.cost_price
            v.position = n
            have = {t.min_qty: t for t in v.tiers}
            v.tiers[:] = [have.get(t.min_qty) or PriceTier(min_qty=t.min_qty) for t in {t.min_qty: t for t in vi.tiers}.values()]
            for t, src in zip(v.tiers, {t.min_qty: t for t in vi.tiers}.values(), strict=True):
                t.unit_price = src.unit_price
            keep.append(v)
        p.variants[:] = keep
        p.images[:] = [ProductImage(url=i.url, alt=i.alt, position=n) for n, i in enumerate(body.images)]
        p.documents[:] = [ProductDocument(**d.model_dump()) for d in body.documents]
        old_kit = {i.variant_id: i for i in p.kit_items}
        rows = []
        for n, k in enumerate(body.kit_items if body.kind == "kit" else []):
            target = db.get(ProductVariant, k.variant_id)
            if not target or target.product.kind == "kit":
                raise ApiError(422, "bad_kit_item", "A kit can contain ordinary products only.", {"field": "kit_items"})
            row = old_kit.get(k.variant_id) or KitItem(variant_id=k.variant_id)
            for f in ("qty", "is_optional", "max_qty", "alternatives", "note"):
                setattr(row, f, getattr(k, f))
            row.max_qty, row.position = max(k.max_qty, k.qty), n
            rows.append(row)
        p.kit_items[:] = rows
        defs = {d.key: d for d in db.scalars(select(SpecDefinition).where(SpecDefinition.key.in_(list(body.specs))))}
        old = {s.definition_id: s for s in p.specs}
        specs = []
        for key, value in body.specs.items():
            if key in defs and value.strip():
                s = old.get(defs[key].id) or ProductSpec(definition_id=defs[key].id, definition=defs[key])
                s.value = value.strip()[:300]
                try:
                    s.numeric_value = Decimal(value.strip().split()[0].replace(",", "")) if defs[key].data_type == "number" else None
                except (InvalidOperation, IndexError):
                    s.numeric_value = None
                specs.append(s)
        p.specs[:] = specs
        tags = []
        for name in dict.fromkeys(t.strip() for t in body.tags if t.strip()):
            tag = db.scalar(select(Tag).where(Tag.slug == clean.slugify(name))) or Tag(name=name[:60], slug=clean.slugify(name)[:80])
            db.add(tag)
            tags.append(tag)
        p.tags[:] = tags
    db.add(p)
    db.flush()
    db.execute(delete(collection_products).where(collection_products.c.product_id == p.id))
    if body.collections:
        db.execute(collection_products.insert(), [{"collection_id": c, "product_id": p.id} for c in set(body.collections)])
    db.execute(delete(ProductLink).where(ProductLink.product_id == p.id))
    db.add_all([ProductLink(product_id=p.id, **x) for x in {(li.target_id, li.kind): li.model_dump() for li in body.links if li.target_id != p.id}.values()])
    search.reindex(db, p)
    return p


def _commit_product(db: Any, p: Product, body: ProductIn, user: User, action: str) -> dict[str, Any]:
    try:
        save_product(db, p, body, user, "costs.view" in user.permission_codes)
        audit(db, user, f"product.{action}", "product", p.id, {"name": p.name, "status": p.status, "prices": {v.sku: [str(v.price), str(v.sale_price)] for v in p.variants}})
        db.commit()
    except IntegrityError as e:
        db.rollback()
        text = str(e.orig)
        raise ApiError(409, "conflict", "That SKU or barcode is already in use." if "sku" in text or "barcode" in text else "That web address (slug) is already in use." if "slug" in text else
                       "Something you removed is still used by an order, kit or purchase order. Switch it off instead of deleting it.") from e
    return {"id": p.id, "slug": p.slug}


@router.post("/products", status_code=201)
def create_product(body: ProductIn, db: Db, user: User = P("products.manage")) -> dict[str, Any]:
    return _commit_product(db, Product(), body, user, "create")


@router.put("/products/{product_id}")
def update_product(product_id: int, body: ProductIn, db: Db, user: User = P("products.manage")) -> dict[str, Any]:
    p = db.scalars(select(Product).where(Product.id == product_id).options(*catalog.PRODUCT_LOAD)).unique().first()
    if not p:
        raise not_found("That product")
    return _commit_product(db, p, body, user, "update")


@router.delete("/products/{product_id}")
def archive_product(product_id: int, db: Db, user: User = P("products.manage")) -> dict[str, str]:
    p = db.get(Product, product_id)
    if not p:
        raise not_found("That product")
    p.status = "archived"
    audit(db, user, "product.archive", "product", p.id, {"name": p.name})
    db.commit()
    return {"status": "archived"}


@router.post("/uploads/{kind}")
def upload(kind: str, file: Annotated[UploadFile, File()], user: User = Depends(require_staff)) -> dict[str, str]:
    if not {"products.manage", "content.manage", "marketing.manage", "settings.manage"} & user.permission_codes:
        raise ApiError(403, "forbidden", "Your role does not allow uploads.")
    data = file.file.read(12 * 1024 * 1024 + 1)
    if kind == "image":
        return {"url": storage.save_image(data, "catalogue", 2560)}
    if kind == "pdf":
        return {"url": storage.save_pdf(data, "documents")}
    if kind == "film":
        return {"url": storage.save_film(data, "films")}
    raise not_found("That upload type")


@router.post("/knowledge/pdf")
def knowledge_pdf(file: Annotated[UploadFile, File()], user: User = P("content.manage")) -> dict[str, str]:
    """Reads the text of a datasheet or manual so staff can review it before approving it for the assistant."""
    data = file.file.read(12 * 1024 * 1024 + 1)
    return {"url": storage.save_pdf(data, "documents"), "text": storage.pdf_text(data)}


IMPORT_FIELDS = {"price": "price", "sale_price": "sale_price", "cost_price": "cost_price", "stock": "stock", "name": "name", "status": "status", "hsn_code": "hsn_code", "barcode": "barcode", "low_stock_threshold": "low_stock_threshold"}


def _sheet(file: UploadFile) -> list[dict[str, Any]]:
    data = file.file.read(8 * 1024 * 1024 + 1)
    if len(data) > 8 * 1024 * 1024:
        raise ApiError(413, "too_large", "Files can be up to 8 MB.")
    try:
        if (file.filename or "").lower().endswith(".xlsx"):
            import zipfile

            from openpyxl import load_workbook
            if sum(i.file_size for i in zipfile.ZipFile(io.BytesIO(data)).infolist()) > 120 * 1024 * 1024:  # a small file can unpack to fill the memory
                raise ApiError(413, "too_large", "That workbook is too large when opened. Split it into smaller files.")
            grid = [list(r) for r in load_workbook(io.BytesIO(data), read_only=True, data_only=True).active.iter_rows(values_only=True)]
        else:
            grid = list(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
    except ApiError:
        raise
    except Exception as e:
        raise ApiError(415, "bad_file", "That file could not be read. Use CSV (UTF-8) or .xlsx.") from e
    if not grid:
        raise ApiError(422, "empty", "That file is empty.")
    head = [str(h or "").strip().lower().replace(" ", "_") for h in grid[0]]
    return [{h: ("" if c is None else str(c).strip()) for h, c in zip(head, r, strict=False) if h} for r in grid[1:5001] if any(c not in (None, "") for c in r)]


@router.post("/products/import")
def import_products(db: Db, file: Annotated[UploadFile, File()], apply: bool = False, warehouse_id: int | None = None, user: User = P("products.manage")) -> dict[str, Any]:
    """Two steps: a dry run that lists every change and problem, then the same file with apply=true. New SKUs need name, category (slug) and price."""
    rows = _sheet(file)
    if not rows or "sku" not in rows[0]:
        raise ApiError(422, "no_sku", "The first row must have column names, including “sku”.")
    perms = user.permission_codes
    tree = {c.slug: c for c in db.scalars(select(Category))}
    from ..models import TaxClass
    taxes = {t.rate: t for t in db.scalars(select(TaxClass))}
    wh = db.get(Warehouse, warehouse_id) if warehouse_id else db.scalar(select(Warehouse).where(Warehouse.is_active).order_by(Warehouse.priority.desc()))
    found = {v.sku.lower(): v for v in db.scalars(select(ProductVariant).where(func.lower(ProductVariant.sku).in_([r["sku"].lower() for r in rows])))}
    errors, changes, created, touched, seen = [], [], 0, {}, set()
    for n, r in enumerate(rows, 2):
        sku = r["sku"]
        try:
            if sku.lower() in seen:
                raise ValueError("this SKU is in the file twice")
            seen.add(sku.lower())
            def num(k: str, row: dict = r) -> Decimal | None:
                return Decimal(row[k].replace(",", "").replace("₹", "")) if row.get(k) else None
            v = found.get(sku.lower())
            if not v:
                cat, price = tree.get(r.get("category", "")), num("price")
                tax = taxes.get(num("gst_rate")) if r.get("gst_rate") else None
                if not (sku and r.get("name") and cat and price is not None and tax):
                    raise ValueError("new SKU needs name, category (slug), price and a gst_rate that exists in GST rates")
                if price < 0 or (num("sale_price") or 0) > price:
                    raise ValueError("sale price is above the regular price")
                created += 1
                changes.append({"sku": sku, "field": "new product", "from": "", "to": r["name"]})
                if apply:
                    p = Product(name=r["name"][:200], slug=clean.slugify(f"{r['name']}-{sku}"), category_id=cat.id, tax_class_id=tax.id, hsn_code=r.get("hsn_code", "")[:8], short_description=r.get("short_description", "")[:400], status="draft",
                                variants=[ProductVariant(sku=sku[:60], price=price, sale_price=num("sale_price"), cost_price=num("cost_price") if "costs.view" in perms else None)])
                    db.add(p)
                    db.flush()
                    touched[p.id] = p
                    v = p.variants[0]
                    found[sku.lower()] = v
                    if r.get("stock"):
                        inventory.adjust(db, v.id, wh.id, int(num("stock")), kind="import", note="Bulk import", actor_id=user.id)
                continue
            for col in IMPORT_FIELDS:
                if not r.get(col):
                    continue
                if col == "stock":
                    if "inventory.manage" not in perms:
                        raise ValueError("your role cannot change stock")
                    level = db.scalar(select(InventoryLevel).where(InventoryLevel.variant_id == v.id, InventoryLevel.warehouse_id == wh.id))
                    old, new = level.on_hand if level else 0, int(num("stock"))
                    if old != new:
                        changes.append({"sku": sku, "field": f"stock ({wh.code})", "from": old, "to": new})
                        if apply:
                            inventory.adjust(db, v.id, wh.id, new - old, kind="import", note="Bulk import", actor_id=user.id)
                    continue
                target = v.product if col in ("name", "status", "hsn_code") else v
                if col == "cost_price" and "costs.view" not in perms:
                    raise ValueError("your role cannot change cost prices")
                value: Any = num(col) if col in ("price", "sale_price", "cost_price") else int(num(col)) if col == "low_stock_threshold" else r[col]
                if col == "status" and value not in ("draft", "active", "archived"):
                    raise ValueError("status must be draft, active or archived")
                if getattr(target, col) != value:
                    changes.append({"sku": sku, "field": col, "from": str(getattr(target, col)), "to": str(value)})
                    if apply:
                        setattr(target, col, value)
                        touched[v.product_id] = v.product
            price, sale = num("price") or v.price, num("sale_price") if r.get("sale_price") else v.sale_price
            if price < 0 or (sale is not None and sale > price):
                raise ValueError("sale price is above the regular price")
        except (ValueError, InvalidOperation, ApiError) as e:
            errors.append({"row": n, "sku": sku, "message": e.message if isinstance(e, ApiError) else str(e) if type(e) is ValueError else "a number is not valid"})
    if apply:
        if errors:
            db.rollback()
            raise ApiError(422, "import_errors", f"Nothing was changed. Fix {len(errors)} rows first.", errors[:100])
        try:
            for p in touched.values():
                search.reindex(db, p)
            audit(db, user, "product.import", "product", "", {"rows": len(rows), "changes": len(changes), "created": created})
            db.commit()
        except IntegrityError as e:
            db.rollback()
            raise ApiError(409, "conflict", "Nothing was changed. Two rows share a SKU, barcode or web address.") from e
    return {"applied": apply, "rows": len(rows), "created": created, "changes": changes[:300], "change_count": len(changes), "errors": errors[:100]}


@router.get("/products/{product_id}/label.pdf")
def barcode_label(product_id: int, db: Db, user: User = P("products.manage")) -> Response:
    from reportlab.graphics.barcode import code128
    from reportlab.lib.units import mm
    from reportlab.pdfgen.canvas import Canvas
    p = db.get(Product, product_id)
    if not p:
        raise not_found("That product")
    buf = io.BytesIO()
    c = Canvas(buf, pagesize=(60 * mm, 30 * mm))
    for v in p.variants:
        c.setFont("Doc-Bold", 6.5)
        c.drawString(4 * mm, 25 * mm, v.label[:42])
        value = v.barcode or v.sku
        bar = code128.Code128(value, barHeight=11 * mm, barWidth=max(0.18, min(0.33, 50 / (11 * len(value) + 35))) * mm)
        bar.drawOn(c, 1 * mm, 10 * mm)
        c.setFont("Doc", 7)
        c.drawString(4 * mm, 5 * mm, value)
        c.showPage()
    c.save()
    return pdf(buf.getvalue(), f"labels-{p.slug}")


# --- inventory -----------------------------------------------------------------------------------------------------
class AdjustIn(BaseModel):
    variant_id: int
    warehouse_id: int
    delta: int = Field(ge=-1_000_000, le=1_000_000)
    bucket: str = "on_hand"
    note: str = Field(min_length=3, max_length=300)


class TransferIn(BaseModel):
    variant_id: int
    from_warehouse_id: int
    to_warehouse_id: int
    qty: int = Field(gt=0)
    note: str = Field("", max_length=300)


@router.get("/inventory")
def stock(db: Db, q: str = "", state: str = "", page: Page = 1, user: User = P("inventory.manage")) -> dict[str, Any]:
    free = func.coalesce(func.sum(InventoryLevel.on_hand - InventoryLevel.reserved), 0)
    stmt = select(ProductVariant).join(Product).outerjoin(InventoryLevel, InventoryLevel.variant_id == ProductVariant.id).where(Product.kind == "simple", Product.status != "archived").group_by(ProductVariant.id, Product.id).order_by(free, Product.name)
    if q:
        stmt = stmt.where(or_(Product.name.ilike(f"%{q[:80]}%"), ProductVariant.sku.ilike(f"%{q[:80]}%"), ProductVariant.barcode == q))
    if state == "out":
        stmt = stmt.having(free <= 0)
    elif state == "low":
        stmt = stmt.having(free > 0, free <= ProductVariant.low_stock_threshold)
    out = paginate(db, stmt, page, 40, lambda v: v)
    levels: dict[int, list] = {}
    for lv in db.scalars(select(InventoryLevel).where(InventoryLevel.variant_id.in_([v.id for v in out["items"]]))):
        levels.setdefault(lv.variant_id, []).append({"warehouse_id": lv.warehouse_id, "warehouse": lv.warehouse.code, "on_hand": lv.on_hand, "reserved": lv.reserved, "damaged": lv.damaged, "returned": lv.returned})
    out["items"] = [{"variant_id": v.id, "product_id": v.product_id, "sku": v.sku, "name": v.label, "threshold": v.low_stock_threshold, "levels": levels.get(v.id, []), "available": sum(x["on_hand"] - x["reserved"] for x in levels.get(v.id, []))} for v in out["items"]]
    return out


@router.post("/inventory/adjust")
def adjust(body: AdjustIn, db: Db, user: User = P("inventory.manage")) -> dict[str, Any]:
    if not db.get(ProductVariant, body.variant_id) or not db.get(Warehouse, body.warehouse_id):
        raise not_found("That SKU or warehouse")
    row = inventory.adjust(db, body.variant_id, body.warehouse_id, body.delta, bucket=body.bucket, note=body.note, actor_id=user.id)
    audit(db, user, "inventory.adjust", "variant", body.variant_id, body.model_dump())
    db.commit()
    return {"on_hand": row.on_hand, "reserved": row.reserved, "damaged": row.damaged}


@router.post("/inventory/transfer")
def transfer(body: TransferIn, db: Db, user: User = P("inventory.manage")) -> dict[str, bool]:
    inventory.transfer(db, body.variant_id, body.from_warehouse_id, body.to_warehouse_id, body.qty, body.note, user.id)
    audit(db, user, "inventory.transfer", "variant", body.variant_id, body.model_dump())
    db.commit()
    return {"ok": True}


@router.get("/inventory/movements")
def movements(db: Db, variant_id: int | None = None, page: Page = 1, user: User = P("inventory.manage")) -> dict[str, Any]:
    stmt = select(InventoryTransaction).options(selectinload(InventoryTransaction.variant)).order_by(InventoryTransaction.id.desc())
    if variant_id:
        stmt = stmt.where(InventoryTransaction.variant_id == variant_id)
    return paginate(db, stmt, page, 50, lambda t: {"id": t.id, "at": t.created_at, "sku": t.variant.sku, "name": t.variant.label, "warehouse": t.warehouse.code, "kind": t.kind, "bucket": t.bucket, "qty": t.qty, "reference": t.reference, "note": t.note})


class POItemIn(BaseModel):
    variant_id: int
    qty: int = Field(gt=0)
    unit_cost: Decimal = Field(ge=0)


class POIn(BaseModel):
    supplier_id: int
    warehouse_id: int
    expected_on: date | None = None
    notes: str = Field("", max_length=2000)
    items: list[POItemIn] = Field(min_length=1, max_length=200)


class ReceiveIn(BaseModel):
    items: dict[int, int]


def po_json(p: PurchaseOrder) -> dict[str, Any]:
    return {"id": p.id, "number": p.number, "status": p.status, "supplier": p.supplier.name, "supplier_id": p.supplier_id, "supplier_email": p.supplier.email, "warehouse": p.warehouse.name, "warehouse_id": p.warehouse_id, "expected_on": p.expected_on, "notes": p.notes, "created_at": p.created_at,
            "total": sum(i.unit_cost * i.qty for i in p.items), "items": [{"id": i.id, "variant_id": i.variant_id, "sku": i.variant.sku, "name": i.variant.label, "qty": i.qty, "received_qty": i.received_qty, "unit_cost": i.unit_cost} for i in p.items]}


@router.get("/purchase-orders")
def purchase_orders(db: Db, page: Page = 1, user: User = P("inventory.manage")) -> dict[str, Any]:
    return paginate(db, select(PurchaseOrder).order_by(PurchaseOrder.id.desc()), page, 30, po_json)


@router.post("/purchase-orders", status_code=201)
def create_po(body: POIn, db: Db, user: User = P("inventory.manage")) -> dict[str, Any]:
    if not db.get(Supplier, body.supplier_id) or not db.get(Warehouse, body.warehouse_id):
        raise not_found("That supplier or warehouse")
    po = PurchaseOrder(number=orders.new_number("PO"), **body.model_dump(exclude={"items"}), items=[PurchaseOrderItem(**i.model_dump()) for i in body.items])
    db.add(po)
    db.flush()
    audit(db, user, "purchase_order.create", "purchase_order", po.id)
    db.commit()
    db.refresh(po)
    return po_json(po)


@router.post("/purchase-orders/{po_id}/{action}")
def po_action(po_id: int, action: str, db: Db, body: ReceiveIn | None = None, user: User = P("inventory.manage")) -> dict[str, Any]:
    po = db.scalar(select(PurchaseOrder).where(PurchaseOrder.id == po_id).with_for_update(of=PurchaseOrder))
    if not po:
        raise not_found("That purchase order")
    if action == "send" and po.status == "draft":
        if po.supplier.email:
            lines = "\n\n".join(f"{i.qty} × {i.variant.label} ({i.variant.sku}) at {inr(i.unit_cost)}" for i in po.items)
            notify.queue(db, key=f"po:{po.id}", channel="email", template="purchase_order", recipient=po.supplier.email, subject=f"Purchase order {po.number}", body=f"Please supply the following to {po.warehouse.name}.\n\n{lines}\n\n{po.notes}")
        po.status = "sent"
    elif action == "cancel" and po.status in ("draft", "sent"):
        po.status = "cancelled"
    elif action == "receive" and po.status in ("sent", "partial", "draft"):
        got = body.items if body else {}
        if not any(q > 0 for q in got.values()):
            raise ApiError(422, "nothing_received", "Enter how many arrived.")
        for i in sorted(po.items, key=lambda x: x.variant_id):
            q = got.get(i.id, 0)
            if q < 0 or q > i.qty - i.received_qty:
                raise ApiError(422, "bad_receive", f"{i.variant.sku}: at most {i.qty - i.received_qty} are still expected.")
            if q:
                i.received_qty += q
                inventory.adjust(db, i.variant_id, po.warehouse_id, q, kind="purchase", reference=po.number, actor_id=user.id)
                i.variant.cost_price = i.unit_cost
        po.status = "received" if all(i.received_qty == i.qty for i in po.items) else "partial"
    else:
        raise ApiError(409, "bad_action", f"A purchase order that is {po.status} cannot do that.")
    audit(db, user, f"purchase_order.{action}", "purchase_order", po.id, {"items": body.items} if body else {})
    db.commit()
    return po_json(po)


# --- orders --------------------------------------------------------------------------------------------------------
@router.get("/orders")
def list_orders(db: Db, q: str = "", status: str = "", payment: str = "", attention: bool = False, start: date | None = None, end: date | None = None, page: Page = 1, user: User = P("orders.view")) -> dict[str, Any]:
    stmt = select(Order).order_by(Order.id.desc())
    if q:
        like = f"%{q[:80]}%"
        stmt = stmt.where(or_(Order.number.ilike(like), Order.email.ilike(like), Order.customer_name.ilike(like), Order.phone_key == (finder(q) or "-")))
    if status:
        stmt = stmt.where(Order.status.in_(status.split(",")))
    if payment:
        stmt = stmt.where(Order.payment_status == payment)
    if attention:
        stmt = stmt.where(Order.attention != "")
    if start or end:
        a, b = reports.bounds(*_range(start, end))
        stmt = stmt.where(Order.created_at >= a, Order.created_at < b)
    return paginate(db, stmt, page, 30, lambda o: {**order_json(db, o, False, {}), "customer": o.customer_name, "email": o.email, "state": o.shipping_address.get("state_code"), "attention": o.attention})


def _order(db: Any, number: str) -> Order:
    o = db.scalar(select(Order).where(Order.number == number.upper()))
    if not o:
        raise not_found("That order")
    return o


@router.get("/orders/{number}")
def order_detail(number: str, db: Db, user: User = P("orders.view")) -> dict[str, Any]:
    o = _order(db, number)
    see_pay = "payments.view" in user.permission_codes
    parcel = shipping.parcel_for([(p, i.qty) for i in o.items if i.product_id and (p := db.get(Product, i.product_id))])
    refunds = db.scalars(select(Refund).where(Refund.order_id == o.id).order_by(Refund.id)).all()
    return {**order_json(db, o), "id": o.id, "attention": o.attention, "internal_notes": o.internal_notes, "customer_note": o.customer_note, "next_steps": sorted(orders.FLOW[o.status] & orders.STAFF_STEPS), "can_staff_cancel": o.status in orders.UNSHIPPED,
            "history": [{"kind": h.kind, "from": h.from_status, "to": h.to_status, "note": h.note, "actor": h.actor, "at": h.created_at} for h in o.history], "parcel": parcel.__dict__,
            "shipments": [{"id": s.id, "direction": s.direction, "provider": s.provider, "courier": s.courier, "awb": s.awb, "status": s.status, "label_url": s.label_url, "tracking_url": s.tracking_url, "pickup": s.pickup_scheduled_for, "ndr_reason": s.ndr_reason, "ndr_action": s.ndr_action,
                           "events": [{"status": e.status, "location": e.location, "description": e.description, "at": e.occurred_at} for e in s.events]} for s in o.shipments],
            "return_requests": [return_json(r) for r in db.scalars(select(ReturnRequest).where(ReturnRequest.order_id == o.id))], "shiprocket_ready": carriers.configured("shiprocket"),
            "payments": [{"id": p.id, "provider": p.provider, "mode": p.mode, "status": p.status, "payment_id": p.provider_payment_id, "method": p.method, "amount": p.amount, "refunded": p.refunded_amount, "at": p.captured_at or p.created_at, "error": p.error} for p in o.payments] if see_pay else [],
            "refund_rows": [{"id": r.id, "amount": r.amount, "status": r.status, "reason": r.reason, "error": r.error, "refund_id": r.provider_refund_id, "at": r.created_at} for r in refunds] if see_pay else []}


class StatusIn(BaseModel):
    status: str
    note: str = Field("", max_length=300)


class NoteIn(BaseModel):
    note: str = Field(min_length=1, max_length=1000)


@router.post("/orders/{number}/status")
def set_status(number: str, body: StatusIn, db: Db, user: User = P("orders.manage")) -> dict[str, Any]:
    if body.status not in orders.STAFF_STEPS:
        raise ApiError(422, "not_manual", "That status is set by a payment, shipment or return, not by hand.")
    o = orders.lock(db, _order(db, number).id)
    orders.transition(db, o, body.status, body.note, who(user))
    db.commit()
    return order_detail(number, db, user)


@router.post("/orders/{number}/notes")
def add_note(number: str, body: NoteIn, db: Db, user: User = P("orders.view")) -> dict[str, Any]:
    o = orders.lock(db, _order(db, number).id)
    o.internal_notes = [*o.internal_notes, {"by": user.name, "at": utcnow().isoformat(), "text": body.note}]
    db.commit()
    return order_detail(number, db, user)


@router.post("/orders/{number}/resolve-attention")
def resolve(number: str, body: NoteIn, db: Db, user: User = P("orders.manage")) -> dict[str, Any]:
    o = orders.lock(db, _order(db, number).id)
    from ..models import StockReservation
    if o.attention.startswith("Paid after the stock hold") and not db.scalar(select(StockReservation.id).where(StockReservation.order_id == o.id, StockReservation.status == "consumed").limit(1)):
        inventory.reserve(db, o, 5)  # still short of stock? this raises, and the flag stays
        inventory.consume(db, o)
    orders.add_history(db, o, o.status, f"Resolved “{o.attention[:120]}”: {body.note}", who(user))
    o.attention = ""
    db.commit()
    return order_detail(number, db, user)


@router.post("/orders/{number}/cancel")
def cancel(number: str, body: NoteIn, db: Db, user: User = P("orders.manage")) -> dict[str, Any]:
    o = orders.lock(db, _order(db, number).id)
    orders.cancel(db, o, body.note, who(user), user.id)
    audit(db, user, "order.cancel", "order", o.number, {"note": body.note})
    db.commit()
    return order_detail(number, db, user)


class OfflinePay(BaseModel):
    amount: Decimal = Field(gt=0)
    method: str = Field(pattern="^(Bank transfer|Cheque|Cash|COD remittance|UPI)$")
    reference: str = Field(min_length=2, max_length=120)


@router.post("/orders/{number}/offline-payment")
def offline_payment(number: str, body: OfflinePay, db: Db, user: User = P("payments.refund")) -> dict[str, Any]:
    o = orders.lock(db, _order(db, number).id)
    orders.record_offline_payment(db, o, body.amount, body.method, body.reference, who(user))
    audit(db, user, "payment.offline", "order", o.number, {"amount": str(body.amount), "method": body.method, "reference": body.reference})
    db.commit()
    return order_detail(number, db, user)


class RefundIn(BaseModel):
    amount: Decimal = Field(gt=0, decimal_places=2)
    reason: str = Field(min_length=3, max_length=300)
    return_id: int | None = None


@router.post("/orders/{number}/refund")
def refund(number: str, body: RefundIn, db: Db, idempotency_key: Annotated[str, Header(min_length=8, max_length=80)], user: User = P("payments.refund")) -> dict[str, Any]:
    o = _order(db, number)
    audit(db, user, "refund.request", "order", o.number, {"amount": str(body.amount), "reason": body.reason})
    db.commit()
    payments.refund(db, o.id, body.amount, body.reason, user, idempotency_key, body.return_id)
    return order_detail(number, db, user)


@router.post("/payments/reconcile")
def reconcile(db: Db, user: User = P("payments.view")) -> dict[str, int]:
    return {"payments": payments.reconcile(db, 0), "refunds": payments.reconcile_refunds(db)}


@router.get("/payments")
def list_payments(db: Db, status: str = "", page: Page = 1, user: User = P("payments.view")) -> dict[str, Any]:
    stmt = select(Payment).order_by(Payment.id.desc())
    if status:
        stmt = stmt.where(Payment.status == status)
    return paginate(db, stmt, page, 40, lambda p: {"id": p.id, "order": p.order.number, "provider": p.provider, "mode": p.mode, "status": p.status, "payment_id": p.provider_payment_id, "gateway_order": p.provider_order_id, "method": p.method, "amount": p.amount, "refunded": p.refunded_amount, "error": p.error, "at": p.created_at})


@router.get("/refunds")
def list_refunds(db: Db, page: Page = 1, user: User = P("payments.view")) -> dict[str, Any]:
    names = lambda r: db.get(Order, r.order_id).number  # noqa: E731
    return paginate(db, select(Refund).order_by(Refund.id.desc()), page, 40, lambda r: {"id": r.id, "order": names(r), "amount": r.amount, "status": r.status, "reason": r.reason, "refund_id": r.provider_refund_id, "error": r.error, "at": r.created_at})


@router.get("/payment-events")
def payment_events(db: Db, page: Page = 1, user: User = P("payments.view")) -> dict[str, Any]:
    return paginate(db, select(PaymentEvent).order_by(PaymentEvent.id.desc()), page, 50, lambda e: {"id": e.id, "event_id": e.event_id, "type": e.event_type, "status": e.status, "error": e.error, "at": e.created_at})


@router.get("/orders/{number}/packing-slip")
def packing_slip(number: str, db: Db, user: User = P("orders.view")) -> Response:
    o = _order(db, number)
    a = o.shipping_address
    from ..india import STATES
    data = invoicing.simple_pdf(db, f"Packing slip {o.number}", [("Ship to", f"{a['name']}\n{a['line1']} {a.get('line2', '')}\n{a['city']}, {STATES[a['state_code']]} {a['pincode']}\n{a['phone']}"), ("Method", o.shipping_method), ("Payment", "Collect cash on delivery" if o.payment_method == "cod" and o.payment_status != "paid" else "Prepaid"), ("Note", o.customer_note or "None")],
                                ["Item", "SKU", "Qty", "Packed"], [95, 45, 18, 22], [[i.name + (f"\nPart of {i.kit_name}" if i.kit_name else ""), i.sku, str(i.qty), ""] for i in o.items], 2, [])
    return pdf(data, f"packing-{o.number}")


@router.get("/orders/{number}/invoice")
def admin_invoice(number: str, db: Db, user: User = P("orders.view")) -> Response:
    inv = db.scalar(select(Invoice).join(Order).where(Order.number == number.upper()))
    if not inv:
        raise ApiError(404, "no_invoice", "The invoice is created once the order is confirmed.")
    return pdf(invoicing.invoice_pdf(inv), inv.number)


@router.get("/invoices")
def invoices(db: Db, page: Page = 1, user: User = P("invoices.manage")) -> dict[str, Any]:
    return paginate(db, select(Invoice).order_by(Invoice.id.desc()), page, 40, lambda i: {"id": i.id, "number": i.number, "date": i.invoice_date, "order": i.order.number, "customer": i.snapshot["customer"]["company"] or i.snapshot["customer"]["name"], "gstin": i.snapshot["customer"]["gstin"],
                    "taxable": i.taxable_value, "cgst": i.cgst, "sgst": i.sgst, "igst": i.igst, "total": i.total})


@router.get("/credit-notes")
def credit_notes(db: Db, page: Page = 1, user: User = P("invoices.manage")) -> dict[str, Any]:
    return paginate(db, select(CreditNote).order_by(CreditNote.id.desc()), page, 40, lambda c: {"id": c.id, "number": c.number, "date": c.note_date, "invoice": c.invoice.number, "order": c.invoice.order.number, "total": c.total, "taxable": c.taxable_value})


@router.get("/credit-notes/{note_id}/pdf")
def credit_pdf(note_id: int, db: Db, user: User = P("invoices.manage")) -> Response:
    c = db.get(CreditNote, note_id)
    if not c:
        raise not_found("That credit note")
    return pdf(invoicing.credit_note_pdf(c), c.number)


# --- shipments and returns -----------------------------------------------------------------------------------------
class ShipIn(BaseModel):
    provider: str = Field(pattern="^(manual|shiprocket)$")
    weight_g: int = Field(gt=0, le=50000)
    length_cm: Decimal = Field(gt=0, le=200)
    width_cm: Decimal = Field(gt=0, le=200)
    height_cm: Decimal = Field(gt=0, le=200)
    courier: str = Field("", max_length=80)
    awb: str = Field("", max_length=60)
    tracking_url: str = Field("", max_length=300, pattern=r"^(https?://.*)?$")
    warehouse_id: int | None = None


@router.post("/orders/{number}/ship")
def ship(number: str, body: ShipIn, db: Db, user: User = P("shipments.manage")) -> dict[str, Any]:
    row, warnings = shipping.create_shipment(db, _order(db, number).id, provider=body.provider, parcel=Parcel(body.weight_g, body.length_cm, body.width_cm, body.height_cm), courier=body.courier, awb=body.awb, tracking_url=body.tracking_url,
                                             warehouse_id=body.warehouse_id, actor=who(user))
    audit(db, user, "shipment.create", "shipment", row.id, {"order": number, "provider": body.provider})
    db.commit()
    return {"order": order_detail(number, db, user), "warnings": warnings}


@router.get("/shipments")
def shipments(db: Db, status: str = "", page: Page = 1, user: User = P("shipments.manage")) -> dict[str, Any]:
    stmt = select(Shipment).order_by(Shipment.id.desc())
    if status:
        stmt = stmt.where(Shipment.status == status)
    return paginate(db, stmt, page, 40, lambda s: {"id": s.id, "order": s.order.number, "direction": s.direction, "provider": s.provider, "courier": s.courier, "awb": s.awb, "status": s.status, "ndr_reason": s.ndr_reason, "label_url": s.label_url, "at": s.created_at})


class TrackIn(BaseModel):
    status: str = Field(pattern="^(shipped|in_transit|out_for_delivery|delivered|ndr|rto|rto_delivered|lost)$")
    location: str = Field("", max_length=160)
    note: str = Field("", max_length=300)


class NdrIn(BaseModel):
    action: str = Field(pattern="^(re-attempt|return)$")
    comment: str = Field(min_length=3, max_length=200)


def _shipment(db: Any, shipment_id: int) -> Shipment:
    s = db.get(Shipment, shipment_id)
    if not s:
        raise not_found("That shipment")
    return s


STAFF_TRACK = {"shipped": "Shipped", "in_transit": "In transit", "out_for_delivery": "Out for delivery", "delivered": "Delivered", "ndr": "Undelivered", "rto": "RTO initiated", "rto_delivered": "RTO delivered", "lost": "Lost"}


@router.post("/shipments/{shipment_id}/track")
def track_manual(shipment_id: int, body: TrackIn, db: Db, user: User = P("shipments.manage")) -> dict[str, Any]:
    """For parcels booked outside an integrated carrier. Integrated shipments take their status from the carrier only."""
    s = _shipment(db, shipment_id)
    if s.provider != "manual":
        raise ApiError(409, "carrier_owned", "This shipment is updated by the courier. Use Refresh tracking.")
    shipping.apply_tracking(db, s.id, STAFF_TRACK[body.status], [shipping.point_now(STAFF_TRACK[body.status], body.location, body.note)], "staff", who(user))
    return order_detail(s.order.number, db, user)


@router.post("/shipments/{shipment_id}/refresh")
def refresh(shipment_id: int, db: Db, user: User = P("shipments.manage")) -> dict[str, Any]:
    s = shipping.refresh(db, _shipment(db, shipment_id))
    return order_detail(s.order.number, db, user)


@router.post("/shipments/{shipment_id}/cancel")
def cancel_shipment(shipment_id: int, db: Db, user: User = P("shipments.manage")) -> dict[str, Any]:
    s = _shipment(db, shipment_id)
    shipping.cancel_shipment(db, s, who(user))
    return order_detail(s.order.number, db, user)


@router.post("/shipments/{shipment_id}/ndr")
def ndr(shipment_id: int, body: NdrIn, db: Db, user: User = P("shipments.manage")) -> dict[str, Any]:
    s = _shipment(db, shipment_id)
    if s.status != "ndr":
        raise ApiError(409, "not_ndr", "This parcel does not have a failed delivery to act on.")
    if s.provider in carriers.PROVIDERS and s.awb:
        try:
            carriers.PROVIDERS[s.provider].ndr_action(s.awb, body.action, body.comment)
        except ShippingError as e:
            raise ApiError(502, "carrier_error", str(e)) from e
    s.ndr_action = f"{body.action}: {body.comment}"[:200]
    o = orders.lock(db, s.order_id)
    if o.attention.startswith("Delivery attempt failed"):
        o.attention = ""
    orders.add_history(db, o, o.status, f"Failed delivery: {s.ndr_action}", who(user))
    db.commit()
    return order_detail(o.number, db, user)


def return_json(r: ReturnRequest) -> dict[str, Any]:
    refund_due = sum((i.order_item.line_total * i.qty / i.order_item.qty for i in r.items), Decimal(0)).quantize(Decimal("0.01"))
    return {"id": r.id, "number": r.number, "kind": r.kind, "status": r.status, "reason": r.reason, "note": r.staff_note, "order": r.order.number, "customer": r.order.customer_name, "at": r.created_at, "items_value": refund_due,
            "items": [{"id": i.id, "name": i.order_item.name, "sku": i.order_item.sku, "qty": i.qty, "disposition": i.disposition} for i in r.items]}


@router.get("/returns")
def returns(db: Db, status: str = "", page: Page = 1, user: User = P("orders.manage")) -> dict[str, Any]:
    stmt = select(ReturnRequest).order_by(ReturnRequest.id.desc())
    if status:
        stmt = stmt.where(ReturnRequest.status == status)
    return paginate(db, stmt, page, 40, return_json)


class DecideIn(BaseModel):
    approve: bool
    note: str = Field("", max_length=500)


class ReceiveReturn(BaseModel):
    warehouse_id: int
    items: dict[int, str]


def _return(db: Any, return_id: int) -> ReturnRequest:
    r = db.get(ReturnRequest, return_id)
    if not r:
        raise not_found("That return")
    return r


@router.post("/returns/{return_id}/decide")
def decide(return_id: int, body: DecideIn, db: Db, user: User = P("orders.manage")) -> dict[str, Any]:
    r = _return(db, return_id)
    shipping.decide_return(db, r, body.approve, body.note, who(user))
    return return_json(r)


@router.post("/returns/{return_id}/pickup")
def pickup(return_id: int, db: Db, user: User = P("shipments.manage")) -> dict[str, Any]:
    _, warnings = shipping.schedule_reverse(db, _return(db, return_id), who(user))
    return {"warnings": warnings}


@router.post("/returns/{return_id}/receive")
def receive(return_id: int, body: ReceiveReturn, db: Db, user: User = P("orders.manage")) -> dict[str, Any]:
    r = _return(db, return_id)
    shipping.receive_return(db, r, body.items, body.warehouse_id, user.id, who(user))
    return return_json(r)


# --- customers, staff, roles ---------------------------------------------------------------------------------------
@router.get("/customers")
def customers(db: Db, q: str = "", page: Page = 1, user: User = P("customers.view")) -> dict[str, Any]:
    stmt = select(User).where(User.is_staff.is_(False)).order_by(User.id.desc())
    if q:
        stmt = stmt.where(or_(User.name.ilike(f"%{q[:80]}%"), User.email.ilike(f"%{q[:80]}%"), User.phone_key == (finder(q) or "-"), User.company_name.ilike(f"%{q[:80]}%")))
    out = paginate(db, stmt, page, 40, lambda u: u)
    stats = {i: (n, s) for i, n, s in db.execute(select(Order.user_id, func.count(), func.sum(Order.grand_total)).where(reports.SOLD, Order.user_id.in_([u.id for u in out["items"]])).group_by(Order.user_id))}
    out["items"] = [{"id": u.id, "name": u.name, "email": u.email, "phone": u.phone, "account_type": u.account_type, "company_name": u.company_name, "verified": bool(u.email_verified_at), "is_active": u.is_active, "joined": u.created_at, "orders": stats.get(u.id, (0, 0))[0], "spent": stats.get(u.id, (0, 0))[1]} for u in out["items"]]
    return out


class ActiveIn(BaseModel):
    is_active: bool


@router.put("/customers/{user_id}/active")
def set_active(user_id: int, body: ActiveIn, db: Db, user: User = P("customers.manage")) -> dict[str, bool]:
    u = db.get(User, user_id)
    if not u or u.is_staff:
        raise not_found("That customer")
    u.is_active = body.is_active
    if not body.is_active:
        db.execute(delete(UserSession).where(UserSession.user_id == u.id))
    audit(db, user, "customer.active", "user", u.id, {"is_active": body.is_active})
    db.commit()
    return {"ok": True}


class StaffIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    role_ids: list[int] = Field(min_length=1)


class StaffEdit(BaseModel):
    role_ids: list[int]
    is_active: bool = True


class RoleIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    description: str = Field("", max_length=200)
    permissions: list[str]


def _grantable(user: User, codes: set[str]) -> None:
    if not codes <= user.permission_codes:
        raise ApiError(403, "cannot_grant", "You can only give permissions that you hold yourself.")


@router.get("/staff")
def staff(db: Db, user: User = P("staff.manage")) -> dict[str, Any]:
    return {"staff": [{"id": u.id, "name": u.name, "email": u.email, "is_active": u.is_active, "two_factor": u.totp_enabled, "roles": [{"id": r.id, "name": r.name} for r in u.roles]} for u in db.scalars(select(User).where(User.is_staff).order_by(User.id))],
            "roles": [{"id": r.id, "name": r.name, "description": r.description, "is_system": r.is_system, "permissions": sorted(p.code for p in r.permissions)} for r in db.scalars(select(Role).order_by(Role.id))],
            "permissions": [{"code": k, "description": v} for k, v in PERMISSIONS.items()]}


@router.post("/staff", status_code=201)
def add_staff(body: StaffIn, request: Request, db: Db, user: User = P("staff.manage")) -> dict[str, str]:
    roles = list(db.scalars(select(Role).where(Role.id.in_(body.role_ids))))
    _grantable(user, {p.code for r in roles for p in r.permissions})
    if db.scalar(select(User.id).where(func.lower(User.email) == body.email.lower())):
        raise ApiError(409, "email_taken", "That email already has an account. Use a separate work email for staff.")
    u = new_user(db, email=body.email.lower(), name=body.name, is_staff=True, password_hash=hash_password(new_token()), roles=roles)
    raw = issue_token(db, u, "reset", 72)
    notify.queue(db, key=f"staff:{u.id}", channel="email", template="staff_invite", recipient=u.email, user_id=u.id, subject="Your staff account", body=f"{user.name} added you to the store team. Choose a password within 72 hours, then turn on two-factor sign-in.", link=f"{config.site_url}/reset-password?token={raw}")
    audit(db, user, "staff.create", "user", u.id, {"roles": [r.name for r in roles]})
    events.record("staff_added", events.HIGH, request, user.id, f"staff account {u.id}, roles: {', '.join(r.name for r in roles)}")
    db.commit()
    return {"message": "Invitation queued."}


@router.put("/staff/{user_id}")
def edit_staff(user_id: int, body: StaffEdit, request: Request, db: Db, user: User = P("staff.manage")) -> dict[str, bool]:
    u = db.get(User, user_id)
    if not u or not u.is_staff:
        raise not_found("That staff member")
    if u.id == user.id:
        raise ApiError(409, "self", "You cannot change your own access. Ask another owner.")
    _grantable(user, u.permission_codes)
    roles = list(db.scalars(select(Role).where(Role.id.in_(body.role_ids))))
    _grantable(user, {p.code for r in roles for p in r.permissions})
    u.roles, u.is_active = roles, body.is_active
    db.execute(delete(UserSession).where(UserSession.user_id == u.id))
    audit(db, user, "staff.update", "user", u.id, {"roles": [r.name for r in roles], "is_active": body.is_active})
    events.record("staff_changed", events.HIGH, request, user.id, f"staff account {u.id}, roles: {', '.join(r.name for r in roles)}, {'active' if body.is_active else 'closed'}")
    db.commit()
    return {"ok": True}


@router.post("/roles", status_code=201)
@router.put("/roles/{role_id}")
def save_role(body: RoleIn, request: Request, db: Db, role_id: int | None = None, user: User = P("staff.manage")) -> dict[str, int]:
    role = db.get(Role, role_id) if role_id else Role()
    if not role:
        raise not_found("That role")
    if role.is_system:
        raise ApiError(409, "system_role", "Built-in roles cannot be edited. Create a new role instead.")
    _grantable(user, set(body.permissions) | {p.code for p in role.permissions})
    role.name, role.description = body.name, body.description
    role.permissions = list(db.scalars(select(Permission).where(Permission.code.in_(body.permissions))))
    db.add(role)
    try:
        db.flush()
    except IntegrityError as e:
        raise ApiError(409, "conflict", "A role with that name exists.") from e
    audit(db, user, "role.save", "role", role.id, {"permissions": body.permissions})
    events.record("role_changed", events.HIGH, request, user.id, f"role {body.name}")
    db.commit()
    return {"id": role.id}


# --- reviews, questions, tickets, quotations -----------------------------------------------------------------------
class Moderate(BaseModel):
    status: str = Field(pattern="^(approved|rejected|pending)$")


class AnswerIn(BaseModel):
    answer: str = Field(max_length=4000)
    status: str = Field("approved", pattern="^(approved|rejected)$")


@router.get("/reviews")
def reviews(db: Db, status: str = "pending", page: Page = 1, user: User = P("reviews.moderate")) -> dict[str, Any]:
    return paginate(db, select(Review).where(Review.status == status).order_by(Review.id.desc()), page, 30, lambda r: {"id": r.id, "product": r.product.name, "slug": r.product.slug, "author": r.user.name, "rating": r.rating, "title": r.title, "body": r.body, "images": r.images, "verified": r.verified_purchase, "status": r.status, "at": r.created_at})


@router.put("/reviews/{review_id}")
def moderate(review_id: int, body: Moderate, db: Db, user: User = P("reviews.moderate")) -> dict[str, bool]:
    r = db.get(Review, review_id)
    if not r:
        raise not_found("That review")
    r.status = body.status
    update_rating(db, r.product_id)
    audit(db, user, "review.moderate", "review", r.id, {"status": body.status})
    db.commit()
    return {"ok": True}


@router.get("/questions")
def questions(db: Db, status: str = "pending", page: Page = 1, user: User = P("reviews.moderate")) -> dict[str, Any]:
    return paginate(db, select(Question).where(Question.status == status).order_by(Question.id.desc()), page, 30, lambda q: {"id": q.id, "product": q.product.name, "slug": q.product.slug, "author": q.user.name, "question": q.question, "answer": q.answer, "status": q.status, "at": q.created_at})


@router.put("/questions/{question_id}")
def answer(question_id: int, body: AnswerIn, db: Db, user: User = P("reviews.moderate")) -> dict[str, bool]:
    q = db.get(Question, question_id)
    if not q:
        raise not_found("That question")
    if body.status == "approved" and not body.answer.strip():
        raise ApiError(422, "answer_required", "Write an answer before publishing.")
    q.answer, q.status, q.answered_at = body.answer.strip(), body.status, utcnow()
    if body.status == "approved":
        notify.queue(db, key=f"question:{q.id}", channel="email", template="question_answered", recipient=q.user.email, user_id=q.user_id, subject=f"Your question about {q.product.name}", body=f"You asked: {q.question}\n\n{q.answer}", link=f"{config.site_url}/products/{q.product.slug}")
    db.commit()
    return {"ok": True}


@router.get("/tickets")
def tickets(db: Db, status: str = "", page: Page = 1, user: User = P("support.manage")) -> dict[str, Any]:
    stmt = select(SupportTicket).options(selectinload(SupportTicket.messages)).order_by(SupportTicket.updated_at.desc())
    if status:
        stmt = stmt.where(SupportTicket.status == status)
    return paginate(db, stmt, page, 30, lambda t: {**ticket_json(t, True), "order": db.get(Order, t.order_id).number if t.order_id else None})


class TicketReply(BaseModel):
    body: str = Field("", max_length=5000)
    internal: bool = False
    status: str = Field("waiting", pattern="^(open|waiting|resolved)$")


@router.post("/tickets/{ticket_id}")
def reply(ticket_id: int, body: TicketReply, db: Db, user: User = P("support.manage")) -> dict[str, Any]:
    t = db.get(SupportTicket, ticket_id)
    if not t:
        raise not_found("That ticket")
    if body.body.strip():
        if not body.internal and not t.answered_at:
            t.answered_at = utcnow()
        m = TicketMessage(body=body.body.strip(), author_id=user.id, from_staff=True, internal=body.internal)
        t.messages.append(m)
        db.flush()
        if not body.internal:
            notify.queue(db, key=f"ticket-reply:{m.id}", channel="email", template="ticket_reply", recipient=t.email, user_id=t.user_id, subject=f"Re: {t.subject} ({t.number})", body=m.body, link=f"{config.site_url}/account/support" if t.user_id else "")
    t.status, t.assigned_to_id, t.updated_at = body.status, user.id, utcnow()
    db.commit()
    return ticket_json(t, True)


@router.get("/quotations")
def quotations(db: Db, status: str = "", page: Page = 1, user: User = P("quotes.manage")) -> dict[str, Any]:
    stmt = select(Quotation).order_by(Quotation.id.desc())
    if status:
        stmt = stmt.where(Quotation.status == status)
    return paginate(db, stmt, page, 30, lambda q: quotation_json(q, True))


class QuoteItemIn(BaseModel):
    variant_id: int
    qty: int = Field(gt=0)
    unit_price: Decimal = Field(ge=0)


class QuotePrice(BaseModel):
    items: list[QuoteItemIn] = Field(min_length=1, max_length=200)
    shipping_charge: Decimal = Field(Decimal(0), ge=0)
    valid_until: date
    terms: str = Field("", max_length=4000)
    send: bool = False


@router.put("/quotations/{quote_id}")
def price_quote(quote_id: int, body: QuotePrice, db: Db, user: User = P("quotes.manage")) -> dict[str, Any]:
    q = db.scalar(select(Quotation).where(Quotation.id == quote_id).with_for_update(of=Quotation))
    if not q:
        raise not_found("That quotation")
    if q.status not in ("requested", "sent"):
        raise ApiError(409, "closed", "This quotation is already closed.")
    if body.valid_until < utcnow().astimezone(invoicing.IST).date():
        raise ApiError(422, "past_date", "Choose a validity date in the future.", {"field": "valid_until"})
    q.items[:] = [QuotationItem(**i.model_dump()) for i in body.items]
    q.shipping_charge, q.valid_until, q.terms = body.shipping_charge, body.valid_until, body.terms
    if body.send:
        q.status = "sent"
        raw = new_token()
        from ..security.core import sha256
        q.access_token_hash = sha256(raw)
        notify.queue(db, key=f"quote-sent:{q.id}:{sha256(raw)[:12]}", channel="email", template="quote_ready", recipient=q.email, user_id=q.user_id, subject=f"Your quotation {q.number}", body=f"Your quotation is ready and valid until {body.valid_until:%d %b %Y}. Open it to review, download or approve it.", link=f"{config.site_url}/quotations/{q.number}?token={raw}")
    audit(db, user, "quotation.price", "quotation", q.id, {"sent": body.send, "total": str(sum(i.unit_price * i.qty for i in body.items))})
    db.commit()
    db.refresh(q)
    return quotation_json(q, True)


@router.post("/quotations/{quote_id}/decline")
def decline_quote(quote_id: int, db: Db, user: User = P("quotes.manage")) -> dict[str, bool]:
    q = db.get(Quotation, quote_id)
    if not q or q.status not in ("requested", "sent"):
        raise ApiError(409, "closed", "This quotation is already closed.")
    q.status = "declined"
    db.commit()
    return {"ok": True}


@router.get("/quotations/{quote_id}/pdf")
def quote_pdf(quote_id: int, db: Db, user: User = P("quotes.manage")) -> Response:
    q = db.get(Quotation, quote_id)
    if not q:
        raise not_found("That quotation")
    return pdf(quotation_document(db, q), q.number)


@router.get("/quotations/{quote_id}/po")
def quote_po(quote_id: int, db: Db, user: User = P("quotes.manage")) -> Response:
    q = db.get(Quotation, quote_id)
    if not q or not q.po_file:
        raise not_found("That file")
    return pdf(storage.read_private(q.po_file), f"PO-{q.number}")


# --- marketing -----------------------------------------------------------------------------------------------------
class CampaignIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    subject: str = Field(min_length=2, max_length=200)
    body: str = Field(min_length=10, max_length=10000)
    audience: str = Field("newsletter", pattern="^(newsletter|customers)$")


@router.get("/campaigns")
def campaigns(db: Db, page: Page = 1, user: User = P("marketing.manage")) -> dict[str, Any]:
    return paginate(db, select(Campaign).order_by(Campaign.id.desc()), page, 30, lambda c: {"id": c.id, "name": c.name, "subject": c.subject, "body": c.body, "audience": c.audience, "status": c.status, "queued": c.queued_count, "at": c.created_at})


@router.post("/campaigns", status_code=201)
def add_campaign(body: CampaignIn, db: Db, user: User = P("marketing.manage")) -> dict[str, int]:
    c = Campaign(**body.model_dump())
    db.add(c)
    db.commit()
    return {"id": c.id}


def audience(db: Any, kind: str) -> list[str]:
    """Only people who opted in, and never anyone who has unsubscribed since."""
    off = set(db.scalars(select(NewsletterSubscriber.email).where(NewsletterSubscriber.is_active.is_(False))))
    if kind == "newsletter":
        found = db.scalars(select(NewsletterSubscriber.email).where(NewsletterSubscriber.is_active))
    else:
        found = db.scalars(select(User.email).where(User.is_active, User.email_verified_at.is_not(None), User.preferences["marketing"].astext == "true"))
    return sorted(set(found) - off)


@router.get("/campaigns/audience/{kind}")
def audience_size(kind: str, db: Db, user: User = P("marketing.manage")) -> dict[str, int]:
    return {"count": len(audience(db, kind))}


@router.post("/campaigns/{campaign_id}/send")
def send_campaign(campaign_id: int, db: Db, user: User = P("marketing.manage")) -> dict[str, int]:
    from urllib.parse import quote
    c = db.scalar(select(Campaign).where(Campaign.id == campaign_id).with_for_update())
    if not c or c.status != "draft":
        raise ApiError(409, "already_sent", "This campaign was already sent.")
    people = audience(db, c.audience)
    if not people:
        raise ApiError(409, "no_audience", "Nobody in this audience has opted in yet.")
    for email in people:
        link = f"{config.site_url}/unsubscribe?email={quote(email)}&sig={sign(email, 'unsubscribe')}"
        notify.queue(db, key=f"campaign:{c.id}:{email}", channel="email", template="campaign", recipient=email, subject=c.subject, body=c.body + f"\n\nTo stop these emails: {link}")
    c.status, c.queued_count = "queued", len(people)
    audit(db, user, "campaign.send", "campaign", c.id, {"recipients": len(people)})
    db.commit()
    return {"queued": len(people)}


# --- settings, logs, reports ---------------------------------------------------------------------------------------
@router.get("/settings")
def settings(db: Db, user: User = P("settings.manage")) -> dict[str, Any]:
    return store_settings.all_settings(db)


@router.put("/settings/{group}")
def save_settings(group: str, body: dict[str, Any], db: Db, user: User = P("settings.manage")) -> dict[str, Any]:
    import re

    from ..india import STATES, gstin_valid
    if group == "seller":
        if body.get("gstin"):
            body["gstin"] = str(body["gstin"]).strip().upper()
            if not gstin_valid(body["gstin"]):
                raise ApiError(422, "bad_gstin", "Enter a valid 15-character GSTIN.", {"field": "gstin"})
            body["state_code"] = body["gstin"][:2]
        if body.get("state_code") and body["state_code"] not in STATES:
            raise ApiError(422, "bad_state", "Choose a valid state.", {"field": "state_code"})
    if group == "notifications":
        for k in ("staff_email", "low_stock_email"):
            if body.get(k) and not re.fullmatch(r"[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+", str(body[k])):
                raise ApiError(422, "bad_email", "Enter one valid email address.", {"field": k})
    if group == "branding":
        for k, v in body.items():
            if k.startswith("color_") and not re.fullmatch(r"#[0-9a-fA-F]{6}", str(v)):
                raise ApiError(422, "bad_colour", "Use a six-digit colour such as #1f5eff.", {"field": k})
    if group == "seo" and body.get("ga_measurement_id") and not re.fullmatch(r"G-[A-Z0-9]{4,20}", body["ga_measurement_id"]):
        raise ApiError(422, "bad_ga", "A Google Analytics ID looks like G-XXXXXXX.", {"field": "ga_measurement_id"})
    if group == "social":
        for k, v in body.items():
            if v and not str(v).startswith("https://"):
                raise ApiError(422, "bad_link", "Social links must start with https://", {"field": k})
    before = dict(store_settings.get(db, group)) if group in store_settings.DEFAULTS else {}
    out = store_settings.save(db, group, body)
    audit(db, user, "settings.update", "settings", group, {"changed": {k: [str(before.get(k))[:120], str(v)[:120]] for k, v in body.items() if before.get(k) != v}})
    db.commit()
    return out


# --- security and privacy --------------------------------------------------------------------------------------------
@router.get("/security")
def security_log(db: Db, level: Annotated[str, Query(pattern="^(|info|warn|high)$")] = "", kind: Annotated[str, Query(max_length=40)] = "", page: Page = 1, user: User = P("audit.view")) -> dict[str, Any]:
    stmt = select(SecurityEvent).order_by(SecurityEvent.id.desc())
    if level:
        stmt = stmt.where(SecurityEvent.level == level)
    if kind:
        stmt = stmt.where(SecurityEvent.kind == kind)
    out = paginate(db, stmt, page, 50, lambda e: {"id": e.id, "at": e.created_at, "kind": e.kind, "level": e.level, "ip": str(e.ip or ""), "who": e.user.email if e.user else "", "path": e.path, "detail": e.detail, "request_id": e.request_id})
    day = utcnow() - timedelta(days=1)
    out["today"] = dict(db.execute(select(SecurityEvent.kind, func.count()).where(SecurityEvent.created_at > day).group_by(SecurityEvent.kind)).all())
    no_step = db.scalar(select(func.count()).select_from(User).where(User.is_staff, User.is_active, User.totp_enabled.is_(False)))
    out["controls"] = [
        {"name": "Two-step sign-in for staff", "ok": not no_step, "detail": "Every staff account uses it." if not no_step else f"{no_step} staff accounts have not set it up. They cannot open the admin until they do."},
        {"name": "Customer data encryption", "ok": bool(config.data_key), "detail": "Phone numbers, street addresses and purchase orders are encrypted." if config.data_key else "Set DATA_KEY on the server."},
        {"name": "Visitor check (Turnstile)", "ok": bool(config.turnstile_site_key and config.turnstile_secret_key), "detail": "Guards sign-up, password reset, support and quotations." if config.turnstile_site_key else "Add the free Cloudflare Turnstile keys on the server."},
        {"name": "Security emails", "ok": config.email_ready, "detail": f"Alerts go to {notify.staff_address(store_settings.all_settings(db))}." if config.email_ready else "Alerts wait until email is set up."},
        {"name": "Copies of the logs", "ok": bool(config.uploads_backup_bucket), "detail": "Encrypted and kept for 400 days." if config.uploads_backup_bucket else "Add a private bucket, so that logs outlive the server."}]
    return out


@router.post("/security/sign-out-everyone")
def sign_out_everyone(request: Request, db: Db, user: User = P("staff.manage")) -> dict[str, int]:
    """For an incident: ends every session, of customers and staff, including this one."""
    n = db.execute(delete(UserSession)).rowcount
    audit(db, user, "security.sign_out_everyone", detail={"sessions": n})
    events.record("everyone_signed_out", events.HIGH, request, user.id, f"{n} sessions")
    db.commit()
    return {"sessions": n}


def _customer(db: Any, user_id: int) -> User:
    u = db.get(User, user_id)
    if not u or u.is_staff:
        raise not_found("That customer")
    return u


@router.get("/customers/{user_id}/data")
def customer_data(user_id: int, request: Request, db: Db, user: User = P("customers.manage")) -> Response:
    """For a privacy request that arrives by email or phone. The customer can also download this alone."""
    from fastapi.encoders import jsonable_encoder
    from fastapi.responses import JSONResponse
    u = _customer(db, user_id)
    audit(db, user, "privacy.copy", "user", u.id)
    events.record("customer_data_copied", events.WARN, request, user.id, f"customer {u.id}")
    data = jsonable_encoder(privacy.export(db, u))
    db.commit()
    return JSONResponse(data, headers={"Content-Disposition": f'attachment; filename="customer-{u.id}.json"'})


@router.post("/customers/{user_id}/erase")
def customer_erase(user_id: int, request: Request, db: Db, user: User = P("customers.manage")) -> dict[str, bool]:
    u = _customer(db, user_id)
    privacy.erase(db, u, request)
    audit(db, user, "privacy.erased", "user", user_id)
    db.commit()
    return {"ok": True}


@router.get("/audit-logs")
def audit_logs(db: Db, action: str = "", page: Page = 1, user: User = P("audit.view")) -> dict[str, Any]:
    stmt = select(AuditLog).order_by(AuditLog.id.desc())
    if action:
        stmt = stmt.where(AuditLog.action.like(f"{action}%"))
    return paginate(db, stmt, page, 50, lambda a: {"id": a.id, "at": a.created_at, "actor": a.actor.email if a.actor else "system", "action": a.action, "entity": a.entity, "entity_id": a.entity_id, "detail": a.detail})


@router.get("/notifications")
def notification_log(db: Db, status: str = "", page: Page = 1, user: User = P("support.manage")) -> dict[str, Any]:
    stmt = select(Notification).where(Notification.channel != "web").order_by(Notification.id.desc())
    if status:
        stmt = stmt.where(Notification.status == status)
    return paginate(db, stmt, page, 50, lambda n: {"id": n.id, "channel": n.channel, "template": n.template, "recipient": n.recipient, "subject": n.subject, "status": n.status, "attempts": n.attempts, "error": n.error, "at": n.created_at, "sent_at": n.sent_at})


@router.get("/reports")
def report_list(user: User = P("reports.view")) -> list[dict[str, str]]:
    return [{"name": k, "label": v} for k, v in reports.REPORTS.items()]


@router.get("/reports/{name}")
def run_report(name: str, db: Db, start: date | None = None, end: date | None = None, format: Annotated[str, Query(pattern="^(json|csv|xlsx)$")] = "json", user: User = P("reports.view")) -> Any:
    if name not in reports.REPORTS:
        raise not_found("That report")
    needs = {"payments": "payments.view", "gst": "invoices.manage", "credit-notes": "invoices.manage", "customers": "customers.view"}.get(name)
    if needs and needs not in user.permission_codes:
        raise ApiError(403, "forbidden", "Your role does not allow this report.")
    a, b = _range(start, end)
    head, rows = reports.report(db, name, a, b, "costs.view" in user.permission_codes)
    if format == "json":
        return {"columns": head, "rows": rows[:200], "total": len(rows)}
    audit(db, user, "report.export", "report", name, {"start": str(a), "end": str(b), "rows": len(rows)})
    db.commit()
    data, mime = (reports.to_csv(head, rows), "text/csv") if format == "csv" else (reports.to_xlsx(head, rows), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    return Response(data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{name}-{a}-{b}.{format}"'})


# --- project template parts ----------------------------------------------------------------------------------------
class TemplatePart(BaseModel):
    variant_id: int | None = None
    name: str = Field("", max_length=240)
    qty: int = Field(1, ge=1)
    reason: str = Field("", max_length=300)
    is_optional: bool = False


@router.get("/projects/{template_id}/parts")
def template_parts(template_id: int, db: Db, user: User = P("content.manage")) -> list[dict[str, Any]]:
    t = db.get(ProjectTemplate, template_id)
    if not t:
        raise not_found("That project")
    return [{"variant_id": i.variant_id, "name": i.name or (i.variant.label if i.variant else ""), "product": i.variant.label if i.variant else None, "sku": i.variant.sku if i.variant else "", "qty": i.qty, "reason": i.reason, "is_optional": i.is_optional} for i in t.items]


@router.put("/projects/{template_id}/parts")
def save_parts(template_id: int, body: list[TemplatePart], db: Db, user: User = P("content.manage")) -> dict[str, int]:
    t = db.get(ProjectTemplate, template_id)
    if not t:
        raise not_found("That project")
    if any(not i.variant_id and not i.name.strip() for i in body):
        raise ApiError(422, "part_name", "Give every part a name or choose its product.")
    t.items[:] = [ProjectTemplateItem(**i.model_dump(), position=n) for n, i in enumerate(body)]
    db.flush()
    # The same part usually appears in several projects, so choosing its product once fills in the others.
    also = 0
    for i in body:
        if i.variant_id and i.name.strip():
            also += db.execute(update(ProjectTemplateItem).where(ProjectTemplateItem.variant_id.is_(None), ProjectTemplateItem.name == i.name).values(variant_id=i.variant_id)).rowcount
    audit(db, user, "projects.parts", "projects", t.id, {"count": len(body), "also_linked": also})
    db.commit()
    return {"count": len(body), "also_linked": also}


# --- AI tools ------------------------------------------------------------------------------------------------------
@router.get("/ai/insights")
def insights(db: Db, user: User = P("ai.use")) -> dict[str, Any]:
    """Counted from our own data. No AI involved, so nothing here can be made up."""
    return {"provider": providers.provider_name(), "search": reports.search_insights(db), "slow_stock": reports.slow_stock(db) if "costs.view" in user.permission_codes else [{k: v for k, v in r.items() if k != "value_at_cost"} for r in reports.slow_stock(db)], "bundles": reports.bundles(db)}


class DraftIn(BaseModel):
    kind: str = Field(pattern="^(product_description|product_seo|review_summary|ticket_reply|marketing|sales_summary)$")
    entity_id: int | None = None
    prompt: str = Field("", max_length=1000)


@router.post("/ai/drafts", status_code=201)
def make_draft(body: DraftIn, db: Db, user: User = P("ai.use")) -> dict[str, Any]:
    from ..ai import drafts
    d = drafts.generate(db, body.kind, body.entity_id, body.prompt, user)
    return draft_json(db, d)


def draft_json(db: Any, d: AIDraft) -> dict[str, Any]:
    name = ""
    if d.entity_id and d.kind.startswith(("product", "review")):
        p = db.get(Product, d.entity_id)
        name = p.name if p else ""
    return {"id": d.id, "kind": d.kind, "entity_id": d.entity_id, "entity": name, "content": d.content, "status": d.status, "at": d.created_at}


@router.get("/ai/drafts")
def drafts_list(db: Db, status: str = "pending", page: Page = 1, user: User = P("ai.use")) -> dict[str, Any]:
    return paginate(db, select(AIDraft).where(AIDraft.status == status).order_by(AIDraft.id.desc()), page, 30, lambda d: draft_json(db, d))


class DraftDecision(BaseModel):
    approve: bool
    content: dict[str, str] | None = None


@router.put("/ai/drafts/{draft_id}")
def decide_draft(draft_id: int, body: DraftDecision, db: Db, user: User = P("ai.use")) -> dict[str, Any]:
    """Only approval by someone who may edit that thing puts the text live. Prices and stock are never part of a draft."""
    d = db.scalar(select(AIDraft).where(AIDraft.id == draft_id).with_for_update())
    if not d or d.status != "pending":
        raise ApiError(409, "decided", "This draft was already handled.")
    if body.approve:
        content = {**d.content, **{k: v for k, v in (body.content or {}).items() if k in d.content}}
        if d.kind in ("product_description", "product_seo"):
            if "products.manage" not in user.permission_codes:
                raise ApiError(403, "forbidden", "Your role cannot publish product changes.")
            p = db.scalars(select(Product).where(Product.id == d.entity_id).options(*catalog.PRODUCT_LOAD)).unique().first()
            if not p:
                raise not_found("That product")
            if d.kind == "product_description":
                p.short_description, p.description = content["short_description"][:400], clean.html(content["description"])
            else:
                p.seo_title, p.seo_description = content["seo_title"][:120], content["seo_description"][:300]
            search.reindex(db, p)
        d.content = content
    d.status, d.decided_by_id = "approved" if body.approve else "rejected", user.id
    audit(db, user, f"ai_draft.{d.status}", "ai_draft", d.id, {"kind": d.kind, "entity_id": d.entity_id})
    db.commit()
    return draft_json(db, d)
