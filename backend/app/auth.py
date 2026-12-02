"""Authentication, authorization, JWT token management, and role-based access control."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from enum import Enum
import hashlib
import hmac
import logging
import secrets
import threading
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
import jwt
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import settings

logger = logging.getLogger("teleguard.security")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token", auto_error=False)


class UserRole(str, Enum):
    """Role-based access control tiers."""

    ADMIN = "admin"
    ANALYST = "analyst"
    VIEWER = "viewer"


class CurrentUser(BaseModel):
    """Authenticated user context."""

    username: str
    role: str


class TokenResponse(BaseModel):
    """OAuth2 / JWT token response model."""

    access_token: str
    token_type: str = "bearer"
    expires_in_seconds: int
    user: Dict[str, Any]


class LoginRequest(BaseModel):
    """JSON credentials payload for login."""

    username: str
    password: str


# ==============================================================================
# Token Revocation Store (Redis with Thread-Safe In-Memory TTL Fallback)
# ==============================================================================
class TokenRevocationStore:
    """Manages revoked JWT tokens using Redis with automatic TTL expiration,

    with thread-safe in-memory TTL dictionary fallback when Redis is unconfigured or unreachable.
    """

    def __init__(self, redis_url: Optional[str] = None) -> None:
        self._redis_url = redis_url
        self._redis_client = None
        self._lock = threading.Lock()
        self._memory_store: Dict[str, float] = {}  # jti: exp_timestamp
        self._init_redis()

    def _init_redis(self) -> None:
        if self._redis_url:
            try:
                import redis
                client = redis.Redis.from_url(
                    self._redis_url,
                    decode_responses=True,
                    socket_connect_timeout=2.0,
                    socket_timeout=2.0,
                )
                client.ping()
                self._redis_client = client
                logger.info("Connected to Redis for JWT token revocation.")
            except Exception as exc:
                logger.warning(
                    "Redis revocation store unavailable (%s). Falling back to in-memory TTL store.",
                    str(exc),
                )
                self._redis_client = None

    def revoke(self, jti: str, exp_timestamp: float) -> bool:
        """Revoke a token by its jti, persisting until exp_timestamp."""
        if not jti:
            return False

        now = time.time()
        ttl = max(1, int(exp_timestamp - now))

        if self._redis_client:
            try:
                self._redis_client.set(f"teleguard:revoked_token:{jti}", "1", ex=ttl)
                logger.info("SECURITY EVENT: Token jti '%s...' revoked in Redis (TTL: %ds).", jti[:8], ttl)
                return True
            except Exception as exc:
                logger.warning("Redis error during revocation (%s); falling back to memory.", str(exc))

        with self._lock:
            self._cleanup_memory()
            self._memory_store[jti] = exp_timestamp
        logger.info("SECURITY EVENT: Token jti '%s...' revoked in memory store (TTL: %ds).", jti[:8], ttl)
        return True

    def is_revoked(self, jti: str) -> bool:
        """Check if jti is marked as revoked."""
        if not jti:
            return False

        if self._redis_client:
            try:
                val = self._redis_client.get(f"teleguard:revoked_token:{jti}")
                if val is not None:
                    return True
            except Exception as exc:
                logger.warning("Redis error checking revocation (%s); checking memory store.", str(exc))

        with self._lock:
            self._cleanup_memory()
            return jti in self._memory_store

    def _cleanup_memory(self) -> None:
        """Prune expired JTIs from memory store."""
        now = time.time()
        expired = [k for k, exp in self._memory_store.items() if exp <= now]
        for k in expired:
            del self._memory_store[k]

    def reset(self) -> None:
        """Clear revocation state (primarily used in test suites)."""
        with self._lock:
            self._memory_store.clear()
        if self._redis_client:
            try:
                keys = self._redis_client.keys("teleguard:revoked_token:*")
                if keys:
                    self._redis_client.delete(*keys)
            except Exception:
                pass


token_revocation_store = TokenRevocationStore(settings.REDIS_URL)


def revoke_token(token: str) -> bool:
    """Revoke a token by decoding its jti and exp claims and persisting to revocation store."""
    try:
        payload = jwt.decode(
            token,
            settings.AUTH_SECRET_KEY,
            algorithms=[settings.AUTH_ALGORITHM],
            options={"verify_exp": False},
        )
        jti = payload.get("jti")
        exp = payload.get("exp")
        exp_ts = float(exp) if exp else time.time() + (settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60)
        if jti:
            return token_revocation_store.revoke(jti, exp_ts)
    except Exception as exc:
        logger.warning("SECURITY EVENT: Failed token revocation attempt: %s", str(exc))
    return False


def is_token_revoked(payload: Dict[str, Any]) -> bool:
    """Check if token payload's jti is present in the revocation store."""
    jti = payload.get("jti")
    if not jti:
        return False
    return token_revocation_store.is_revoked(jti)


