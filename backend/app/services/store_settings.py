"""Admin-editable settings. Defaults live here; anything changed in the admin is stored in the settings table.
API keys are deliberately absent: they come from the environment only."""
import copy
import time
from typing import Any

from sqlalchemy.orm import Session

from ..models import Setting

# The owner's pictures for the store design. Social apps and email readers need JPG, everything else is WebP.
ARTWORK = {**{k: f"/studio/scenes/{k}.webp" for k in (
    *(f"robot-{x}" for x in ("avatar", "hello", "cart", "parcel", "search", "shelf", "unplugged", "repair")),
    *(f"wide-{x}" for x in ("development-boards", "sensors", "robotics", "electronics", "communication-modules", "power-and-batteries", "tools-and-accessories", "educational-kits")),
    *(f"page-{x}" for x in ("products", "kits", "offers", "new-arrivals", "best-sellers", "sign-in")), "buyer-school", "buyer-college", "buyer-company")},
    "share": "/studio/scenes/share.jpg", "mail-header": "/studio/scenes/mail-header.jpg"}

DEFAULTS: dict[str, dict[str, Any]] = {
    "branding": {
        "name": "Botandbot", "tagline": "Build. Innovate. Create.", "logo_url": "", "logo_dark_url": "",
        "favicon_url": "", "color_primary": "#1452f0", "color_ink": "#0b1424", "color_accent": "#0fa3c4",
    },
    "contact": {
        "email": "intellektgenie@gmail.com", "phone": "+91 95000 72201", "phone_alt": "+91 96770 20049",
        "whatsapp": "", "hours": "",
        "address": "62/1A, Marutha Kutty St, near KK Pudhur EB office, Saibaba Colony, Kuppakonam Pudur, "
                   "Coimbatore, Tamil Nadu 641038",
    },
    "social": {"instagram": "", "youtube": "", "linkedin": "", "facebook": "", "x": "", "github": ""},
    "seller": {  # printed on invoices and used to decide CGST+SGST or IGST
        "legal_name": "Intellekt Genie Pvt Ltd", "gstin": "", "pan": "", "cin": "", "state_code": "33",
        "address": "62/1A, Marutha Kutty St, near KK Pudhur EB office, Saibaba Colony, Kuppakonam Pudur, "
                   "Coimbatore, Tamil Nadu 641038",
        "invoice_prefix": "INV", "credit_prefix": "CN", "invoice_footer": "",
        "grievance_officer": "", "grievance_title": "Grievance Officer", "grievance_contact": "", "nodal_contact": "",
    },
    "checkout": {
        "guest_checkout": True, "cod_enabled": True, "cod_max_order": 5000, "cod_fee": 40,
        "free_shipping_above": 999, "shipping_gst_rate": 18, "reservation_minutes": 30, "cart_days": 30,
        "min_order": 0,
    },
    "shipping": {"provider": "manual", "default_pickup_pincode": "641038", "handling_days": 1,
                 "return_window_days": 7, "max_parcel_weight_g": 30000},
    "loyalty": {"enabled": True, "earn_per_100": 1, "point_value": 1, "max_redeem_pct": 20, "min_redeem": 50,
                "referral_points": 50},
    "ai": {"assistant_enabled": True, "daily_messages_guest": 15, "daily_messages_user": 60,
           "greeting": "Tell me what you want to build, and I'll find parts that work together.", "extra_guidance": "",
           # The genie who offers help after some time in the store
           "helper_enabled": True, "helper_seconds": 70, "helper_message": "Dei kanna, help venum ha da?"},
    "home": {"sections": ["hero", "categories", "best_sellers", "projects", "deals", "kits", "new_arrivals", "brands",
                          "guides"],
             # Pictures of the wide panels. Change them in the admin under Pictures.
             "builder_image": "/studio/scenes/section-builder.webp", "bulk_image": "/studio/scenes/section-bulk.webp", "about_image": "/studio/scenes/section-about.webp"},
    # Pictures that have no other home: page headers, the store robot, wide category banners. Keys are in picture_slots.
    "artwork": {"pictures": ARTWORK},
    "seo": {"default_description": "Buy robotics kits, development boards, sensors, motors and electronic components "
                                   "online in India.",
            "google_site_verification": "", "ga_measurement_id": "", "merchant_feed_enabled": True},
    "notifications": {"staff_email": "", "staff_alerts": True, "daily_summary": True, "low_stock_email": "", "abandoned_cart_hours": 24, "abandoned_cart_enabled": True,
                      "whatsapp_templates": {}},
    # How long personal data is kept. Orders and invoices never go below eight years, because company and tax law need them.
    "launch": {"ticked": []},  # tasks on the launch checklist that only a person can confirm
    "privacy": {"inactive_years": 3, "order_years": 8, "ticket_years": 3},
    "localisation": {"languages": ["en"]},
    "demo": {"is_demo_catalogue": False},
}
PUBLIC_GROUPS = ("branding", "contact", "social", "home", "artwork", "seo", "localisation", "demo")

_cache: tuple[float, dict[str, dict]] | None = None
_TTL = 15.0


def all_settings(db: Session) -> dict[str, dict]:
    global _cache
    if _cache and time.monotonic() - _cache[0] < _TTL:
        return _cache[1]
    merged = copy.deepcopy(DEFAULTS)
    for row in db.query(Setting).all():
        if row.key in merged:
            merged[row.key].update({k: v for k, v in row.value.items() if k in merged[row.key]})
    _cache = (time.monotonic(), merged)
    return merged


def get(db: Session, group: str) -> dict[str, Any]:
    return all_settings(db)[group]


def clear_cache() -> None:
    global _cache
    _cache = None


def save(db: Session, group: str, values: dict[str, Any]) -> dict[str, Any]:
    from ..errors import ApiError
    if group not in DEFAULTS:
        raise ApiError(404, "not_found", "That settings group does not exist.")
    clean: dict[str, Any] = {}
    for key, value in values.items():
        if key not in DEFAULTS[group]:
            raise ApiError(422, "unknown_setting", f"“{key}” is not a setting in {group}.")
        default = DEFAULTS[group][key]
        numeric = isinstance(default, (int, float)) and not isinstance(default, bool)
        ok = (isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0) if numeric \
            else isinstance(value, type(default))
        if not ok:
            raise ApiError(422, "invalid_setting", f"“{key}” has the wrong kind of value.")
        clean[key] = value
    row = db.get(Setting, group) or Setting(key=group, value={})
    row.value = {**row.value, **clean}
    db.add(row)
    db.flush()
    clear_cache()
    return {**copy.deepcopy(DEFAULTS[group]), **row.value}
