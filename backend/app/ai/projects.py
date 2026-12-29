"""Project Builder: a tested template, adapted to the customer's controller, budget and existing parts, then checked."""
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Product, ProductVariant, ProjectTemplate
from ..services import catalog, search
from . import assistant, compat, providers
from .providers import AIError


def template_json(db: Session, t: ProjectTemplate, full: bool = False) -> dict[str, Any]:
    must = [i for i in t.items if not i.is_optional]
    need = [(i.variant, i.qty, i.reason) for i in must if i.on_sale]
    bom = assistant.build_bom(db, need, t.title)
    out = {"slug": t.slug, "title": t.title, "summary": t.summary, "skill_level": t.skill_level, "controller": t.controller, "build_hours": t.build_hours, "art": t.art, "image": t.image_url,
           "is_featured": t.is_featured, "cost": bom["total"], "part_count": len(must), "complete": len(need) == len(must), "all_in_stock": bom["all_in_stock"] and len(need) == len(must)}
    if full:
        extra = [(i.variant, i.qty, i.reason) for i in t.items if i.is_optional and i.on_sale]
        out |= {"overview": t.overview, "connections": t.connections, "resources": t.resources, "required": bom["items"],
                "optional": assistant.build_bom(db, extra)["items"], "missing": missing(t), "checks": compat.check([v.product for v, _, _ in need])}
    return out


def missing(t: ProjectTemplate) -> list[dict[str, Any]]:
    """Parts the build needs that the store does not sell yet. They are named, never priced."""
    return [{"name": i.name or (i.variant.label if i.variant else "Part"), "qty": i.qty, "reason": i.reason, "is_optional": i.is_optional} for i in t.items if not i.on_sale]


def replacements(db: Session, variant_id: int, limit: int = 6) -> list[dict[str, Any]]:
    """Same category and same electrical role, in stock first."""
    v = db.get(ProductVariant, variant_id)
    if not v:
        return []
    from ..models import ProductLink
    linked = list(db.scalars(select(ProductLink.target_id).where(ProductLink.product_id == v.product_id, ProductLink.kind == "replacement")))
    role = (v.product.electrical or {}).get("role")
    same = db.scalars(select(Product).where(Product.category_id == v.product.category_id, Product.id != v.product_id, Product.status == "active", Product.kind == "simple")
                      .order_by(Product.sold_count.desc()).limit(20)).all()
    ids = linked + [p.id for p in same if not role or (p.electrical or {}).get("role") == role]
    found = catalog.cards(db, catalog.fetch_products(db, list(dict.fromkeys(ids))))
    return sorted(found, key=lambda c: not c["in_stock"])[:limit]


def _controller_swap(db: Session, wanted: str, current: ProductVariant) -> ProductVariant | None:
    if not wanted or wanted.lower() in current.label.lower():
        return None
    found = search.search(db, q=wanted, category="development-boards", in_stock=True, per_page=5, log_for=False, facets=False)["items"]
    return next((v for i in found if (v := db.get(ProductVariant, i["variant_id"])) and (v.product.electrical or {}).get("role") == "controller"), None)


def build(db: Session, *, name: str, requirements: str, budget: Decimal | None, skill: str, controller: str, owned: list[str], template_slug: str | None) -> dict[str, Any]:
    text = f"{name} {requirements}"
    t = (db.scalar(select(ProjectTemplate).where(ProjectTemplate.slug == template_slug, ProjectTemplate.is_published)) if template_slug
         else assistant.match_template(db, text))
    notes: list[str] = []
    rows: list[tuple[ProductVariant, int, str, bool]] = []
    overview, connections, resources, mode = "", [], [], "template"
    gone: list[dict[str, Any]] = []
    if t:
        overview, connections, resources = t.overview or t.summary, list(t.connections), list(t.resources)
        rows = [(i.variant, i.qty, i.reason, i.is_optional) for i in t.items if i.on_sale]
        gone = missing(t)
        if controller:
            for n, (v, q, _why, opt) in enumerate(rows):
                if (v.product.electrical or {}).get("role") == "controller":
                    if new := _controller_swap(db, controller, v):
                        rows[n] = (new, q, f"Your preferred controller, in place of {v.product.name}", opt)
                        notes.append(f"The tested build uses {v.product.name}. Pin numbers in the wiring guide will differ on {new.product.name}.")
                    elif controller.lower() not in v.label.lower():
                        notes.append(f"No {controller} board is in stock, so the tested controller is kept.")
                    break
    else:
        mode = "ai" if providers.provider_name() else "search"
        if mode == "ai":
            try:
                reply = assistant.chat(db, [], f"Design a {skill}-level project named “{name}”. Requirements: {requirements}. Preferred controller: {controller or 'any'}. "
                                       f"Budget in rupees: {budget or 'not given'}. Already owned: {', '.join(owned) or 'nothing'}. Give a short overview and basic wiring steps, then show the parts.")
                overview = reply["text"]
                mode = reply["mode"]
                ids = catalog.load_variants(db, [i["variant_id"] for i in (reply["bom"] or {}).get("items", [])])
                rows = [(ids[i["variant_id"]], i["qty"], i["reason"], False) for i in (reply["bom"] or {}).get("items", [])]
            except AIError:
                mode = "search"
        if not rows:
            mode = "search"
            found = search.search(db, q=text, in_stock=True, per_page=8, log_for=False, facets=False)["items"]
            ids = catalog.load_variants(db, [i["variant_id"] for i in found])
            rows = [(ids[i["variant_id"]], 1, i["short_description"], False) for i in found]
            overview = "No tested template matches this idea yet. These catalogue parts match your description, so treat them as a starting point, not a complete design."
    skipped = []
    for item in [o.strip().lower() for o in owned if o.strip()]:
        for r in list(rows):
            hay = f"{r[0].label} {r[0].product.category.name}".lower()
            if all(w.rstrip("s") in hay for w in item.split()):
                rows.remove(r)
                skipped.append(r[0].label)
        for g in list(gone):
            if all(w.rstrip("s") in g["name"].lower() for w in item.split()):
                gone.remove(g)
                skipped.append(g["name"])
    required = assistant.build_bom(db, [(v, q, w) for v, q, w, o in rows if not o], name)
    optional = assistant.build_bom(db, [(v, q, w) for v, q, w, o in rows if o])
    verdict = None
    if budget is not None:
        gap = required["total"] - budget
        verdict = {"budget": budget, "within": gap <= 0, "difference": abs(gap)}
    return {"mode": mode, "template": t.slug if t else None, "title": name or (t.title if t else "Your project"), "overview": overview, "required": required["items"],
            "optional": optional["items"], "total": required["total"], "budget": verdict, "owned_removed": skipped, "connections": connections, "resources": resources,
            "notes": notes, "missing": gone, "checks": compat.check([v.product for v, _, _, o in rows if not o])}


