"""Pytest test session configuration and database fixtures for TeleGuard Enterprise."""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
import app.models  # Register all ORM models
import app.database.session as session_mod
from app.repositories.user_repository import UserRepository


@pytest.fixture(autouse=True, scope="session")
def setup_test_database():
    """Session-scoped fixture providing an isolated in-memory SQLite database for test execution."""
    orig_engine = session_mod._engine
    orig_factory = session_mod._SessionFactory
    orig_db_url = session_mod.settings.DATABASE_URL
    orig_admin_pwd = session_mod.settings.ADMIN_PASSWORD
    session_mod.settings.ADMIN_PASSWORD = "admin123"

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
        expire_on_commit=False,
    )
    session_mod._engine = engine
    session_mod._SessionFactory = TestSession

    # Bootstrap initial users in test database
    with TestSession() as session:
        repo = UserRepository(session)
        repo.bootstrap_initial_users(admin_password="admin123")

    yield

    session_mod._engine = orig_engine
    session_mod._SessionFactory = orig_factory
    session_mod.settings.DATABASE_URL = orig_db_url
    session_mod.settings.ADMIN_PASSWORD = orig_admin_pwd


@pytest.fixture
def db_session() -> Session:
    """Yield a standalone database session for tests, closing it upon completion."""
    factory = session_mod.get_session_factory()
    if factory is None:
        pytest.skip("Database session factory unavailable.")
    session = factory()
    try:
        yield session
    finally:
        session.close()
