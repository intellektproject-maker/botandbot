"""Upload slots for the pictures the design uses. The file itself goes through /admin/uploads/image first, which checks and re-encodes it."""
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from ..errors import ApiError
from ..models import User
from ..security.core import audit, require, require_staff
from ..services import picture_slots, store_settings
from .deps import Db

router = APIRouter(prefix="/admin/pictures", tags=["admin"])
URL = r"^((https://|/media/|/studio/)[^\s\"'<>]*)?$"


class PictureIn(BaseModel):
    url: str = Field(max_length=500, pattern=URL)


class PhotoIn(PictureIn):
    name: str = Field(min_length=1, max_length=120)


@router.get("")
def slots(db: Db, user: User = Depends(require_staff)) -> dict[str, Any]:
    perms = user.permission_codes
    return {"look": picture_slots.LOOK, "clean_up": picture_slots.CLEAN_UP, "groups": [{"name": n, "note": note, "slots": [s.json(perms) for s in rows]} for n, note, rows in picture_slots.groups(db) if rows]}


@router.post("/products")
def product_photo(body: PhotoIn, db: Db, user: User = Depends(require("products.manage"))) -> dict[str, Any]:
    if not body.url:
        raise ApiError(422, "no_picture", "Upload the picture first.")
    out = picture_slots.attach_photo(db, body.name, body.url)
    audit(db, user, "picture.product", "product", out["product_id"], {"position": out["position"]})
    db.commit()
    return out


@router.put("/{key}")
def place(key: str, body: PictureIn, db: Db, user: User = Depends(require_staff)) -> dict[str, Any]:
    slot = picture_slots.find(db, key)
    if slot.perm not in user.permission_codes:
        raise ApiError(403, "forbidden", "Your role does not allow changing this picture.")
    if body.url and body.url.lower().endswith(".mp4") != key.endswith("-film"):
        raise ApiError(422, "wrong_kind", "This place takes a film." if key.endswith("-film") else "This place takes a picture.", {"field": "url"})
    url = body.url or picture_slots.studio(key)
    slot.put(url)
    audit(db, user, "picture.place", "picture", key, {"url": url})
    db.commit()
    store_settings.clear_cache()
    slot.url = url
    return slot.json(user.permission_codes)
