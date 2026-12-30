"""Public catalogue and content."""
import time
from decimal import Decimal
from typing import Annotated, Any
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..ai import assistant, projects, providers
from ..ai.providers import AIError
from ..config import config
from ..errors import ApiError, not_found
from ..india import STATES, Pincode
from ..integrations import storage
from ..models import (
    Banner,
    BlogPost,
    Brand,
    Category,
    Collection,
    ContentPage,
    Faq,
    NewsletterSubscriber,
    Order,
    OrderItem,
    Product,
    ProductVariant,
    ProjectTemplate,
    Question,
    Review,
    StockAlert,
    User,
    WishlistItem,
    utcnow,
)
from ..security.core import rate_limit
from ..services import catalog, notify, privacy, search, shipping, store_settings
from .deps import CurrentUser, Db, MaybeUser, Page, paginate
from .schemas import BomIn, QuestionIn, ReviewIn

router = APIRouter(tags=["catalogue"])


def _live(model: Any) -> list[Any]:
    now = utcnow()
    return [model.is_active, (model.starts_at.is_(None)) | (model.starts_at <= now), (model.ends_at.is_(None)) | (model.ends_at > now)]


@router.get("/store")
def store(db: Db) -> dict[str, Any]:
    """Everything the page shell needs in one request: branding, navigation, announcements."""
    s = store_settings.all_settings(db)
    counts = dict(db.execute(select(Product.category_id, func.count()).where(Product.status == "active").group_by(Product.category_id)).all())
    cats = [c for c in db.scalars(select(Category).where(Category.is_active).order_by(Category.position, Category.name))]
    kids: dict[int | None, list[Category]] = {}
    for c in cats:
        kids.setdefault(c.parent_id, []).append(c)

    def node(c: Category) -> dict[str, Any]:
        children = [node(k) for k in kids.get(c.id, [])]
        return {"name": c.name, "slug": c.slug, "art": c.art, "image": c.image_url, "count": counts.get(c.id, 0) + sum(k["count"] for k in children), "children": children}
    seller = s["seller"]
    return {**{g: s[g] for g in store_settings.PUBLIC_GROUPS}, "seller": {k: seller[k] for k in ("legal_name", "address", "gstin", "cin", "grievance_officer", "grievance_title", "grievance_contact")},
            "checkout": {k: s["checkout"][k] for k in ("free_shipping_above", "guest_checkout", "cod_enabled")}, "return_window_days": s["shipping"]["return_window_days"],
            "loyalty": {"enabled": s["loyalty"]["enabled"], "earn_per_100": s["loyalty"]["earn_per_100"], "point_value": s["loyalty"]["point_value"]},
            "assistant": {"enabled": s["ai"]["assistant_enabled"], "greeting": s["ai"]["greeting"], "mode": "ai" if providers.provider_name() else "catalogue",
                          "helper": {"enabled": s["ai"]["helper_enabled"], "seconds": s["ai"]["helper_seconds"], "message": s["ai"]["helper_message"]}},
            "payments_mode": config.razorpay_mode, "categories": [node(c) for c in kids.get(None, [])],
            "announcements": [{"title": b.title, "link_url": b.link_url} for b in db.scalars(select(Banner).where(Banner.placement == "announcement", *_live(Banner)).order_by(Banner.position))],
            "states": [{"code": k, "name": v} for k, v in sorted(STATES.items(), key=lambda x: x[1])]}


_front: dict[str, Any] = {"until": 0.0, "page": None}


@router.get("/home")
def home(db: Db) -> dict[str, Any]:
    """The most expensive answer of the store, and the same for everyone. Kept for ten seconds, so that a rush does not work it out again and again."""
    if not config.is_prod:  # tests and local work see each change at once
        return _home(db)
    if time.monotonic() > _front["until"]:
        _front["until"] = time.monotonic() + 10  # first, so that only one request does the work while the others get the last answer
        _front["page"] = _home(db)
    return _front["page"] or _home(db)


