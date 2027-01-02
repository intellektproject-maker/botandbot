"""Set up a store.
  python -m app.seed                      roles, categories, GST rates, pages, FAQs, shipping rules. Safe on a live store: it only adds what is missing.
  python -m app.seed --demo               the same, plus five sample products, the projects and the guides. Refused in production unless you add --yes.
  python -m app.seed --demo-full          the same with 111 sample products. For the automated tests and for trying the store at full size.
  python -m app.seed --remove-demo        takes the demo products off sale.
  python -m app.seed reset-two-step EMAIL for a staff member who lost the phone and the recovery codes. They must set it up again.
  python -m app.seed change-login OLD NEW gives a staff member another login email, without a message to the old one. Open links of that person stop working.
  python -m app.seed rename-store NAME [OLD]  gives the store another name: in the settings, pages, guides, FAQs, banners, categories, brands and products. Orders, invoices and messages keep the old one.
  python -m app.seed create-admin EMAIL   makes the first owner account and prints a one-time link to choose a password."""
import json
import sys
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import String, func, or_, select, update

from ..ai import knowledge
from ..api.admin import ProductIn, VariantIn, save_product
from ..config import config
from ..db import SessionLocal
from ..models import (
    Banner,
    BlogPost,
    Brand,
    Category,
    ContentPage,
    Coupon,
    Faq,
    InventoryLevel,
    KnowledgeDoc,
    Permission,
    Product,
    ProductLink,
    ProductVariant,
    ProjectTemplate,
    ProjectTemplateItem,
    Promotion,
    Role,
    SearchSynonym,
    Setting,
    ShippingRestriction,
    ShippingRule,
    SpecDefinition,
    Supplier,
    TaxClass,
    User,
    Warehouse,
    utcnow,
)
from ..security.core import PERMISSIONS, ROLES, hash_password, new_token
from ..services import inventory, search, store_settings
from ..services.clean import slugify
from .base import BANNERS, CATEGORIES, RESTRICTIONS, SHIPPING_RULES, SPECS, SYNONYMS, TAX
from .catalogue import KITS, LINKS, PRODUCTS, STARTER, STARTER_KIT
from .content import FAQS, KNOWLEDGE, PAGES, POSTS, PROJECTS


def base(db) -> None:
    have = {p.code: p for p in db.scalars(select(Permission))}
    for code, text in PERMISSIONS.items():
        if code not in have:
            have[code] = Permission(code=code, description=text)
            db.add(have[code])
    for name, codes in ROLES.items():
        role = db.scalar(select(Role).where(Role.name == name)) or Role(name=name, is_system=True)
        role.permissions = [have[c] for c in codes]  # built-in roles follow the code
        db.add(role)
    if not db.scalar(select(func.count()).select_from(Category)):
        for n, (name, art, blurb, subs) in enumerate(CATEGORIES):
            top = Category(name=name, slug=slugify(name), art=art, image_url=f"/studio/scenes/cat-{slugify(name)}.webp", description=blurb, position=n)
            db.add(top)
            db.flush()
            db.add_all([Category(name=s, slug=slugify(s), art=a, parent_id=top.id, position=i) for i, (s, a) in enumerate(subs)])
    for model, rows in ((TaxClass, [dict(name=a, rate=b, notes=c) for a, b, c in TAX]), (SearchSynonym, [dict(term=k, expansions=v) for k, v in SYNONYMS.items()]), (ShippingRule, SHIPPING_RULES), (ShippingRestriction, RESTRICTIONS), (ContentPage, [dict(slug=p["slug"], title=p["title"], body=p["body"], seo_description=p["seo"], needs_review=True) for p in PAGES]),
                        (Faq, [dict(question=q, answer=a, category=c, position=n) for n, (q, a, c) in enumerate(FAQS)]),
                        (SpecDefinition, [dict(key=k, label=lb, unit=u, data_type=t, group=g, category_slugs=c, is_filterable=f, position=n) for n, (k, lb, u, t, g, c, f) in enumerate(SPECS)])):
        if not db.scalar(select(func.count()).select_from(model)):
            db.add_all([model(**r) for r in rows])
    if not db.scalar(select(func.count()).select_from(Warehouse)):
        db.add(Warehouse(code="CBE", name="Coimbatore", address=store_settings.DEFAULTS["seller"]["address"], pincode="641038", state_code="33", priority=10))
    db.commit()
    print("Base data is ready.")


