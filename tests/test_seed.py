"""Tests for seed loading."""

from sqlalchemy import func, select

from app.models import Customer, Order, Ticket
from app.seed import load_seed


def test_load_seed_empty_database():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.db import Base

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )
    Base.metadata.create_all(engine)

    with TestingSession() as db:
        assert load_seed(db) is True
        assert db.scalar(select(func.count()).select_from(Customer)) == 200
        assert db.scalar(select(func.count()).select_from(Order)) == 1_000
        assert db.scalar(select(func.count()).select_from(Ticket)) == 300
        assert load_seed(db) is False
