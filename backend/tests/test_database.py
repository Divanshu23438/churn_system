"""Tests for PostgreSQL database infrastructure, ORM models, session management, and Alembic configuration."""

from __future__ import annotations

from datetime import datetime, timezone
import uuid

import pytest
from sqlalchemy import (
    CheckConstraint,
    Column,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    inspect,
)
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.database.base import Base
from app.database.session import SessionLocal, get_db, get_engine, get_session_factory
from app.models import AuditLog, Customer, CustomerPrediction, Role, User, UserRole


# ==============================================================================
# 1. MODEL & METADATA DISCOVERY TESTS
# ==============================================================================


def test_base_and_models_imported() -> None:
    """Validate that DeclarativeBase exists and registers all expected database tables."""
    assert Base is not None
    table_names = set(Base.metadata.tables.keys())
    expected_tables = {
        "roles",
        "users",
        "user_roles",
        "customers",
        "customer_predictions",
        "audit_logs",
    }
    assert expected_tables.issubset(table_names), f"Missing tables: {expected_tables - table_names}"


def test_user_and_role_model_definitions() -> None:
    """Validate column definitions, primary keys, and relationships for Role, User, and UserRole."""
    # 1. Role table inspect
    role_mapper = inspect(Role)
    assert role_mapper.columns["id"].primary_key is True
    assert role_mapper.columns["name"].unique is True
    assert "user_associations" in role_mapper.relationships

    # 2. User table inspect
    user_mapper = inspect(User)
    assert user_mapper.columns["id"].primary_key is True
    assert user_mapper.columns["username"].unique is True
    assert user_mapper.columns["email"].unique is True
    assert user_mapper.columns["email"].nullable is True
    assert "role_associations" in user_mapper.relationships
    assert "audit_logs" in user_mapper.relationships

    # 3. UserRole composite primary key
    user_role_table = Base.metadata.tables["user_roles"]
    pk_cols = [c.name for c in user_role_table.primary_key.columns]
    assert set(pk_cols) == {"user_id", "role_id"}, f"Unexpected composite PK: {pk_cols}"

    # Verify foreign keys on UserRole
    fk_targets = {fk.target_fullname for fk in user_role_table.foreign_keys}
    assert "users.id" in fk_targets
    assert "roles.id" in fk_targets


def test_customer_model_features_and_attributes() -> None:
    """Validate that the Customer ORM model maps all 29 features and primary key."""
    customer_table = Base.metadata.tables["customers"]
    assert customer_table.primary_key.columns.keys() == ["customer_id"]

    # 29 Model Features
    features_29 = [
        "gender", "age", "under_30", "senior_citizen", "married", "dependents",
        "number_of_dependents", "referred_a_friend", "number_of_referrals",
        "tenure_months", "offer", "phone_service", "avg_monthly_long_distance_charges",
        "multiple_lines", "internet_service", "internet_type", "avg_monthly_gb_download",
        "online_security", "online_backup", "device_protection_plan", "premium_tech_support",
        "streaming_tv", "streaming_movies", "streaming_music", "unlimited_data",
        "contract", "paperless_billing", "payment_method", "monthly_charge",
    ]
    for feat in features_29:
        assert feat in customer_table.columns, f"Feature {feat} missing from Customer model"

    # Additional Raw CSV attributes
    extra_cols = [
        "country", "state", "city", "zip_code", "latitude", "longitude",
        "population", "quarter", "total_charges", "total_refunds",
        "total_revenue", "customer_status", "churn_label", "cltv",
    ]
    for col in extra_cols:
        assert col in customer_table.columns, f"Raw column {col} missing from Customer model"


def test_customer_prediction_constraints_and_foreign_key() -> None:
    """Validate CustomerPrediction constraints, probability bounds, and cascade foreign key."""
    pred_table = Base.metadata.tables["customer_predictions"]

    # Foreign key
    fks = list(pred_table.foreign_keys)
    assert any(fk.target_fullname == "customers.customer_id" for fk in fks)
    pred_fk = next(fk for fk in fks if fk.target_fullname == "customers.customer_id")
    assert pred_fk.ondelete == "CASCADE"

    # Check constraints
    check_names = {c.name for c in pred_table.constraints if isinstance(c, CheckConstraint)}
    assert "chk_pred_churn_probability" in check_names
    assert "chk_pred_predicted_churn" in check_names