def _home(db: Session) -> dict[str, Any]:
    def shelf(**kw: Any) -> list[dict]:
        return search.search(db, per_page=10, log_for=False, facets=False, **kw)["items"]
    def parts_first(**kw: Any) -> list[dict]:
        """Single parts. A small catalogue shows its kits here too, so the row is not half empty."""
        found = shelf(kind="simple", **kw)
        return found if len(found) >= 5 else shelf(**kw)
    banners = [{k: getattr(b, k) for k in ("placement", "title", "subtitle", "image_url", "mobile_image_url", "video_url", "theme", "link_url", "link_label")}
               for b in db.scalars(select(Banner).where(Banner.placement.in_(("hero", "promo")), *_live(Banner)).order_by(Banner.position, Banner.id))]
    templates = db.scalars(select(ProjectTemplate).where(ProjectTemplate.is_published, ProjectTemplate.is_featured).limit(6))
    posts = db.scalars(select(BlogPost).where(BlogPost.is_published).order_by(BlogPost.published_at.desc()).limit(3))
    return {"banners": banners,
            "best_sellers": parts_first(sort="popularity"), "new_arrivals": shelf(sort="newest"), "deals": parts_first(on_offer=True, sort="popularity"),
            "kits": shelf(kind="kit", sort="popularity"), "projects": [projects.template_json(db, t) for t in templates], "brands": brands(db), "posts": [post_card(p) for p in posts]}


@router.get("/products")
@router.get("/search", dependencies=[Depends(rate_limit("search", 120, 60))])
def list_products(request: Request, db: Db, user: MaybeUser, q: Annotated[str, Query(max_length=200)] = "", category: str | None = None, brand: Annotated[list[str] | None, Query()] = None,
                  tag: str | None = None, collection: str | None = None, kind: Annotated[str | None, Query(pattern="^(simple|kit)$")] = None, min_price: Annotated[Decimal | None, Query(ge=0, le=10_000_000)] = None,
                  max_price: Annotated[Decimal | None, Query(ge=0, le=10_000_000)] = None, in_stock: bool = False, min_rating: Annotated[float | None, Query(ge=1, le=5)] = None, offer: bool = False,
                  voltage: str | None = None, current: str | None = None, origin: Annotated[list[str] | None, Query()] = None, sort: Annotated[str, Query(pattern="^(relevance|popularity|newest|price_asc|price_desc|rating|origin)$")] = "relevance", page: Page = 1,
                  per_page: Annotated[int, Query(ge=1, le=60)] = 24) -> dict[str, Any]:
    specs: dict[str, list[str]] = {}
    for k, v in request.query_params.multi_items():
        if k.startswith("spec_") and len(specs) < 12:
            specs.setdefault(k[5:], []).append(v[:300])
    return search.search(db, q=q, category=category, brand=brand, tag=tag, collection=collection, kind=kind, min_price=min_price, max_price=max_price, in_stock=in_stock, min_rating=min_rating,
                         on_offer=offer, voltage=voltage, current=current, origin=origin, specs=specs, sort=sort, page=page, per_page=per_page, log_for=user)


@router.get("/search/suggest", dependencies=[Depends(rate_limit("suggest", 240, 60))])
def suggest(db: Db, q: Annotated[str, Query(max_length=80)] = "") -> dict[str, Any]:
    return search.suggest(db, q)


@router.get("/products/by-ids")
def by_ids(db: Db, ids: Annotated[str, Query(max_length=400)]) -> list[dict[str, Any]]:
    """Recently viewed and comparison lists, which live in the browser."""
    wanted = [int(x) for x in ids.split(",") if x.isdigit()][:24]
    return catalog.cards(db, catalog.fetch_products(db, wanted))


@router.get("/products/compare")
def compare(db: Db, ids: Annotated[str, Query(max_length=100)]) -> dict[str, Any]:
    found = catalog.fetch_products(db, [int(x) for x in ids.split(",") if x.isdigit()][:4])
    details = [catalog.detail(db, catalog.get_product(db, p.slug)) for p in found]
    labels: dict[str, None] = {}
    for d in details:
        labels.update(dict.fromkeys(s["label"] for s in d["specs"]))
    keep = ("id", "name", "slug", "sku", "variant_id", "price", "regular_price", "in_stock", "stock", "image", "art", "brand", "voltage", "current", "power_rating", "dimensions", "weight", "warranty", "rating",
            "rating_count", "min_qty", "max_qty", "kind")
    return {"products": [{**{k: d[k] for k in keep}, "specs": {s["label"]: f"{s['value']} {s['unit']}".strip() for s in d["specs"]}} for d in details], "spec_labels": list(labels)}


