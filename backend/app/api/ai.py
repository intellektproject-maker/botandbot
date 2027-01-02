from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import func, select

from ..ai import assistant, compat, projects
from ..errors import ApiError, not_found
from ..india import inr
from ..models import AIConversation, AIMessage, SavedProject, utcnow
from ..security.core import limiter, new_token, rate_limit, sha256, visitor_key
from ..services import carts, catalog, invoicing, store_settings
from .deps import CurrentUser, Db, MaybeUser
from .schemas import BomPdf, ChatIn, PartsIn, ProjectIn, SaveProject

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/chat", dependencies=[Depends(rate_limit("chat", 20, 300))])
def chat(body: ChatIn, request: Request, response: Response, user: MaybeUser, db: Db) -> dict[str, Any]:
    cfg = store_settings.get(db, "ai")
    if not cfg["assistant_enabled"]:
        raise ApiError(503, "assistant_off", "The assistant is switched off at the moment.")
    limiter.hit(f"chat-day:{f'u{user.id}' if user else visitor_key(request)}", int(cfg["daily_messages_user" if user else "daily_messages_guest"]), 86400)
    # A conversation opens only with its own secret, so nobody can read another shopper's chat by guessing an id.
    token = body.conversation or ""
    convo = db.scalar(select(AIConversation).where(AIConversation.token_hash == sha256(token))) if token else None
    if convo and convo.user_id and (not user or convo.user_id != user.id):
        convo = None
    if not convo:
        token = new_token()
        convo = AIConversation(token_hash=sha256(token), user_id=user.id if user else None, title=body.message[:150])
        db.add(convo)
        db.flush()
    history = [(m.role, m.content) for m in convo.messages]
    db.commit()  # do not hold a transaction open while the model thinks
    reply = assistant.chat(db, history, body.message)
    db.add_all([AIMessage(conversation_id=convo.id, role="user", content=body.message),
                AIMessage(conversation_id=convo.id, role="assistant", content=reply["text"], data={"mode": reply["mode"], "sources": reply["sources"]})])
    convo.updated_at = utcnow()
    db.commit()
    return {**reply, "conversation": token}


@router.post("/project", dependencies=[Depends(rate_limit("project", 15, 600))])
def build_project(body: ProjectIn, db: Db) -> dict[str, Any]:
    if not body.template and len(f"{body.name}{body.requirements}".strip()) < 4:
        raise ApiError(422, "empty_project", "Tell us what you want to build.", {"field": "name"})
    return projects.build(db, name=body.name, requirements=body.requirements, budget=body.budget, skill=body.skill, controller=body.controller, owned=body.owned, template_slug=body.template)


@router.get("/replacements/{variant_id}")
def replacements(variant_id: int, db: Db) -> list[dict[str, Any]]:
    return projects.replacements(db, variant_id)


@router.post("/compatibility", dependencies=[Depends(rate_limit("compatibility", 90, 300))])
def compatibility(body: PartsIn, db: Db) -> list[dict[str, Any]]:
    """The same rule-based checks as the Project Builder, for a kit that the shopper is changing."""
    return compat.check([carts.sellable(db, i.variant_id).product for i in body.items])


def _bom(db: Any, items: list[Any], title: str = "") -> dict[str, Any]:
    rows = []
    for i in items:
        rows.append((carts.sellable(db, i["variant_id"] if isinstance(i, dict) else i.variant_id), i["qty"] if isinstance(i, dict) else i.qty, ""))
    return assistant.build_bom(db, rows, title)


@router.post("/bom.pdf", dependencies=[Depends(rate_limit("bom-pdf", 20, 600))])
def bom_pdf(body: BomPdf, db: Db) -> Response:
    b = _bom(db, body.items, body.title)
    rows = [[f"{i['name']}\n{i['sku']}", str(i["qty"]), inr(i["unit_price"], ""), inr(i["line_total"], ""), "In stock" if i["in_stock"] else "Short"] for i in b["items"]]
    rows += [[a.name, str(a.qty), "", "", "Not sold here"] for a in body.also]
    data = invoicing.simple_pdf(db, "Bill of materials", [("Project", body.title), ("Prices as of", f"{utcnow().astimezone(invoicing.IST):%d %b %Y, %I:%M %p}")], ["Item", "Qty", "Unit price", "Amount", "Stock"], [88, 16, 27, 29, 20], rows, 1,
                                ["Prices are in rupees, include GST, and can change until you order."], ("Total", inr(b["total"])))
    return Response(data, media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="bill-of-materials.pdf"'})


@router.get("/saved-projects")
def saved(user: CurrentUser, db: Db) -> list[dict[str, Any]]:
    out = []
    for p in db.scalars(select(SavedProject).where(SavedProject.user_id == user.id).order_by(SavedProject.id.desc())):
        known = catalog.load_variants(db, [i["variant_id"] for i in p.items])
        live = [(known[i["variant_id"]], i["qty"], "") for i in p.items if i["variant_id"] in known and known[i["variant_id"]].is_active and known[i["variant_id"]].product.status == "active"]
        out.append({"id": p.id, "name": p.name, "inputs": p.inputs, "created_at": p.created_at, "missing": len(p.items) - len(live), **assistant.build_bom(db, live)})
    return out


@router.post("/saved-projects", status_code=201, dependencies=[Depends(rate_limit("save-project", 30, 600))])
def save_project(body: SaveProject, user: CurrentUser, db: Db) -> dict[str, Any]:
    if (db.scalar(select(func.count()).select_from(SavedProject).where(SavedProject.user_id == user.id)) or 0) >= 100:
        raise ApiError(422, "too_many", "You can keep up to 100 saved projects. Delete one first.")
    if len(str(body.inputs)) > 5000:
        raise ApiError(422, "too_large", "Those project details are too long to save.")
    for i in body.items:
        carts.sellable(db, i.variant_id)
    p = SavedProject(user_id=user.id, name=body.name, inputs=body.inputs, items=[i.model_dump() for i in body.items])
    db.add(p)
    db.commit()
    return {"id": p.id}


@router.delete("/saved-projects/{project_id}")
def delete_project(project_id: int, user: CurrentUser, db: Db) -> dict[str, bool]:
    p = db.scalar(select(SavedProject).where(SavedProject.id == project_id, SavedProject.user_id == user.id))
    if not p:
        raise not_found("That project")
    db.delete(p)
    db.commit()
    return {"ok": True}
