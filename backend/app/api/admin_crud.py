"""One audited CRUD implementation for the simple admin modules. The registry is the allow-list: a field that is not listed
here cannot be read or written through this API."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import Boolean, Date, DateTime, Integer, Numeric, String, Text, or_, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import DataError, IntegrityError

from ..ai import knowledge
from ..errors import ApiError, not_found
from ..models import (
    Banner,
    BlogPost,
    Brand,
    Category,
    Collection,
    ContentPage,
    Coupon,
    Faq,
    KnowledgeDoc,
    ProjectTemplate,
    Promotion,
    SearchSynonym,
    ShippingRestriction,
    ShippingRule,
    SpecDefinition,
    Supplier,
    Tag,
    TaxClass,
    User,
    Warehouse,
    utcnow,
)
from ..security.core import audit, require_staff
from ..services import clean
from .deps import Db, Page, paginate

router = APIRouter(prefix="/admin/r", tags=["admin"])

R = dict[str, Any]
# Stand-in studio pictures in frontend/public/studio. A product shows one of these until it has its own photo.
ART = """uno mega pi protoboard nano esp32 pico bluepill imu current ina rs485 can stepstick dips dip28
mosfet transistor dht11 dht22 bme gas esp01 oled lcd multimeter analyser ultrasonic tfluna lidar pir acrylic
kit-arduino kit-avoider kit-iot kit-lab kit-industrial kit-irrigation kit-ai soil pump leds buzzer driver driver-small driver-high relay buttons bluetooth
zigbee nrf lora gsm gps bms charger buck boost gearmotor n20 motor-encoder servo servo-metal stepper byj
bldc resistors capacitors diodes chassis chassis-4wd amr robot robot-line robot-custom probe ir line solar standoffs iron
iron-pen screwdriver stripper crimper wheel mecanum wheel-rubber knob speed spool jst jumpers breadboard arm arm-kit gripper
cell pack lipo sla holder charger-wall psu adapter-usb adapter camera rfid rfid-kit""".split()
STATES_FIELD = {"kind": "states"}
RESOURCES: dict[str, R] = {
    "categories": {"model": Category, "perm": "products.manage", "label": "Categories", "list": ["name", "slug", "parent_id", "position", "is_active"], "order": [Category.parent_id.nulls_first(), Category.position],
                   "fields": {"name": {}, "slug": {}, "parent_id": {"ref": "categories"}, "description": {"kind": "textarea"}, "art": {"options": ART}, "image_url": {"kind": "image"}, "position": {}, "is_active": {}, "seo_title": {}, "seo_description": {"kind": "textarea"}}},
    "brands": {"model": Brand, "perm": "products.manage", "label": "Brands", "list": ["name", "slug", "is_active"], "fields": {"name": {}, "slug": {}, "description": {"kind": "textarea"}, "logo_url": {"kind": "image"}, "website": {}, "is_active": {}}},
    "tags": {"model": Tag, "perm": "products.manage", "label": "Tags", "list": ["name", "slug"], "fields": {"name": {}, "slug": {}}},
    "collections": {"model": Collection, "perm": "products.manage", "label": "Collections", "list": ["name", "slug", "is_active"], "fields": {"name": {}, "slug": {}, "description": {"kind": "textarea"}, "is_active": {}}},
    "tax-classes": {"model": TaxClass, "perm": "settings.manage", "label": "GST rates", "list": ["name", "rate", "notes"], "fields": {"name": {}, "rate": {"help": "Percent, such as 18"}, "notes": {}}},
    "spec-definitions": {"model": SpecDefinition, "perm": "products.manage", "label": "Specification fields", "list": ["label", "key", "unit", "group", "is_filterable"], "order": [SpecDefinition.group, SpecDefinition.position],
                         "fields": {"key": {"help": "Lowercase id used in filters, such as wifi"}, "label": {}, "unit": {}, "data_type": {"options": ["text", "number"]}, "group": {}, "category_slugs": {"kind": "list", "help": "Category slugs that use this field. Leave empty for all."}, "is_filterable": {}, "position": {}}},
    "synonyms": {"model": SearchSynonym, "perm": "products.manage", "label": "Search synonyms", "list": ["term", "expansions"], "fields": {"term": {}, "expansions": {"kind": "list"}}},
    "warehouses": {"model": Warehouse, "perm": "inventory.manage", "label": "Warehouses", "list": ["code", "name", "pincode", "priority", "is_active"], "fields": {"code": {}, "name": {}, "address": {"kind": "textarea"}, "pincode": {}, "state_code": {"kind": "state"},
                   "pickup_location": {"help": "Exact pickup name in Shiprocket"}, "priority": {"help": "Higher ships first"}, "is_active": {}}},
    "suppliers": {"model": Supplier, "perm": "inventory.manage", "label": "Suppliers", "list": ["name", "contact_name", "phone", "lead_time_days", "is_active"], "fields": {"name": {}, "contact_name": {}, "email": {}, "phone": {}, "gstin": {}, "address": {"kind": "textarea"}, "lead_time_days": {}, "is_active": {}}},
    "coupons": {"model": Coupon, "perm": "marketing.manage", "label": "Coupons", "list": ["code", "kind", "value", "used_count", "ends_at", "is_active"], "fields": {"code": {}, "description": {}, "kind": {"options": ["percent", "fixed", "free_shipping"]}, "value": {}, "max_discount": {}, "min_order": {},
                "category_id": {"ref": "categories"}, "product_id": {"ref": "products"}, "first_order_only": {}, "usage_limit": {}, "per_customer_limit": {}, "used_count": {"readonly": True}, "starts_at": {}, "ends_at": {}, "is_active": {}}},
    "promotions": {"model": Promotion, "perm": "marketing.manage", "label": "Sales and promotions", "list": ["name", "label", "kind", "value", "starts_at", "ends_at", "is_active"], "fields": {"name": {}, "label": {"help": "Shown on the product, such as Flash sale"}, "kind": {"options": ["percent", "fixed"]}, "value": {},
                   "category_id": {"ref": "categories"}, "product_id": {"ref": "products"}, "min_qty": {}, "starts_at": {}, "ends_at": {}, "is_active": {}}},
    "shipping-rules": {"model": ShippingRule, "perm": "settings.manage", "label": "Store shipping rates", "list": ["name", "method", "base_rate", "max_weight_g", "is_active"], "fields": {"name": {}, "method": {"help": "Rules with the same method compete, and the highest priority wins"}, "state_codes": STATES_FIELD,
                       "min_weight_g": {}, "max_weight_g": {}, "base_rate": {}, "per_extra_500g": {}, "cod_allowed": {}, "est_days_min": {}, "est_days_max": {}, "priority": {}, "is_active": {}}},
    "shipping-restrictions": {"model": ShippingRestriction, "perm": "settings.manage", "label": "Shipping restrictions", "list": ["shipping_class", "message", "block_cod_only", "is_active"], "fields": {"shipping_class": {"options": ["lithium", "hazardous", "standard"]}, "state_codes": STATES_FIELD,
                              "pincode_prefixes": {"kind": "list"}, "message": {}, "block_cod_only": {}, "is_active": {}}},
    "banners": {"model": Banner, "perm": "marketing.manage", "label": "Banners and announcements", "list": ["title", "placement", "position", "is_active"], "fields": {"placement": {"options": ["hero", "promo", "announcement"], "help": "Hero: the large home page slider. Promo: the two tiles beside it. Announcement: the bar at the top."}, "title": {}, "subtitle": {}, "image_url": {"kind": "image", "help": "Hero 2400 x 1000, promo 1200 x 900. Leave the left half quiet for the heading."}, "mobile_image_url": {"kind": "image", "help": "1080 x 1350, for phones. Without it, phones show the wide picture."}, "video_url": {"kind": "text", "help": "A short silent MP4 that plays behind the heading. The picture shows first."}, "theme": {"options": ["dark", "light"], "help": "Dark puts white text on the picture. Light puts dark text on it."}, "link_url": {}, "link_label": {}, "position": {}, "starts_at": {}, "ends_at": {}, "is_active": {}}},
    "pages": {"model": ContentPage, "perm": "content.manage", "label": "Pages and policies", "list": ["title", "slug", "needs_review", "is_published"], "fields": {"title": {}, "slug": {}, "body": {"kind": "html"}, "seo_description": {"kind": "textarea"}, "needs_review": {"help": "Untick once the business has approved this text"}, "is_published": {}}},
    "posts": {"model": BlogPost, "perm": "content.manage", "label": "Blogs and tutorials", "list": ["title", "kind", "is_published", "published_at"], "fields": {"title": {}, "slug": {}, "kind": {"options": ["blog", "tutorial", "guide"]}, "excerpt": {"kind": "textarea"}, "body": {"kind": "html"}, "cover_url": {"kind": "image"}, "author": {}, "is_published": {}, "published_at": {}}},
    "faqs": {"model": Faq, "perm": "content.manage", "label": "FAQs", "list": ["question", "category", "position", "is_published"], "fields": {"question": {}, "answer": {"kind": "textarea"}, "category": {}, "position": {}, "is_published": {}}},
    "knowledge": {"model": KnowledgeDoc, "perm": "content.manage", "label": "AI knowledge", "list": ["title", "kind", "is_approved"], "fields": {"title": {}, "kind": {"options": ["tutorial", "datasheet", "manual", "policy"]}, "product_id": {"ref": "products"}, "source_url": {}, "body": {"kind": "textarea"},
                  "is_approved": {"help": "The assistant reads approved documents only"}}},
    "projects": {"model": ProjectTemplate, "perm": "content.manage", "label": "Project templates", "list": ["title", "skill_level", "controller", "is_featured", "is_published"], "fields": {"title": {}, "slug": {}, "summary": {"kind": "textarea"}, "overview": {"kind": "textarea"}, "skill_level": {"options": ["beginner", "intermediate", "advanced"]},
                 "controller": {}, "build_hours": {}, "keywords": {"kind": "list"}, "connections": {"kind": "json", "help": 'Rows such as {"from": "ESP32 GPIO 5", "to": "L298N IN1", "note": ""}'}, "resources": {"kind": "json", "help": 'Rows such as {"title": "", "url": ""}'}, "image_url": {"kind": "image", "help": "1600 x 1200"}, "art": {"options": ART}, "is_featured": {}, "is_published": {}}},
}


def field_meta(model: Any, name: str, extra: R) -> R:
    col = model.__table__.columns[name]
    t = col.type
    kind = extra.get("kind") or ("select" if "options" in extra else "ref" if "ref" in extra else "bool" if isinstance(t, Boolean) else "datetime" if isinstance(t, DateTime) else "date" if isinstance(t, Date)
                                 else "money" if isinstance(t, Numeric) else "int" if isinstance(t, Integer) else "json" if isinstance(t, JSONB) else "textarea" if isinstance(t, Text) else "text")
    default = col.default.arg if col.default is not None and not callable(col.default.arg) else [] if kind in ("list", "json", "states") else None
    return {"name": name, "kind": kind, "required": not col.nullable and col.default is None and col.server_default is None, "max": getattr(t, "length", None), "default": default,
            **{k: extra[k] for k in ("options", "ref", "help", "readonly") if k in extra}}


def resource(name: str, user: User) -> R:
    r = RESOURCES.get(name)
    if not r:
        raise not_found("That admin module")
    if r["perm"] not in user.permission_codes:
        raise ApiError(403, "forbidden", "Your role does not allow this action.")
    return r


def coerce(meta: R, value: Any) -> Any:
    label = meta["name"].replace("_", " ")

    def bad(why: str) -> ApiError:
        return ApiError(422, "invalid_field", f"{label.capitalize()}: {why}", {"field": meta["name"]})
    if value in ("", None):
        if meta["kind"] in ("list", "json", "states"):
            return []
        if meta["required"]:
            raise bad("this is required.")
        return "" if meta["kind"] in ("text", "textarea", "html", "select", "state", "image") and value == "" else None
    try:
        match meta["kind"]:
            case "bool":
                if not isinstance(value, bool):
                    raise ValueError
                return value
            case "int" | "ref":
                return int(value)
            case "money":
                return Decimal(str(value))
            case "datetime":
                d = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
                if d.tzinfo is None:
                    from ..services.invoicing import IST
                    d = d.replace(tzinfo=IST)
                return d
            case "date":
                return date.fromisoformat(str(value))
            case "list" | "states":
                if not isinstance(value, list) or len(value) > 200:
                    raise ValueError
                return [str(v).strip()[:120] for v in value if str(v).strip()]
            case "json":
                if not isinstance(value, list) or len(str(value)) > 20000:
                    raise ValueError
                return value
            case "html":
                return clean.html(str(value))
            case "select":
                if value not in meta["options"]:
                    raise ValueError
                return value
    except (ValueError, TypeError, InvalidOperation) as e:
        raise bad("that value is not valid.") from e
    text = str(value).strip()
    if meta["max"] and len(text) > meta["max"]:
        raise bad(f"keep this under {meta['max']} characters.")
    if meta["name"].endswith("_url") and not text.startswith(("https://", "http://", "/")):
        raise bad("use a full web address or a path starting with /.")
    return text


def row_json(r: R, row: Any) -> R:
    return {"id": row.id, **{f: getattr(row, f) for f in r["fields"]}, "created_at": row.created_at, "updated_at": row.updated_at}


@router.get("")
def index(user: User = Depends(require_staff)) -> list[R]:
    return [{"name": k, "label": r["label"]} for k, r in RESOURCES.items() if r["perm"] in user.permission_codes]


@router.get("/{name}/meta")
def meta(name: str, user: User = Depends(require_staff)) -> R:
    r = resource(name, user)
    return {"name": name, "label": r["label"], "list": r["list"], "fields": [field_meta(r["model"], f, x) for f, x in r["fields"].items()]}


@router.get("/{name}")
def list_rows(name: str, db: Db, q: str = "", page: Page = 1, per_page: int = 50, user: User = Depends(require_staff)) -> R:
    r = resource(name, user)
    m = r["model"]
    stmt = select(m).order_by(*(r.get("order") or [m.id.desc()]))
    if q:
        cols = [getattr(m, f) for f in r["fields"] if isinstance(m.__table__.columns[f].type, String)]
        stmt = stmt.where(or_(*[c.ilike(f"%{q[:80]}%") for c in cols[:4]]))
    return paginate(db, stmt, page, max(1, min(per_page, 500)), lambda row: row_json(r, row))


@router.get("/{name}/{row_id}")
def get_row(name: str, row_id: int, db: Db, user: User = Depends(require_staff)) -> R:
    r = resource(name, user)
    row = db.get(r["model"], row_id)
    if not row:
        raise not_found("That record")
    return row_json(r, row)


def _write(db: Any, name: str, r: R, row: Any, body: R, user: User, action: str) -> R:
    changed = {}
    for f, extra in r["fields"].items():
        m = field_meta(r["model"], f, extra)
        if extra.get("readonly"):
            continue
        if f in body:
            value = coerce(m, body[f])
            if getattr(row, f, None) != value:
                changed[f] = str(value)[:200]
            if value is not None or r["model"].__table__.columns[f].nullable:
                setattr(row, f, value)
        elif action == "create" and m["required"] and f != "slug":
            raise ApiError(422, "invalid_field", f"{f.replace('_', ' ').capitalize()} is required.", {"field": f})
    if "slug" in r["fields"]:
        row.slug = clean.slugify(row.slug or getattr(row, "name", None) or getattr(row, "title", "") or "item")
    if name == "coupons":
        row.code = row.code.upper().replace(" ", "")
    if name == "synonyms":
        row.term = row.term.lower()
    if name == "categories" and row.id and row.parent_id:
        from ..services import catalog
        if row.parent_id in catalog.descendants(catalog.category_tree(db), row.id):
            raise ApiError(422, "loop", "A category cannot sit inside itself.", {"field": "parent_id"})
    if name == "suppliers" and row.gstin or name == "warehouses" and row.pincode:
        import re

        from ..india import gstin_valid
        if name == "suppliers" and not gstin_valid(row.gstin):
            raise ApiError(422, "invalid_field", "Enter a valid 15-character GSTIN.", {"field": "gstin"})
        if name == "warehouses" and not re.fullmatch(r"[1-9]\d{5}", row.pincode):
            raise ApiError(422, "invalid_field", "Enter a 6-digit PIN code.", {"field": "pincode"})
    if name == "posts" and row.is_published and not row.published_at:
        row.published_at = utcnow()
    db.add(row)
    try:
        db.flush()
        if name == "knowledge":
            knowledge.index(db, row)
        audit(db, user, f"{name}.{action}", name, row.id, {"changed": changed})
        db.commit()
    except IntegrityError as e:
        db.rollback()
        dup = "unique" in str(e.orig).lower()
        raise ApiError(409, "conflict", "That name, code or slug is already used." if dup else "Those values do not fit together. Check amounts, dates and links.") from e
    except DataError as e:
        db.rollback()
        raise ApiError(422, "invalid", "One of those values is too long or out of range.") from e
    return row_json(r, row)


@router.post("/{name}", status_code=201)
def create(name: str, body: R, db: Db, user: User = Depends(require_staff)) -> R:
    r = resource(name, user)
    return _write(db, name, r, r["model"](), body, user, "create")


@router.put("/{name}/{row_id}")
def update(name: str, row_id: int, body: R, db: Db, user: User = Depends(require_staff)) -> R:
    r = resource(name, user)
    row = db.get(r["model"], row_id)
    if not row:
        raise not_found("That record")
    return _write(db, name, r, row, body, user, "update")


@router.delete("/{name}/{row_id}")
def delete(name: str, row_id: int, db: Db, user: User = Depends(require_staff)) -> dict[str, bool]:
    r = resource(name, user)
    row = db.get(r["model"], row_id)
    if not row:
        raise not_found("That record")
    try:
        db.delete(row)
        db.flush()
    except IntegrityError as e:
        db.rollback()
        raise ApiError(409, "in_use", "This is used elsewhere, so it cannot be deleted. Switch it off instead.") from e
    audit(db, user, f"{name}.delete", name, row_id)
    db.commit()
    return {"ok": True}
