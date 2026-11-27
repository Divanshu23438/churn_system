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
# In-Memory Token Revocation Store
# In multi-worker production deployments, replace this with a shared Redis store.
# ==============================================================================
_REVOKED_JTIS: Set[str] = set()
_REVOCATION_LOCK = threading.Lock()


def revoke_token(token: str) -> bool:
    """Revoke a token by adding its jti claim to the revocation blocklist."""
    try:
        # Decode without verifying expiration to allow revoking expired tokens as well
        payload = jwt.decode(
            token,
            settings.AUTH_SECRET_KEY,
            algorithms=[settings.AUTH_ALGORITHM],
            options={"verify_exp": False},
        )
        jti = payload.get("jti")
        if jti:
            with _REVOCATION_LOCK:
                _REVOKED_JTIS.add(jti)
            logger.info("SECURITY EVENT: Token revoked for user '%s' (jti: %s...)", payload.get("sub"), jti[:8])
            return True
    except Exception as exc:
        logger.warning("SECURITY EVENT: Failed token revocation attempt: %s", str(exc))
    return False


def is_token_revoked(payload: Dict[str, Any]) -> bool:
    """Check if token's jti is in the revocation blocklist."""
    jti = payload.get("jti")
    if not jti:
        return False
    with _REVOCATION_LOCK:
        return jti in _REVOKED_JTIS


# ==============================================================================
# Thread-Safe Login Rate Limiter (Brute-Force & Denial-of-Service Defense)
# In multi-worker production deployments, replace this with Redis sliding-window.
# ==============================================================================
class LoginRateLimiter:
    """Thread-safe sliding-window rate limiter for authentication endpoints.

    Protects against credential stuffing and brute-force attacks while preventing
    account lockout denial-of-service (Account DoS) by keying lockouts to (client_ip)
    and (client_ip, username) pairs.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._failures: Dict[str, List[float]] = {}
        self._lockouts: Dict[str, float] = {}

    def _get_keys(self, client_ip: str, username: str) -> Tuple[str, str]:
        return f"ip:{client_ip}", f"ip_user:{client_ip}:{username.lower()}"

    def is_locked_out(self, client_ip: str, username: str) -> Tuple[bool, int]:
        """Check if client IP or (client IP, username) is currently in lockout. Returns (is_locked, retry_after_seconds)."""
        now = time.time()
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
        with self._lock:
            for key in self._get_keys(client_ip, username):
                self._failures.pop(key, None)
                self._lockouts.pop(key, None)

    def reset(self) -> None:
        """Reset all rate limiter state (used in testing)."""
        with self._lock:
            self._failures.clear()
            self._lockouts.clear()


login_rate_limiter = LoginRateLimiter()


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
    """Verify plain password against stored salt$hash in constant time."""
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

# Cached in-memory user registry with dynamic unique random salts
_USER_STORE: Optional[Dict[str, Dict[str, Any]]] = None
_STORE_LOCK = threading.Lock()


def get_user_database() -> Dict[str, Dict[str, Any]]:
    """Return in-memory authenticated user dictionary with unique random salts."""
    global _USER_STORE
    with _STORE_LOCK:
        if (
            _USER_STORE is None
            or _USER_STORE.get(settings.ADMIN_USERNAME, {}).get("raw_password") != settings.ADMIN_PASSWORD
        ):
            _USER_STORE = {
                settings.ADMIN_USERNAME: {
                    "username": settings.ADMIN_USERNAME,
                    "password_hash": hash_password(settings.ADMIN_PASSWORD),
                    "role": UserRole.ADMIN.value,
                    "raw_password": settings.ADMIN_PASSWORD,
                },
                "analyst": {
                    "username": "analyst",
                    "password_hash": hash_password("analyst123"),
                    "role": UserRole.ANALYST.value,
                    "raw_password": "analyst123",
                },
                "viewer": {
                    "username": "viewer",
                    "password_hash": hash_password("viewer123"),
                    "role": UserRole.VIEWER.value,
                    "raw_password": "viewer123",
                },
            }
        return _USER_STORE


def authenticate_user(username: str, password: str) -> Optional[Dict[str, Any]]:
    """Authenticate username and password against the user database with timing attack mitigation."""
    users = get_user_database()
    user = users.get(username)
    if user is None:
        # Execute dummy verification to consume identical CPU cycles (~100,000 PBKDF2 iterations)
        verify_password(password, _DUMMY_HASH)
        return None
    if not verify_password(password, user["password_hash"]):
        return None
    return user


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
    role = payload.get("role", UserRole.VIEWER.value)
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