def demo(db, full: bool = True) -> None:
    products, kits = (PRODUCTS, KITS) if full else ([p for p in PRODUCTS if p["sku"] in STARTER], [STARTER_KIT])
    if db.scalar(select(Product.id).where(Product.is_demo).limit(1)):
        print("The demo catalogue is already there.")
        return
    cats = {c.slug: c for c in db.scalars(select(Category))}
    tax = {int(t.rate): t.id for t in db.scalars(select(TaxClass))}
    main = db.scalar(select(Warehouse).order_by(Warehouse.priority.desc()))
    second = db.scalar(select(Warehouse).where(Warehouse.code == "CHN")) or Warehouse(code="CHN", name="Chennai (demo)", pincode="600032", state_code="33", priority=5)
    db.add(second)
    db.add(Supplier(name="Demo supplier", contact_name="Demo", lead_time_days=10))
    brands: dict[str, Brand] = {}
    for name in dict.fromkeys(["Botnbot Kits", *[p["brand"] for p in products]]) if full else ():
        brands[name] = Brand(name=name, slug=slugify(name))
        db.add(brands[name])
    db.flush()
    made: dict[str, ProductVariant] = {}
    now = utcnow()
    for n, d in enumerate(products):
        m = d["more"]
        rows = [VariantIn(sku=f"{d['sku']}-{i + 1}", title=t, options=o, price=pr, sale_price=sp, cost_price=round(Decimal(str(sp or pr)) * Decimal("0.68")), low_stock_threshold=10) for i, (t, o, pr, sp, _s) in enumerate(d["variants"])] if d["variants"] else [
            VariantIn(sku=d["sku"], price=d["price"], sale_price=d["sale"], cost_price=round(Decimal(str(d["sale"] or d["price"])) * Decimal("0.68")), low_stock_threshold=10, tiers=[{"min_qty": q, "unit_price": u} for q, u in d["tiers"] or []])]
        uses = "".join(f"<li>{u}</li>" for u in d["uses"])
        body = ProductIn(name=d["name"], status="active", brand_id=brands[d["brand"]].id if full else None, category_id=cats[d["cat"]].id, tax_class_id=tax[d["gst"]], hsn_code=d["hsn"], model_number=m.get("model", ""), short_description=d["short"],
                         description=f"<p>{d['short']}</p>" + (f"<h3>Good for</h3><ul>{uses}</ul>" if uses else "") + d["body"], voltage=m.get("voltage", ""), current=m.get("current", ""), power_rating=m.get("power", ""), dimensions=m.get("dimensions", ""), weight="", material=m.get("material", ""),
                         compatibility=m.get("compatibility", ""), electrical=d["el"], package_contents=d["box"], pin_configuration=[{"pin": a, "use": b} for a, b in m.get("pins", [])], sample_code=m.get("sample_code", ""), art=d["art"], ship_weight_g=d["w"], ship_length_cm=d["dims"][0], ship_width_cm=d["dims"][1],
                         ship_height_cm=d["dims"][2], shipping_class=d["cls"], variants=rows, specs=d["specs"], tags=[t for t in d["tags"].split(",") if t])
        p = save_product(db, Product(is_demo=True), body, None)
        p.published_at = now - timedelta(days=(n * 7) % 60, minutes=n)
        for i, v in enumerate(p.variants):
            made[f"{d['sku']}#{v.title}" if v.title else d["sku"]] = v
            if i == 0:
                made.setdefault(d["sku"], v)
            qty = d["variants"][i][4] if d["variants"] else d["stock"]
            if qty:
                inventory.adjust(db, v.id, main.id, qty - qty // 4, kind="opening", note="Demo opening stock")
                if qty // 4:
                    inventory.adjust(db, v.id, second.id, qty // 4, kind="opening", note="Demo opening stock")
    db.flush()
    for n, (sku, name, cat, art, off, short, parts) in enumerate(kits):
        body = ProductIn(name=name, kind="kit", status="active", brand_id=brands["Botnbot Kits"].id if full else None, category_id=cats[cat].id, tax_class_id=tax[18], short_description=short, description=f"<p>{short}</p><p>{'Swap the parts marked as changeable, add the extras you want' if full else 'Change how many of each part you want'}, and the price updates as you go.</p>", art=art, kit_discount_pct=off, tags=["kit"],
                         package_contents=[f"{q} × {made[s].label}" for s, q, opt, _n, _a in parts if not opt], variants=[VariantIn(sku=sku, price=0)],
                         kit_items=[dict(variant_id=made[s].id, qty=q, is_optional=bool(opt), note=note, max_qty=max(q, 4), alternatives=[made[a].id for a in alts]) for s, q, opt, note, alts in parts])
        p = save_product(db, Product(is_demo=True), body, None)
        p.published_at = now - timedelta(days=n * 3)
    for a, b, kind in LINKS:
        if a not in made or b not in made:
            continue
        db.add(ProductLink(product_id=made[a].product_id, target_id=made[b].product_id, kind=kind))
    names = {p["sku"]: p["name"] for p in PRODUCTS}

    def part(sku: str) -> dict:
        """The product, or its name when the store does not sell it yet. Staff choose the product later, in the admin."""
        base_sku, _, option = sku.partition("#")
        return dict(variant_id=made[sku].id) if sku in made else dict(name=names[base_sku] + (f" ({option})" if option else ""))
    for t in PROJECTS:
        db.add(ProjectTemplate(**{k: t[k] for k in ("slug", "title", "summary", "overview", "skill_level", "controller", "build_hours", "art", "keywords")}, image_url=f"/studio/scenes/project-{t['slug']}.webp", is_featured=t["featured"], connections=[{"from": a, "to": b, "note": c} for a, b, c in t["connections"]],
                               items=[ProjectTemplateItem(**part(s), qty=q, reason=why, is_optional=bool(opt), position=i) for i, (s, q, why, opt) in enumerate(t["parts"])]))
    for i, post in enumerate(POSTS):
        db.add(BlogPost(**post, author="Botnbot team", is_published=True, published_at=now - timedelta(days=i * 6)))
    for k in KNOWLEDGE + [dict(title=p["title"], kind="tutorial", body=p["body"], source_url=f"/blog/{p['slug']}") for p in POSTS]:
        doc = KnowledgeDoc(**k, is_approved=True)
        db.add(doc)
        db.flush()
        knowledge.index(db, doc)
    db.add_all([Coupon(code="WELCOME10", description="10% off your first order", kind="percent", value=10, max_discount=150, min_order=499, first_order_only=True, per_customer_limit=1), Coupon(code="SHIPFREE", description="Free delivery", kind="free_shipping", value=0, min_order=299, per_customer_limit=3),
                Coupon(code="SENSOR50", description="₹50 off sensors", kind="fixed", value=50, min_order=399, category_id=cats["sensors"].id),
                Promotion(name="Demo sensor sale", label="Sensor sale", kind="percent", value=10, category_id=cats["sensors"].id, starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=60)),
                Banner(placement="announcement", title="Free delivery on orders above ₹999", link_url="/shipping-policy", position=0), Banner(placement="announcement", title="Schools and colleges: ask us for a bulk quotation", link_url="/bulk-orders", position=1),
                *[Banner(position=i, **b) for i, b in enumerate(BANNERS)]])
    store_settings.save(db, "demo", {"is_demo_catalogue": True})
    db.commit()
    print(f"Added {len(products)} demo products, {len(kits)} kits and {len(PROJECTS)} project templates.")


def remove_demo(db) -> None:
    n = db.execute(update(Product).where(Product.is_demo).values(status="archived")).rowcount
    db.execute(update(InventoryLevel).where(InventoryLevel.variant_id.in_(select(ProductVariant.id).join(Product).where(Product.is_demo)), InventoryLevel.reserved == 0).values(on_hand=0))
    db.execute(update(Coupon).where(Coupon.code.in_(["WELCOME10", "SHIPFREE", "SENSOR50"])).values(is_active=False))
    db.execute(update(Promotion).where(Promotion.name == "Demo sensor sale").values(is_active=False))
    db.execute(update(Warehouse).where(Warehouse.code == "CHN", Warehouse.name.like("%(demo)")).values(is_active=False))
    for i in db.scalars(select(ProjectTemplateItem).join(ProductVariant).join(Product).where(Product.is_demo)):
        i.name, i.variant_id = i.name or i.variant.label, None
    store_settings.save(db, "demo", {"is_demo_catalogue": False})
    db.commit()
    print(f"{n} demo products are archived. The projects stay, and list these parts by name until you choose your own products for them.")


def create_admin(db, email: str) -> None:
    from ..api.auth import issue_token, new_user
    email = email.strip().lower()
    u = db.scalar(select(User).where(func.lower(User.email) == email))
    if u and not u.is_staff:
        sys.exit("That email belongs to a customer account. Use a separate email for staff.")
    u = u or new_user(db, email=email, name="Store owner", is_staff=True, password_hash=hash_password(new_token()), roles=[db.scalar(select(Role).where(Role.name == "Owner"))])
    raw = issue_token(db, u, "reset", 24)
    db.commit()
    print(f"Open this link within 24 hours to choose the password:\n{config.site_url}/reset-password?token={raw}")


def reset_two_step(db, email: str) -> None:
    from ..models import UserSession
    from ..security.core import audit
    user = db.scalar(select(User).where(func.lower(User.email) == email.lower(), User.is_staff))
    if not user:
        sys.exit("No staff account has that email.")
    user.totp_enabled, user.totp_secret, user.recovery_codes = False, None, []
    db.query(UserSession).filter(UserSession.user_id == user.id).delete()
    audit(db, None, "2fa.reset", "user", user.id, {"how": "command line"})
    db.commit()
    print(f"{user.email} can sign in with the password and must set up two-step sign-in again.")


def change_login(db, old: str, new: str) -> None:
    """For a login whose address nobody can read, so the store must not write to it. The password and two-step sign-in stay as they are."""
    from ..models import AuthToken, Notification
    from ..security.core import audit
    new = new.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.email) == old.strip().lower(), User.is_staff))
    if not user:
        sys.exit("No staff account has that email.")
    if "@" not in new or db.scalar(select(User.id).where(func.lower(User.email) == new)):
        sys.exit("The new email is not valid, or an account already uses it.")
    db.query(AuthToken).filter(AuthToken.user_id == user.id).delete()
    db.query(Notification).filter(Notification.user_id == user.id, Notification.channel == "email", Notification.status != "sent").update({"recipient": new})
    user.email, user.email_verified_at = new, None
    audit(db, None, "staff.login_changed", "user", user.id, {"how": "command line"})
    db.commit()
    print("The login email is changed. Password and two-step sign-in are the same as before.")


