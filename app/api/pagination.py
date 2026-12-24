"""Shared pagination query parameters and helper."""

from typing import Annotated, Any

from fastapi import Query
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

PageParam = Annotated[int, Query(ge=1)]
PageSizeParam = Annotated[int, Query(ge=1, le=100)]


def paginate(db: Session, stmt: Select[Any], page: int, page_size: int) -> dict:
    """Return a paginated response for a filtered SQLAlchemy statement."""
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = db.scalar(count_stmt) or 0
    items = db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)).all()
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }
