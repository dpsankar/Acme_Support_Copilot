"""Order lookup and lifecycle endpoints."""

from datetime import date, datetime, time
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from app.api.pagination import PageParam, PageSizeParam, paginate
from app.db import DbSession
from app.models import Order
from app.schemas import OrderOut, OrderStatus, OrderStatusUpdate, Page

router = APIRouter(prefix="/orders", tags=["orders"])

ALLOWED_TRANSITIONS = {
    "placed": {"shipped"},
    "shipped": {"delivered"},
    "delivered": {"returned"},
    "returned": {"refunded"},
    "refunded": set(),
}


@router.get("", response_model=Page[OrderOut])
def list_orders(
    db: DbSession,
    page: PageParam = 1,
    page_size: PageSizeParam = 20,
) -> dict:
    stmt = select(Order).order_by(Order.created_at.desc(), Order.id)
    return paginate(db, stmt, page, page_size)


@router.get("/search", response_model=Page[OrderOut])
def search_orders(
    db: DbSession,
    status: Annotated[OrderStatus | None, Query()] = None,
    customer_id: Annotated[int | None, Query()] = None,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
    page: PageParam = 1,
    page_size: PageSizeParam = 20,
) -> dict:
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(
            status_code=422,
            detail="date_from must be on or before date_to",
        )

    stmt = select(Order)
    if status is not None:
        stmt = stmt.where(Order.status == status)
    if customer_id is not None:
        stmt = stmt.where(Order.customer_id == customer_id)
    if date_from is not None:
        start = datetime.combine(date_from, time.min)
        stmt = stmt.where(Order.created_at >= start)
    if date_to is not None:
        end = datetime.combine(date_to, time.max)
        stmt = stmt.where(Order.created_at <= end)

    stmt = stmt.order_by(Order.created_at.desc(), Order.id.desc())
    return paginate(db, stmt, page, page_size)


@router.get("/{order_id}", response_model=OrderOut)
def get_order(order_id: str, db: DbSession) -> Order:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.patch("/{order_id}/status", response_model=OrderOut)
def update_order_status(
    order_id: str,
    update: OrderStatusUpdate,
    db: DbSession,
) -> Order:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")

    if update.status not in ALLOWED_TRANSITIONS[order.status]:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot change status from '{order.status}' to '{update.status}'",
        )

    order.status = update.status
    db.commit()
    db.refresh(order)
    return order