# ==============================================================================
# Login Rate Limiter (Redis Atomic Sliding-Window with In-Memory Fallback)
# ==============================================================================
class LoginRateLimiter:
    """Sliding-window rate limiter for authentication endpoints.

    Protects against credential stuffing and brute-force attacks while preventing
    account lockout denial-of-service (Account DoS) by keying lockouts to:
      1. `ip:{client_ip}` (global limit per connecting IP)
      2. `ip_user:{client_ip}:{username.lower()}` (targeted limit per IP + account)

    Uses Redis pipelines with atomic ZREMRANGEBYSCORE/ZADD/EXPIRE operations when
    available, falling back safely to a thread-safe local in-memory sliding window.
    """

    def __init__(self, redis_url: Optional[str] = None) -> None:
        self._redis_url = redis_url
        self._redis_client = None
        self._lock = threading.Lock()
        self._failures: Dict[str, List[float]] = {}
        self._lockouts: Dict[str, float] = {}
        self._init_redis()

    def _init_redis(self) -> None:
        if self._redis_url:
            try:
                import redis
                client = redis.Redis.from_url(
                    self._redis_url,
                    decode_responses=True,
                    socket_connect_timeout=2.0,
                    socket_timeout=2.0,
                )
                client.ping()
                self._redis_client = client
                logger.info("Connected to Redis for login rate limiting.")
            except Exception as exc:
                logger.warning(
                    "Redis rate limiter unavailable (%s). Falling back to in-memory sliding-window limiter.",
                    str(exc),
                )
                self._redis_client = None

    def _get_keys(self, client_ip: str, username: str) -> Tuple[str, str]:
        return f"ip:{client_ip}", f"ip_user:{client_ip}:{username.lower()}"

    def is_locked_out(self, client_ip: str, username: str) -> Tuple[bool, int]:
        """Check if client IP or (client IP, username) is currently in lockout.

        Returns (is_locked, retry_after_seconds).
        """
        now = time.time()

        if self._redis_client:
            try:
                max_retry = 0
                is_locked = False
                for key in self._get_keys(client_ip, username):
                    redis_lockout_key = f"teleguard:ratelimit:lockout:{key}"
                    ttl = self._redis_client.ttl(redis_lockout_key)
                    if ttl and ttl > 0:
                        is_locked = True
                        max_retry = max(max_retry, int(ttl))
                if is_locked:
                    return True, max(1, max_retry)
            except Exception as exc:
                logger.warning("Redis error checking rate limit lockout (%s); checking memory.", str(exc))

        with self._lock:
            for key in self._get_keys(client_ip, username):
                if key in self._lockouts:
                    lockout_until = self._lockouts[key]
                    if now < lockout_until:
                        return True, max(1, int(lockout_until - now))
                    else:
                        del self._lockouts[key]
        return False, 0

    def record_failure(self, client_ip: str, username: str) -> Tuple[bool, int]:
        """Record a login failure and trigger lockout if thresholds are exceeded."""
        now = time.time()
        window = settings.RATE_LIMIT_LOGIN_WINDOW_SECONDS
        max_attempts = settings.RATE_LIMIT_LOGIN_ATTEMPTS
        lockout_duration = settings.RATE_LIMIT_LOCKOUT_SECONDS

        if self._redis_client:
            try:
                is_locked = False
                for key in self._get_keys(client_ip, username):
                    fail_key = f"teleguard:ratelimit:failures:{key}"
                    lock_key = f"teleguard:ratelimit:lockout:{key}"

                    pipe = self._redis_client.pipeline()
                    # 1. Remove expired timestamps outside sliding window
                    pipe.zremrangebyscore(fail_key, 0, now - window)
                    # 2. Add current timestamp
                    pipe.zadd(fail_key, {str(now): now})
                    # 3. Get total count within window
                    pipe.zcard(fail_key)
                    # 4. Set expiry on failure set
                    pipe.expire(fail_key, window * 2)
                    results = pipe.execute()

                    count = results[2]
                    if count >= max_attempts:
                        # Set lockout with TTL
                        self._redis_client.set(lock_key, "1", ex=lockout_duration)
                        self._redis_client.delete(fail_key)
                        logger.warning(
                            "SECURITY EVENT: Rate limit exceeded (Redis) for %s. Lockout %ds. IP: %s",
                            key, lockout_duration, client_ip,
                        )
                        is_locked = True

                if is_locked:
                    return True, lockout_duration
                return False, 0
            except Exception as exc:
                logger.warning("Redis error recording failure (%s); falling back to memory.", str(exc))

        with self._lock:
            is_locked = False
            for key in self._get_keys(client_ip, username):
                attempts = [t for t in self._failures.get(key, []) if now - t < window]
                attempts.append(now)
                self._failures[key] = attempts

                if len(attempts) >= max_attempts:
                    self._lockouts[key] = now + lockout_duration
                    self._failures[key] = []
                    logger.warning(
                        "SECURITY EVENT: Rate limit exceeded for %s. Temporary lockout for %d seconds. IP: %s",
                        key, lockout_duration, client_ip,
                    )
                    is_locked = True
            if is_locked:
                return True, lockout_duration
        return False, 0

    def record_success(self, client_ip: str, username: str) -> None:
        """Clear failure history on successful login."""
        if self._redis_client:
            try:
                for key in self._get_keys(client_ip, username):
                    self._redis_client.delete(
                        f"teleguard:ratelimit:failures:{key}",
                        f"teleguard:ratelimit:lockout:{key}",
                    )
            except Exception as exc:
                logger.warning("Redis error clearing rate limits (%s).", str(exc))

        with self._lock:
            for key in self._get_keys(client_ip, username):
                self._failures.pop(key, None)
                self._lockouts.pop(key, None)

    def reset(self) -> None:
        """Reset all rate limiter state (used in testing)."""
        with self._lock:
            self._failures.clear()
            self._lockouts.clear()

        if self._redis_client:
            try:
                keys = self._redis_client.keys("teleguard:ratelimit:*")
                if keys:
                    self._redis_client.delete(*keys)
            except Exception:
                pass