def test_audit_log_fields_and_indexes() -> None:
    """Validate AuditLog schema, user foreign key with SET NULL, and index definitions."""
    audit_table = Base.metadata.tables["audit_logs"]

    expected_cols = [
        "id", "user_id", "username", "action", "resource_type",
        "resource_id", "ip_address", "user_agent", "details", "created_at",
    ]
    for col in expected_cols:
        assert col in audit_table.columns, f"AuditLog missing column: {col}"

    # Foreign key ON DELETE SET NULL
    fks = list(audit_table.foreign_keys)
    assert any(fk.target_fullname == "users.id" for fk in fks)
    user_fk = next(fk for fk in fks if fk.target_fullname == "users.id")
    assert user_fk.ondelete == "SET NULL"

    # Verify JSONB dialect compilation for PostgreSQL
    from sqlalchemy.dialects.postgresql import dialect as pg_dialect
    col_type = audit_table.columns["details"].type
    assert "JSONB" in str(col_type.compile(dialect=pg_dialect()))


# ==============================================================================
# 2. CONFIGURATION & URL RESOLUTION TESTS
# ==============================================================================


def test_sync_database_url_driver_normalization() -> None:
    """Ensure database URLs are appropriately normalized to use the psycopg driver dialect."""
    # 1. postgresql:// normalizes to postgresql+psycopg://
    s1 = Settings(DATABASE_URL="postgresql://user:pass@localhost:5432/mydb")
    assert s1.sync_database_url == "postgresql+psycopg://user:pass@localhost:5432/mydb"

    # 2. postgresql+psycopg:// is preserved
    s2 = Settings(DATABASE_URL="postgresql+psycopg://user:pass@localhost:5432/mydb")
    assert s2.sync_database_url == "postgresql+psycopg://user:pass@localhost:5432/mydb"

    # 3. sqlite:// is preserved (for local tests)
    s3 = Settings(DATABASE_URL="sqlite:///:memory:")
    assert s3.sync_database_url == "sqlite:///:memory:"

    # 4. None remains None
    s4 = Settings(DATABASE_URL=None)
    assert s4.sync_database_url is None


# ==============================================================================
# 3. SESSION LIFECYCLE & DEPENDENCY TESTS
# ==============================================================================


def test_get_db_session_lifecycle_with_engine() -> None:
    """Validate that get_db dependency yields a valid session and closes it cleanly."""
    # Create an in-memory SQLite engine for dependency lifecycle testing
    test_engine = create_engine("sqlite:///:memory:")
    TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    import app.database.session as session_mod

    # Patch session factory
    orig_factory = session_mod._SessionFactory
    orig_engine = session_mod._engine
    try:
        session_mod._engine = test_engine
        session_mod._SessionFactory = TestSessionLocal

        # Test independent sessions from SessionLocal
        s1 = SessionLocal()
        s2 = SessionLocal()
        assert isinstance(s1, Session)
        assert isinstance(s2, Session)
        assert s1 is not s2
        s1.close()
        s2.close()

        gen = get_db()
        db = next(gen)
        assert isinstance(db, Session)
        assert db.is_active is True

        # Complete generator
        with pytest.raises(StopIteration):
            next(gen)

    finally:
        session_mod._engine = orig_engine
        session_mod._SessionFactory = orig_factory


def test_get_db_raises_503_when_no_factory() -> None:
    """Ensure get_db raises HTTP 503 when the database is not configured."""
    from fastapi import HTTPException
    import app.database.session as session_mod

    orig_factory = session_mod._SessionFactory
    orig_engine = session_mod._engine
    orig_url = session_mod.settings.DATABASE_URL
    try:
        session_mod.settings.DATABASE_URL = None
        session_mod._SessionFactory = None
        session_mod._engine = None

        with pytest.raises(HTTPException) as exc_info:
            gen = get_db()
            next(gen)
        assert exc_info.value.status_code == 503
        assert "not configured or unavailable" in exc_info.value.detail
    finally:
        session_mod.settings.DATABASE_URL = orig_url
        session_mod._SessionFactory = orig_factory
        session_mod._engine = orig_engine


# ==============================================================================
# 4. ALEMBIC METADATA DISCOVERY TEST
# ==============================================================================


def test_alembic_metadata_discovery() -> None:
    """Validate that Alembic script directory and metadata discovery read all 6 tables."""
    from pathlib import Path
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    alembic_ini = Path(__file__).resolve().parent.parent / "alembic.ini"
    if not alembic_ini.exists():
        alembic_ini = Path("alembic.ini")
    config = Config(str(alembic_ini))
    script = ScriptDirectory.from_config(config)
    assert script is not None

    from app.database.base import Base
    import app.models  # noqa: F401

    discovered_tables = set(Base.metadata.tables.keys())
    assert "users" in discovered_tables
    assert "roles" in discovered_tables
    assert "user_roles" in discovered_tables
    assert "customers" in discovered_tables
    assert "customer_predictions" in discovered_tables
    assert "audit_logs" in discovered_tables
