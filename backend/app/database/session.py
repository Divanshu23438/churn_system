"""Database engine configuration, connection pooling, and session management."""

from __future__ import annotations

import logging
from typing import Generator, Optional

from fastapi import HTTPException, status
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings

logger = logging.getLogger("teleguard.database")

_engine: Optional[Engine] = None
_SessionFactory: Optional[sessionmaker[Session]] = None


def reset_engine() -> None:
    """Reset engine and session factory to None (used in test isolation)."""
    global _engine, _SessionFactory
    if _engine is not None:
        try:
            _engine.dispose()
        except Exception:
            pass
    _engine = None
    _SessionFactory = None


def get_engine() -> Optional[Engine]:
    """Retrieve or lazily create the synchronous SQLAlchemy engine."""
    global _engine, _SessionFactory
    if _engine is None:
        db_url = settings.sync_database_url
        if not db_url:
            return None

        try:
            if db_url.startswith("sqlite"):
                _engine = create_engine(
                    db_url,
                    connect_args={"check_same_thread": False},
                    echo=settings.DEBUG,
                )
            else:
                # Configure PostgreSQL engine with pooling and pre-ping validation
                _engine = create_engine(
                    db_url,
                    pool_pre_ping=True,
                    pool_size=10,
                    max_overflow=20,
                    pool_recycle=3600,
                    echo=settings.DEBUG,
                )

            _SessionFactory = sessionmaker(
                autocommit=False,
                autoflush=False,
                bind=_engine,
                expire_on_commit=False,
            )
            logger.info("Initialized SQLAlchemy synchronous engine.")
        except Exception as exc:
            logger.error("Failed to initialize database engine: %s", str(exc))
            _engine = None
            _SessionFactory = None

    return _engine


def get_session_factory() -> Optional[sessionmaker[Session]]:
    """Retrieve or lazily create the sessionmaker factory."""
    if _SessionFactory is None:
        get_engine()
    return _SessionFactory


def SessionLocal() -> Session:
    """Construct and return an independent database Session instance."""
    factory = get_session_factory()
    if factory is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is not configured or unavailable.",
        )
    return factory()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding an independent session per request with guaranteed closure."""
    session = SessionLocal()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

def get_optional_db() -> Generator[Optional[Session], None, None]:
    """FastAPI dependency yielding an independent session if database is available, otherwise None."""
    factory = get_session_factory()
    if factory is None:
        yield None
        return
    session = factory()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
