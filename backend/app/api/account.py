from typing import Any

from fastapi import APIRouter
from sqlalchemy import func, select, update

from ..errors import ApiError, not_found
from ..models import Address, Notification, utcnow
from .auth import address_json
from .deps import CurrentUser, Db
from .schemas import SavedAddress

router = APIRouter(tags=["account"])


@router.get("/addresses")
def addresses(user: CurrentUser, db: Db) -> list[dict[str, Any]]:
    return [address_json(a) for a in db.scalars(select(Address).where(Address.user_id == user.id).order_by(Address.is_default.desc(), Address.id.desc()))]


def _save(db: Any, user: Any, row: Address, body: SavedAddress) -> dict[str, Any]:
    from ..services.shipping import check_pin_state
    check_pin_state(body.pincode, body.state_code)
    if body.is_default:
        db.execute(update(Address).where(Address.user_id == user.id).values(is_default=False))
    for k, v in body.model_dump().items():
        setattr(row, k, v)
    db.add(row)
    db.commit()
    return address_json(row)


@router.post("/addresses", status_code=201)
def add_address(body: SavedAddress, user: CurrentUser, db: Db) -> dict[str, Any]:
    if (db.scalar(select(func.count()).select_from(Address).where(Address.user_id == user.id)) or 0) >= 20:
        raise ApiError(422, "too_many", "You can keep up to 20 addresses.")
    return _save(db, user, Address(user_id=user.id), body)


def _mine(db: Any, user: Any, address_id: int) -> Address:
    row = db.scalar(select(Address).where(Address.id == address_id, Address.user_id == user.id))
    if not row:
        raise not_found("That address")
    return row


@router.put("/addresses/{address_id}")
def edit_address(address_id: int, body: SavedAddress, user: CurrentUser, db: Db) -> dict[str, Any]:
    return _save(db, user, _mine(db, user, address_id), body)


@router.delete("/addresses/{address_id}")
def delete_address(address_id: int, user: CurrentUser, db: Db) -> dict[str, bool]:
    db.delete(_mine(db, user, address_id))
    db.commit()
    return {"ok": True}


@router.get("/notifications")
def notifications(user: CurrentUser, db: Db) -> dict[str, Any]:
    rows = db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.channel == "web").order_by(Notification.id.desc()).limit(40)).all()
    return {"unread": sum(1 for r in rows if not r.read_at), "items": [{"id": r.id, "title": r.subject, "body": r.body, "link": r.link, "read": bool(r.read_at), "at": r.created_at} for r in rows]}


@router.post("/notifications/read")
def mark_read(user: CurrentUser, db: Db) -> dict[str, bool]:
    db.execute(update(Notification).where(Notification.user_id == user.id, Notification.channel == "web", Notification.read_at.is_(None)).values(read_at=utcnow()))
    db.commit()
    return {"ok": True}
