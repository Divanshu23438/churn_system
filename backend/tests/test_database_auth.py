"""Unit and integration tests for database authentication, UserRepository, RBAC, and revocation."""

from __future__ import annotations

from datetime import timedelta
import time
import uuid

from fastapi import HTTPException
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import (
    CurrentUser,
    LoginRateLimiter,
    TokenRevocationStore,
    UserRole,
    authenticate_user,
    create_access_token,
    decode_access_token,
    hash_password,
    is_token_revoked,
    login_rate_limiter,
    revoke_token,
    token_revocation_store,
    verify_password,
)
from app.config import settings
from app.database.base import Base
from app.main import app
from app.models.user import Role, User, UserRole as UserRoleModel
from app.repositories.user_repository import DuplicateUserError, UserRepository


@pytest.fixture
def isolated_db():
    """Create an isolated in-memory SQLite database session for unit testing UserRepository."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    SessionMaker = sessionmaker(bind=engine, expire_on_commit=False)
    with SessionMaker() as session:
        yield session
    engine.dispose()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


# ==============================================================================
# 1. USER REPOSITORY CRUD & ROLE TESTS
# ==============================================================================

def test_user_repository_crud_operations(isolated_db) -> None:
    """Test full CRUD lifecycle on UserRepository."""
    repo = UserRepository(isolated_db)

    # 1. Create user
    pwd_hash = hash_password("test_pass_123")
    user = repo.create_user(
        username="john_doe",
        password_hash=pwd_hash,
        email="john@example.com",
        is_active=True,
        role_names=["analyst"],
    )
    assert user.id is not None
    assert user.username == "john_doe"
    assert user.email == "john@example.com"
    assert user.is_active is True

    # 2. Lookups
    by_id = repo.get_by_id(user.id)
    assert by_id is not None
    assert by_id.username == "john_doe"

    by_username = repo.get_by_username("john_doe")
    assert by_username is not None
    assert by_username.id == user.id

    by_email = repo.get_by_email("john@example.com")
    assert by_email is not None
    assert by_email.id == user.id

    # 3. Roles
    roles = repo.get_user_roles(user)
    assert roles == ["analyst"]

    # 4. Updates
    new_pwd_hash = hash_password("new_secret_456")
    updated = repo.update_user(user.id, email="john_updated@example.com", password_hash=new_pwd_hash)
    assert updated.email == "john_updated@example.com"
    assert updated.password_hash == new_pwd_hash

    # 5. Deactivation & Activation
    deactivated = repo.deactivate_user(user.id)
    assert deactivated.is_active is False

    activated = repo.activate_user(user.id)
    assert activated.is_active is True

    # 6. Update last login
    with_login = repo.update_last_login(user.id)
    assert with_login.last_login_at is not None


def test_user_repository_duplicate_rejection(isolated_db) -> None:
    """Ensure UserRepository rejects duplicate usernames and emails."""
    repo = UserRepository(isolated_db)
    pwd = hash_password("password123")

    repo.create_user(username="alice", password_hash=pwd, email="alice@example.com")

    # Duplicate username
    with pytest.raises(DuplicateUserError) as exc_user:
        repo.create_user(username="alice", password_hash=pwd, email="alice2@example.com")
    assert "already exists" in str(exc_user.value)

    # Duplicate email
    with pytest.raises(DuplicateUserError) as exc_email:
        repo.create_user(username="alice_new", password_hash=pwd, email="alice@example.com")
    assert "already exists" in str(exc_email.value)


def test_user_repository_role_assignment(isolated_db) -> None:
    """Ensure roles can be reassigned dynamically."""
    repo = UserRepository(isolated_db)
    user = repo.create_user(username="bob", password_hash=hash_password("pw"), role_names=["viewer"])
    assert repo.get_user_roles(user) == ["viewer"]

    reassigned = repo.assign_roles(user.id, ["admin", "analyst"])
    roles = repo.get_user_roles(reassigned)
    assert "admin" in roles
    assert "analyst" in roles
    assert "viewer" not in roles


# ==============================================================================
# 2. ADMIN BOOTSTRAP IDEMPOTENCY & PRODUCTION DEMO GUARDS
# ==============================================================================

def test_bootstrap_initial_users_idempotency_and_no_admin_overwrite(isolated_db) -> None:
    """Initial admin bootstrap must be idempotent and must NEVER overwrite existing passwords."""
    repo = UserRepository(isolated_db)

    # Step 1: Initial bootstrap with admin credentials
    res1 = repo.bootstrap_initial_users(
        admin_username="enterprise_admin",
        admin_password="original_admin_password_123",
        environment="development",
    )
    assert res1["admin_created"] is True
    assert res1["admin_username"] == "enterprise_admin"
    assert "analyst" in res1["demo_created"]
    assert "viewer" in res1["demo_created"]

    admin_user = repo.get_by_username("enterprise_admin")
    orig_hash = admin_user.password_hash
    assert verify_password("original_admin_password_123", orig_hash) is True

    # Step 2: Second bootstrap attempt with different password must NOT overwrite
    res2 = repo.bootstrap_initial_users(
        admin_username="enterprise_admin",
        admin_password="ATTEMPTED_OVERWRITE_PASSWORD",
        environment="development",
    )
    assert res2["admin_created"] is False
    admin_user_after = repo.get_by_username("enterprise_admin")
    assert admin_user_after.password_hash == orig_hash
    assert verify_password("original_admin_password_123", admin_user_after.password_hash) is True
    assert verify_password("ATTEMPTED_OVERWRITE_PASSWORD", admin_user_after.password_hash) is False


def test_bootstrap_production_environment_skips_demo_accounts(isolated_db) -> None:
    """Production bootstrap must never seed demo analyst or viewer accounts."""
    repo = UserRepository(isolated_db)

    res = repo.bootstrap_initial_users(
        admin_username="prod_root",
        admin_password="secure_prod_password_999",
        environment="production",
    )
    assert res["admin_created"] is True
    assert res["demo_created"] == []
    assert repo.get_by_username("analyst") is None
    assert repo.get_by_username("viewer") is None


# ==============================================================================
# 3. DATABASE AUTHENTICATE USER & TIMING MITIGATION TESTS
# ==============================================================================

def test_database_authenticate_user_success_and_failures(isolated_db) -> None:
    """Verify authenticate_user handles valid, invalid, unknown, and inactive accounts."""
    repo = UserRepository(isolated_db)
    pwd = hash_password("secret_pass")
    active_user = repo.create_user("charlie", pwd, role_names=["analyst"])
    inactive_user = repo.create_user("dave", pwd, is_active=False, role_names=["viewer"])

    # 1. Valid authentication
    auth_active = authenticate_user("charlie", "secret_pass", db=isolated_db)
    assert auth_active is not None
    assert auth_active["username"] == "charlie"
    assert auth_active["role"] == "analyst"

    # 2. Incorrect password
    assert authenticate_user("charlie", "wrong_password", db=isolated_db) is None

    # 3. Unknown username (timing mitigation dummy hash verified)
    assert authenticate_user("nonexistent_user_xyz", "any_password", db=isolated_db) is None

    # 4. Inactive account rejected
    assert authenticate_user("dave", "secret_pass", db=isolated_db) is None


def test_login_endpoint_inactive_account_rejected(client: TestClient) -> None:
    """Login endpoint must reject inactive accounts with standard 401."""
    from app.database.session import SessionLocal
    session = SessionLocal()
    try:
        repo = UserRepository(session)
        user = repo.get_by_username("analyst")
        if user:
            repo.deactivate_user(user.id)

        login_rate_limiter.reset()
        res = client.post("/api/v1/auth/login", json={"username": "analyst", "password": "analyst123"})
        assert res.status_code == 401
        assert res.json()["detail"] == "Incorrect username or password."
    finally:
        if user:
            repo.activate_user(user.id)
        session.close()


# ==============================================================================
# 4. TOKEN REVOCATION STORE & REDIS FALLBACK TESTS
# ==============================================================================

def test_token_revocation_store_memory_fallback() -> None:
    """Test TokenRevocationStore in-memory TTL mechanics."""
    store = TokenRevocationStore(redis_url=None)
    store.reset()

    jti = "test_jti_12345"
    exp = time.time() + 60
    assert store.is_revoked(jti) is False

    assert store.revoke(jti, exp) is True
    assert store.is_revoked(jti) is True

    # Expired token cleanup test
    expired_jti = "expired_jti_67890"
    past_exp = time.time() - 5
    store.revoke(expired_jti, past_exp)
    # Checking revoked should trigger cleanup and report False
    assert store.is_revoked(expired_jti) is False


def test_token_revocation_store_simulated_redis_failure() -> None:
    """Test TokenRevocationStore fallback when Redis fails gracefully."""
    store = TokenRevocationStore(redis_url="redis://localhost:59999/0")  # unreachable port
    # Should fall back to in-memory store without raising exceptions
    jti = "fallback_jti_abc"
    exp = time.time() + 30
    assert store.revoke(jti, exp) is True
    assert store.is_revoked(jti) is True


# ==============================================================================
# 5. RATE LIMITER REDIS FALLBACK & LOCKOUT TESTS
# ==============================================================================

def test_rate_limiter_redis_fallback_behavior() -> None:
    """Rate limiter falls back to memory and safely locks out upon reaching max attempts."""
    limiter = LoginRateLimiter(redis_url="redis://localhost:59999/0")  # unreachable port
    limiter.reset()

    ip = "192.0.2.100"
    user = "rate_test_user"

    for _ in range(settings.RATE_LIMIT_LOGIN_ATTEMPTS - 1):
        is_locked, _ = limiter.record_failure(ip, user)
        assert is_locked is False

    # Next attempt triggers lockout
    is_locked, lock_dur = limiter.record_failure(ip, user)
    assert is_locked is True
    assert lock_dur == settings.RATE_LIMIT_LOCKOUT_SECONDS

    # Subsequent check shows locked out
    locked, retry_after = limiter.is_locked_out(ip, user)
    assert locked is True
    assert retry_after > 0


# ==============================================================================
# 6. DATABASE UNAVAILABLE BEHAVIOR
# ==============================================================================

def test_database_unavailable_behavior_in_authenticate_user() -> None:
    """authenticate_user raises HTTP 503 when the database session cannot be established."""
    from app.database import session as session_mod

    orig_factory = session_mod._SessionFactory
    orig_engine = session_mod._engine
    orig_url = session_mod.settings.DATABASE_URL
    try:
        session_mod.settings.DATABASE_URL = None
        session_mod._SessionFactory = None
        session_mod._engine = None

        with pytest.raises(HTTPException) as exc_info:
            authenticate_user("admin", "password123", db=None)
        assert exc_info.value.status_code == 503
        assert "database error" in exc_info.value.detail
    finally:
        session_mod.settings.DATABASE_URL = orig_url
        session_mod._SessionFactory = orig_factory
        session_mod._engine = orig_engine


# ==============================================================================
# 7. JWT EXPIRATION & LOGOUT REVOCATION LIFECYCLE
# ==============================================================================

def test_jwt_token_expired_rejection() -> None:
    """Expired JWT access token must be rejected with 401."""
    expired_token = create_access_token(
        data={"sub": "admin", "role": "admin"},
        expires_delta=timedelta(seconds=-30),  # expired in past
    )
    with pytest.raises(HTTPException) as exc_info:
        decode_access_token(expired_token)
    assert exc_info.value.status_code == 401
    assert "has expired" in exc_info.value.detail


def test_logout_and_revocation_lifecycle(client: TestClient) -> None:
    """Full login -> access -> logout -> revoked token rejection flow."""
    login_rate_limiter.reset()
    token_revocation_store.reset()

    # 1. Login
    login_res = client.post("/api/v1/auth/login", json={"username": "admin", "password": settings.ADMIN_PASSWORD})
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Access /me succeeds
    me_res1 = client.get("/api/v1/auth/me", headers=headers)
    assert me_res1.status_code == 200
    assert me_res1.json()["username"] == "admin"

    # 3. Logout revokes token
    logout_res = client.post("/api/v1/auth/logout", headers=headers)
    assert logout_res.status_code == 200
    assert "revoked" in logout_res.json()["message"]

    # 4. Subsequent access with same token is rejected
    me_res2 = client.get("/api/v1/auth/me", headers=headers)
    assert me_res2.status_code == 401
    assert "Token has been revoked" in me_res2.json()["detail"]


def test_env_auth_fallback_when_no_database() -> None:
    """When ALLOW_ENV_AUTH_FALLBACK=True and DATABASE_URL is unset, admin env credentials authenticate cleanly."""
    from app.database import session as session_mod

    orig_factory = session_mod._SessionFactory
    orig_engine = session_mod._engine
    orig_url = session_mod.settings.DATABASE_URL
    orig_fallback = session_mod.settings.ALLOW_ENV_AUTH_FALLBACK
    orig_admin_user = session_mod.settings.ADMIN_USERNAME
    orig_admin_pwd = session_mod.settings.ADMIN_PASSWORD
    try:
        session_mod.settings.DATABASE_URL = None
        session_mod._SessionFactory = None
        session_mod._engine = None
        session_mod.settings.ALLOW_ENV_AUTH_FALLBACK = True
        session_mod.settings.ADMIN_USERNAME = "prod_admin"
        session_mod.settings.ADMIN_PASSWORD = "StrongAdminPassword2026!#"

        user = authenticate_user("prod_admin", "StrongAdminPassword2026!#", db=None)
        assert user is not None
        assert user["username"] == "prod_admin"
        assert user["role"] == "admin"

        bad_user = authenticate_user("prod_admin", "wrong-password", db=None)
        assert bad_user is None
    finally:
        session_mod.settings.DATABASE_URL = orig_url
        session_mod._SessionFactory = orig_factory
        session_mod._engine = orig_engine
        session_mod.settings.ALLOW_ENV_AUTH_FALLBACK = orig_fallback
        session_mod.settings.ADMIN_USERNAME = orig_admin_user
        session_mod.settings.ADMIN_PASSWORD = orig_admin_pwd