@router.get("/products/{slug}")
def product(slug: str, db: Db) -> dict[str, Any]:
    p = catalog.get_product(db, slug)
    if not p:
        raise not_found("That product")
    data = catalog.detail(db, p)
    spread = dict(db.execute(select(Review.rating, func.count()).where(Review.product_id == p.id, Review.status == "approved").group_by(Review.rating)).all())
    data["rating_spread"] = {str(i): spread.get(i, 0) for i in range(5, 0, -1)}
    data["ai_available"] = bool(providers.provider_name())
    return data


@router.get("/products/{slug}/reviews")
def reviews(slug: str, db: Db, page: Page = 1) -> dict[str, Any]:
    stmt = select(Review).join(Product, Product.id == Review.product_id).where(Product.slug == slug, Review.status == "approved").order_by(Review.id.desc())
    return paginate(db, stmt, page, 8, lambda r: {"id": r.id, "rating": r.rating, "title": r.title, "body": r.body, "images": r.images, "verified": r.verified_purchase, "author": r.user.name.split()[0], "date": r.created_at})


@router.post("/products/{slug}/reviews", status_code=201, dependencies=[Depends(rate_limit("review", 10, 3600))])
def add_review(slug: str, body: ReviewIn, user: CurrentUser, db: Db) -> dict[str, Any]:
    p = _active(db, slug)
    if any(not storage.is_ours(u) for u in body.images):
        raise ApiError(422, "bad_image", "Upload review photos through the form.")
    bought = db.scalar(select(OrderItem.id).join(Order).where(Order.user_id == user.id, OrderItem.product_id == p.id, Order.delivered_at.is_not(None)).limit(1))
    values = {**body.model_dump(), "verified_purchase": bool(bought), "status": "pending"}
    db.execute(insert(Review).values(product_id=p.id, user_id=user.id, **values).on_conflict_do_update(index_elements=["product_id", "user_id"], set_=values))
    update_rating(db, p.id)
    db.commit()
    return {"status": "pending", "message": "Thank you. Your review will appear once our team has checked it."}


@router.post("/uploads/review-image", dependencies=[Depends(rate_limit("review-upload", 20, 3600))])
def review_image(user: CurrentUser, file: Annotated[UploadFile, File()]) -> dict[str, str]:
    return {"url": storage.save_image(file.file.read(8 * 1024 * 1024 + 1), "reviews", 1200)}


@router.get("/products/{slug}/questions")
def questions(slug: str, db: Db, page: Page = 1) -> dict[str, Any]:
    stmt = select(Question).join(Product, Product.id == Question.product_id).where(Product.slug == slug, Question.status == "approved").order_by(Question.id.desc())
    return paginate(db, stmt, page, 10, lambda q: {"id": q.id, "question": q.question, "answer": q.answer, "author": q.user.name.split()[0], "date": q.created_at})


@router.post("/products/{slug}/questions", status_code=201, dependencies=[Depends(rate_limit("question", 10, 3600))])
def ask(slug: str, body: QuestionIn, user: CurrentUser, db: Db) -> dict[str, str]:
    db.add(Question(product_id=_active(db, slug).id, user_id=user.id, question=body.question))
    db.commit()
    return {"message": "Thank you. We will email you when our team answers."}


@router.post("/products/{slug}/explain", dependencies=[Depends(rate_limit("explain", 15, 3600))])
def explain(slug: str, db: Db) -> dict[str, Any]:
    try:
        return assistant.explain(db, _active(db, slug))
    except AIError as e:
        raise ApiError(503, "ai_unavailable", "The AI explanation is not available right now.") from e


def _active(db: Any, slug: str) -> Product:
    p = db.scalar(select(Product).where(Product.slug == slug, Product.status == "active"))
    if not p:
        raise not_found("That product")
    return p


def update_rating(db: Any, product_id: int) -> None:
    db.flush()
    avg, n = db.execute(select(func.avg(Review.rating), func.count()).where(Review.product_id == product_id, Review.status == "approved")).one()
    p = db.get(Product, product_id)
    p.rating_avg, p.rating_count = Decimal(avg or 0).quantize(Decimal("0.01")), n


class AlertIn(BaseModel):
    variant_id: int
    email: EmailStr


@router.post("/stock-alerts", status_code=201, dependencies=[Depends(rate_limit("stock-alert", 20, 3600))])
def stock_alert(body: AlertIn, db: Db) -> dict[str, str]:
    if not db.get(ProductVariant, body.variant_id):
        raise not_found("That product")
    db.execute(insert(StockAlert).values(variant_id=body.variant_id, email=body.email.lower()).on_conflict_do_update(index_elements=["variant_id", "email"], set_={"notified_at": None}))
    db.commit()
    return {"message": "We will email you once when it is back in stock."}