login_rate_limiter = LoginRateLimiter(settings.REDIS_URL)


# ==============================================================================
# Password Hashing & Verification (PBKDF2-HMAC-SHA256, 100,000 iterations)
# ==============================================================================
def hash_password(password: str, salt: Optional[str] = None) -> str:
    """Hash password using PBKDF2-HMAC-SHA256 with a cryptographically unique salt."""
    if salt is None:
        salt = secrets.token_hex(16)
    key = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        100_000,
    )
    return f"{salt}${key.hex()}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against salt$hash representation using constant-time comparison."""
    try:
        salt, stored_hash = hashed_password.split("$")
        computed = hashlib.pbkdf2_hmac(
            "sha256",
            plain_password.encode("utf-8"),
            salt.encode("utf-8"),
            100_000,
        ).hex()
        return hmac.compare_digest(computed, stored_hash)
    except Exception:
        return False


# Fixed precomputed dummy hash generated with PBKDF2-HMAC-SHA256 (100,000 iterations)
# Used to equalize execution time when a requested username does not exist
_DUMMY_SALT = "00" * 16
_DUMMY_HASH = hash_password("dummy_password_for_timing_mitigation", salt=_DUMMY_SALT)


# ==============================================================================
# Database-Backed User Authentication with Fallback Support
# ==============================================================================
def get_user_database(db: Optional[Session] = None) -> Dict[str, Dict[str, Any]]:
    """Return dictionary of registered users for backwards compatibility and audit tests."""
    from app.database.session import SessionLocal
    from app.repositories.user_repository import UserRepository

    session = db
    close_session = False
    if session is None:
        try:
            session = SessionLocal()
            close_session = True
        except Exception:
            return {}

    try:
        repo = UserRepository(session)
        users = repo.get_all_users()
        if not users:
            try:
                repo.bootstrap_admin()
                users = repo.get_all_users()
            except Exception as b_exc:
                logger.warning("Could not auto-bootstrap admin in get_user_database: %s", b_exc)

        result = {}
        for u in users:
            roles = repo.get_user_roles(u)
            result[u.username] = {
                "id": str(u.id),
                "username": u.username,
                "password_hash": u.password_hash,
                "role": roles[0] if roles else UserRole.VIEWER.value,
                "is_active": u.is_active,
            }
        return result
    finally:
        if close_session and session:
            session.close()


