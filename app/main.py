"""FastAPI entry point for Acme Support Copilot."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import customers, orders, tickets
from app.db import SessionLocal
from app.seed import load_seed


@asynccontextmanager
async def lifespan(app: FastAPI):
    del app
    with SessionLocal() as db:
        load_seed(db)
    yield


app = FastAPI(
    title="Acme Support Copilot",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(customers.router)
app.include_router(orders.router)
app.include_router(tickets.router)


@app.get("/health", tags=["health"])
def health() -> dict:
    return {"status": "ok"}