class PinIn(BaseModel):
    pincode: Pincode
    variant_id: int | None = None
    qty: int = 1


@router.post("/shipping/check", dependencies=[Depends(rate_limit("pincode", 60, 600))])
def pin_check(body: PinIn, db: Db) -> dict[str, Any]:
    v = db.get(ProductVariant, body.variant_id) if body.variant_id else None
    qty = max(1, min(body.qty, 1000))
    if v and v.product.kind == "kit":
        parts = catalog.load_variants(db, [i.variant_id for i in v.product.kit_items if not i.is_optional])
        items = [(parts[i].product, q * qty) for i, q in catalog.kit_components(v.product)]
    else:
        items = [(v.product, qty)] if v else []
    price = catalog.Pricer(db).unit(v, qty)[0] * qty if v else Decimal(0)
    states = shipping.states_for_pin(body.pincode)
    if not states:
        raise ApiError(422, "bad_pincode", "That PIN code does not exist. Please check it.", {"field": "pincode"})
    return {**shipping.options(db, items, body.pincode, None, price), "states": [STATES[s] for s in states]}


@router.get("/brands")
def brands(db: Db) -> list[dict[str, Any]]:
    rows = db.execute(select(Brand, func.count(Product.id)).join(Product, (Product.brand_id == Brand.id) & (Product.status == "active")).where(Brand.is_active).group_by(Brand.id).order_by(Brand.name))
    return [{"name": b.name, "slug": b.slug, "description": b.description, "logo_url": b.logo_url, "count": n} for b, n in rows]


@router.get("/categories")
def categories(db: Db) -> list[dict[str, Any]]:
    return store(db)["categories"]


@router.get("/categories/{slug}")
def category(slug: str, db: Db) -> dict[str, Any]:
    tree = catalog.category_tree(db)
    c = next((x for x in tree.values() if x.slug == slug and x.is_active), None)
    if not c:
        raise not_found("That category")
    return {"name": c.name, "slug": c.slug, "description": c.description, "art": c.art, "image": c.image_url, "seo_title": c.seo_title, "seo_description": c.seo_description,
            "breadcrumb": [{"name": x.name, "slug": x.slug} for x in catalog.ancestors(tree, c.id)],
            "children": [{"name": x.name, "slug": x.slug, "art": x.art, "image": x.image_url} for x in sorted(tree.values(), key=lambda x: x.position) if x.parent_id == c.id and x.is_active]}


@router.get("/collections/{slug}")
def collection(slug: str, db: Db) -> dict[str, Any]:
    c = db.scalar(select(Collection).where(Collection.slug == slug, Collection.is_active))
    if not c:
        raise not_found("That collection")
    return {"name": c.name, "slug": c.slug, "description": c.description}


# --- projects ------------------------------------------------------------------------------------------------------
@router.get("/projects")
def list_projects(db: Db) -> list[dict[str, Any]]:
    return [projects.template_json(db, t) for t in db.scalars(select(ProjectTemplate).where(ProjectTemplate.is_published).order_by(ProjectTemplate.is_featured.desc(), ProjectTemplate.id))]


@router.get("/projects/{slug}")
def project(slug: str, db: Db) -> dict[str, Any]:
    t = db.scalar(select(ProjectTemplate).where(ProjectTemplate.slug == slug, ProjectTemplate.is_published))
    if not t:
        raise not_found("That project")
    return projects.template_json(db, t, full=True)


@router.post("/bom/match", dependencies=[Depends(rate_limit("bom", 20, 600))])
def bom_match(body: BomIn, db: Db) -> dict[str, Any]:
    """BOM tool: one part per line, with an optional quantity such as "10 x HC-SR04" or "HC-SR04, 10"."""
    import re
    rows, missing = [], []
    for raw in [x.strip() for x in body.text.splitlines() if x.strip()][:60]:
        m = re.match(r"^(\d{1,5})\s*(?:x|×|\*|nos?\.?|pcs?\.?|,|\t)\s*(.+)$", raw, re.I) or None
        n = re.match(r"^(.+?)(?:\s*[,\t;]\s*|\s+x\s*|\s+×\s*|\s+qty\s*:?\s*)(\d{1,5})\s*(?:nos?|pcs?)?\.?$", raw, re.I)
        text, qty = (m[2], int(m[1])) if m else (n[1], int(n[2])) if n else (raw, 1)
        found = search.search(db, q=text, per_page=4, log_for=False, facets=False)["items"]
        if found:
            rows.append({"line": raw, "qty": max(1, min(qty, 10000)), "matches": found})
        else:
            missing.append(raw)
    return {"rows": rows, "missing": missing}