def authenticate_user(
    username: str,
    password: str,
    db: Optional[Session] = None,
) -> Optional[Dict[str, Any]]:
    """Authenticate username and password against the database with timing attack mitigation.

    Security guarantees:
    - Constant-time verification using PBKDF2-HMAC-SHA256.
    - Dummy hash verification on unknown username to equalize CPU execution time.
    - Safe handling when database is unavailable.
    """
    from app.database.session import SessionLocal
    from app.repositories.user_repository import UserRepository

    session = db
    close_session = False
    if session is None:
        try:
            session = SessionLocal()
            close_session = True
        except Exception as exc:
            if settings.ALLOW_ENV_AUTH_FALLBACK and not settings.DATABASE_URL:
                # Equalize execution time with DB PBKDF2 verification before checking env credentials
                verify_password(password, _DUMMY_HASH)
                user_ok = hmac.compare_digest(
                    username.strip().encode("utf-8"),
                    settings.ADMIN_USERNAME.strip().encode("utf-8"),
                )
                pwd_ok = hmac.compare_digest(
                    password.encode("utf-8"),
                    settings.ADMIN_PASSWORD.encode("utf-8"),
                )
                if user_ok and pwd_ok:
                    return {
                        "id": "env-admin",
                        "username": settings.ADMIN_USERNAME.strip(),
                        "role": UserRole.ADMIN.value,
                        "roles": [UserRole.ADMIN.value],
                        "is_active": True,
                    }
                return None

            logger.error("Database connection unavailable during authenticate_user: %s", str(exc))
            # Run dummy verification to prevent timing discrepancy before raising
            verify_password(password, _DUMMY_HASH)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Authentication service temporarily unavailable: database error.",
            )

    try:
        repo = UserRepository(session)
        user = repo.get_by_username(username)

        if user is None:
            # Execute dummy verification to consume identical CPU cycles (~100,000 PBKDF2 iterations)
            verify_password(password, _DUMMY_HASH)
            return None

        if not user.is_active:
            # Inactive account: consume dummy work to prevent timing enumeration
            verify_password(password, _DUMMY_HASH)
            logger.warning("SECURITY EVENT: Login attempted for inactive account '%s'.", username)
            return None

        if not verify_password(password, user.password_hash):
            return None

        # Success: update last login timestamp
        try:
            repo.update_last_login(user.id)
        except Exception as exc:
            logger.warning("Could not update last login for '%s': %s", username, str(exc))

        roles = repo.get_user_roles(user)
        primary_role = roles[0] if roles else UserRole.VIEWER.value

        return {
            "id": str(user.id),
            "username": user.username,
            "role": primary_role,
            "roles": roles,
            "password_hash": user.password_hash,
            "is_active": user.is_active,
        }
    finally:
        if close_session and session:
            session.close()


def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Sign and encode a JWT access token containing subject, role, and jti claims."""
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({
        "exp": expire,
        "iat": now,
        "jti": secrets.token_hex(16),
    })
    return jwt.encode(to_encode, settings.AUTH_SECRET_KEY, algorithm=settings.AUTH_ALGORITHM)


def decode_access_token(token: str) -> Dict[str, Any]:
    """Decode and validate a JWT access token, verifying signature, expiration, and revocation status."""
    try:
        payload = jwt.decode(
            token,
            settings.AUTH_SECRET_KEY,
            algorithms=[settings.AUTH_ALGORITHM],
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if is_token_revoked(payload):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return payload


async def get_current_user(
    token: Optional[str] = Depends(oauth2_scheme),
    api_key: Optional[str] = Header(None, alias="X-API-Key"),
) -> CurrentUser:
    """FastAPI dependency to extract and validate the authenticated user."""
    if not settings.AUTH_ENABLED:
        return CurrentUser(username="dev_admin", role=UserRole.ADMIN.value)

    # Static service API key check
    if settings.ADMIN_API_KEY and api_key and hmac.compare_digest(api_key, settings.ADMIN_API_KEY):
        return CurrentUser(username="service_account", role=UserRole.ADMIN.value)

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication credentials.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(token)
    username = payload.get("sub")
    roles_list = payload.get("roles")
    role = payload.get("role") or (roles_list[0] if roles_list else None) or UserRole.VIEWER.value
    if not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload: missing subject claim.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return CurrentUser(username=str(username), role=str(role))


def require_role(allowed_roles: List[str]):
    """Factory dependency enforcing that the current user possesses an allowed role."""

    def role_checker(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access forbidden: User with role '{current_user.role}' lacks required permissions ({allowed_roles}).",
            )
        return current_user

    return role_checker


# Role-based dependency shortcuts
require_analyst_or_admin = require_role([UserRole.ADMIN.value, UserRole.ANALYST.value])
require_admin_only = require_role([UserRole.ADMIN.value])