def rename_store(db, name: str, old: str | None = None) -> None:
    from ..security.core import audit
    name, old = name.strip(), old or store_settings.get(db, "branding")["name"]
    if not 2 <= len(name) <= 40:
        sys.exit("Choose a name of 2 to 40 letters.")
    if name == old:
        return print(f"The store is already called {name}.")
    changed = {}
    for model in (ContentPage, BlogPost, Faq, Banner, Category, Brand, ProjectTemplate, Product, KnowledgeDoc):
        columns = [c.key for c in model.__table__.columns if isinstance(c.type, String) and not c.key.endswith(("slug", "url"))]
        for row in db.scalars(select(model).where(or_(*(getattr(model, c).contains(old, autoescape=True) for c in columns)))):
            for c in columns:
                if old in (getattr(row, c) or ""):
                    setattr(row, c, getattr(row, c).replace(old, name))
            changed[model.__tablename__] = changed.get(model.__tablename__, 0) + 1
            if model is KnowledgeDoc:
                knowledge.index(db, row)
    for row in db.scalars(select(Setting)):
        text = json.dumps(row.value, ensure_ascii=False)
        if old in text:
            row.value = json.loads(text.replace(old, name))
    store_settings.save(db, "branding", {"name": name})
    if changed.get("products") or changed.get("brands"):  # the search finds a product by its name and its brand
        for row in db.scalars(select(Product)):
            search.reindex(db, row)
    audit(db, None, "store.renamed", "setting", "branding", {"from": old, "to": name, **changed})
    db.commit()
    print(f"The store is now called {name}. Changed: {changed or 'only the settings'}.")


def main() -> None:
    args = sys.argv[1:]
    with SessionLocal() as db:
        if args[:1] == ["create-admin"] and len(args) == 2:
            base(db)
            return create_admin(db, args[1])
        if args[:1] == ["reset-two-step"] and len(args) == 2:
            return reset_two_step(db, args[1])
        if args[:1] == ["change-login"] and len(args) == 3:
            return change_login(db, *args[1:])
        if args[:1] == ["rename-store"] and len(args) in (2, 3):
            return rename_store(db, *args[1:])
        if "--remove-demo" in args:
            return remove_demo(db)
        base(db)
        if "--demo" in args or "--demo-full" in args:
            if config.is_prod and "--yes" not in args:
                sys.exit("This is a production store. Add --yes if you really want sample products in it.")
            demo(db, full="--demo-full" in args)