# --- content -------------------------------------------------------------------------------------------------------
def post_card(p: BlogPost) -> dict[str, Any]:
    return {k: getattr(p, k) for k in ("slug", "kind", "title", "excerpt", "cover_url", "author", "published_at")}


@router.get("/posts")
def posts(db: Db, kind: str | None = None, page: Page = 1) -> dict[str, Any]:
    stmt = select(BlogPost).where(BlogPost.is_published).order_by(BlogPost.published_at.desc(), BlogPost.id.desc())
    return paginate(db, stmt.where(BlogPost.kind == kind) if kind else stmt, page, 12, post_card)


@router.get("/posts/{slug}")
def post(slug: str, db: Db) -> dict[str, Any]:
    p = db.scalar(select(BlogPost).where(BlogPost.slug == slug, BlogPost.is_published))
    if not p:
        raise not_found("That article")
    return {**post_card(p), "body": p.body, "updated_at": p.updated_at}


@router.get("/pages/{slug}")
def page_content(slug: str, db: Db) -> dict[str, Any]:
    p = db.scalar(select(ContentPage).where(ContentPage.slug == slug, ContentPage.is_published))
    if not p:
        raise not_found("That page")
    return {"slug": p.slug, "title": p.title, "body": p.body, "seo_description": p.seo_description, "updated_at": p.updated_at, "needs_review": p.needs_review}


@router.get("/faqs")
def faqs(db: Db) -> list[dict[str, Any]]:
    return [{"question": f.question, "answer": f.answer, "category": f.category} for f in db.scalars(select(Faq).where(Faq.is_published).order_by(Faq.category, Faq.position, Faq.id))]


class NewsletterIn(BaseModel):
    email: EmailStr


class NewsletterConfirm(NewsletterIn):
    sig: str = Field(max_length=100)


@router.post("/newsletter", status_code=201, dependencies=[Depends(rate_limit("newsletter", 5, 3600))])
def newsletter(body: NewsletterIn, db: Db) -> dict[str, str]:
    """Asks the owner of the address first. Nobody can sign up someone else."""
    from ..security.core import new_token, sign
    email = body.email.lower()
    row = db.scalar(select(NewsletterSubscriber).where(NewsletterSubscriber.email == email))
    if not (row and row.is_active):
        db.execute(insert(NewsletterSubscriber).values(email=email, is_active=False).on_conflict_do_nothing(index_elements=["email"]))
        notify.queue(db, key=f"newsletter:{new_token()[:16]}", channel="email", template="newsletter_confirm", recipient=email, subject="Do you want our emails?",
                     body="Someone, probably you, asked for new parts and project ideas at this address. Open the link to say yes. If it was not you, do nothing and we will not write again.",
                     link=f"{config.site_url}/unsubscribe?{urlencode({'email': email, 'sig': sign(email, 'newsletter'), 'join': 1})}")
    db.commit()
    return {"message": "Check your email and open the link to finish."}


@router.post("/newsletter/confirm", dependencies=[Depends(rate_limit("newsletter-confirm", 20, 3600))])
def confirm_newsletter(body: NewsletterConfirm, request: Request, db: Db) -> dict[str, str]:
    from ..security.core import same, sign
    email = body.email.lower()
    if not same(body.sig, sign(email, "newsletter")):
        raise ApiError(400, "bad_link", "That link is not valid.")
    db.execute(insert(NewsletterSubscriber).values(email=email, is_active=True).on_conflict_do_update(index_elements=["email"], set_={"is_active": True}))
    privacy.consent(db, request, "newsletter", email, newsletter=True)
    db.commit()
    return {"message": "You are on the list. Every email has a link to stop."}


