from typing import Annotated, Any

from fastapi import Depends, Query
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security.core import optional_user, require_user

Db = Annotated[Session, Depends(get_db)]
MaybeUser = Annotated[User | None, Depends(optional_user)]
CurrentUser = Annotated[User, Depends(require_user)]
Page = Annotated[int, Query(ge=1, le=5000)]


def paginate(db: Session, stmt: Any, page: int, per_page: int, shape: Any) -> dict[str, Any]:
    from sqlalchemy import func, select
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = db.scalars(stmt.limit(per_page).offset((page - 1) * per_page)).unique().all()
    return {"items": [shape(r) for r in rows], "total": total, "page": page, "pages": -(-total // per_page)}