@router.get("/newsletter/unsubscribe", dependencies=[Depends(rate_limit("unsubscribe", 30, 3600))])
def unsubscribe(email: Annotated[str, Query(max_length=254)], sig: Annotated[str, Query(max_length=100)], request: Request, db: Db) -> dict[str, str]:
    from ..security.core import same, sign
    if not same(sig, sign(email.lower(), "unsubscribe")):
        raise ApiError(400, "bad_link", "That link is not valid.")
    row = db.scalar(select(NewsletterSubscriber).where(NewsletterSubscriber.email == email.lower()))
    if row and row.is_active:
        row.is_active = False
    who = db.scalar(select(User).where(func.lower(User.email) == email.lower()))
    if who and (who.preferences.get("marketing") or who.preferences.get("cart_reminders")):
        who.preferences = {**who.preferences, "marketing": False, "cart_reminders": False}
    privacy.consent(db, request, "unsubscribe", email, who.id if who else None, newsletter=False, marketing=False)
    db.commit()
    return {"message": "You will not receive any more marketing emails."}


# --- wishlist ------------------------------------------------------------------------------------------------------
@router.get("/wishlist")
def wishlist(user: CurrentUser, db: Db) -> list[dict[str, Any]]:
    ids = list(db.scalars(select(WishlistItem.product_id).where(WishlistItem.user_id == user.id).order_by(WishlistItem.id.desc())))
    return catalog.cards(db, catalog.fetch_products(db, ids))


@router.put("/wishlist/{product_id}")
def wish(product_id: int, user: CurrentUser, db: Db) -> dict[str, bool]:
    if not db.scalar(select(Product.id).where(Product.id == product_id, Product.status == "active")):
        raise not_found("That product")
    db.execute(insert(WishlistItem).values(user_id=user.id, product_id=product_id).on_conflict_do_nothing())
    db.commit()
    return {"ok": True}


@router.delete("/wishlist/{product_id}")
def unwish(product_id: int, user: CurrentUser, db: Db) -> dict[str, bool]:
    row = db.scalar(select(WishlistItem).where(WishlistItem.user_id == user.id, WishlistItem.product_id == product_id))
    if row:
        db.delete(row)
        db.commit()
    return {"ok": True}


# --- feeds ---------------------------------------------------------------------------------------------------------
@router.get("/sitemap")
def sitemap(db: Db) -> dict[str, Any]:
    def rows(model: Any, *where: Any) -> list[dict[str, Any]]:
        return [{"slug": s, "updated_at": u} for s, u in db.execute(select(model.slug, model.updated_at).where(*where).limit(45000))]
    return {"products": rows(Product, Product.status == "active"), "categories": rows(Category, Category.is_active), "posts": rows(BlogPost, BlogPost.is_published),
            "pages": rows(ContentPage, ContentPage.is_published), "projects": rows(ProjectTemplate, ProjectTemplate.is_published), "brands": rows(Brand, Brand.is_active)}


@router.get("/feeds/google-merchant.xml")
def merchant_feed(db: Db) -> Response:
    """Google Merchant Center product feed. Products without a photo are left out, because Google rejects them."""
    from xml.sax.saxutils import escape as e
    if not store_settings.get(db, "seo")["merchant_feed_enabled"]:
        raise not_found("That feed")
    site, brand = config.site_url, store_settings.get(db, "branding")["name"]
    items = []
    ids = list(db.scalars(select(Product.id).where(Product.status == "active", Product.is_demo.is_(False)).limit(20000)))
    for p, c in zip(ps := catalog.fetch_products(db, ids), catalog.cards(db, ps), strict=True):
        if not c["image"]:
            continue
        image = c["image"] if c["image"].startswith("http") else site + c["image"]
        items.append(f"<item><g:id>{e(c['sku'])}</g:id><g:title>{e(p.name)}</g:title><g:description>{e(p.short_description or p.name)}</g:description><g:link>{site}/products/{e(p.slug)}</g:link>"
                     f"<g:image_link>{e(image)}</g:image_link><g:availability>{'in_stock' if c['in_stock'] else 'out_of_stock'}</g:availability><g:price>{c['regular_price']} INR</g:price>"
                     + (f"<g:sale_price>{c['price']} INR</g:sale_price>" if c["price"] < c["regular_price"] else "")
                     + f"<g:brand>{e(c['brand'] or brand)}</g:brand><g:mpn>{e(p.model_number or c['sku'])}</g:mpn><g:condition>new</g:condition></item>")
    xml = f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0" xmlns:g="http://base.google.com/ns/1.0"><channel><title>{e(brand)}</title><link>{site}</link><description>{e(brand)} products</description>{"".join(items)}</channel></rss>'
    return Response(xml, media_type="application/xml")
