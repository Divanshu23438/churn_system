"""Authentication endpoints for user login, OAuth2 token issuance, session verification, and revocation."""

from __future__ import annotations

from datetime import timedelta
import ipaddress
import logging
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.auth import (
    CurrentUser,
    LoginRequest,
    TokenResponse,
    authenticate_user,
    create_access_token,
    get_current_user,
    login_rate_limiter,
    oauth2_scheme,
    revoke_token,
)
from app.config import settings
from app.database import get_optional_db
from app.repositories.audit_repository import AuditRepository

logger = logging.getLogger("teleguard.security")
router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def is_trusted_proxy(peer_ip: str, trusted_list: Optional[List[str]] = None) -> bool:
    """Check whether a connecting peer IP is a recognized, trusted reverse proxy."""
    if not peer_ip:
        return False
    if peer_ip in ("testclient", "localhost"):
        return True
    proxies = trusted_list if trusted_list is not None else settings.TRUSTED_PROXIES
    try:
        peer = ipaddress.ip_address(peer_ip)
        for entry in proxies:
            entry_clean = entry.strip()
            if not entry_clean:
                continue
            if entry_clean in ("testclient", "localhost"):
                if peer_ip == entry_clean:
                    return True
                continue
            try:
                if "/" in entry_clean:
                    if peer in ipaddress.ip_network(entry_clean, strict=False):
                        return True
                else:
                    if peer == ipaddress.ip_address(entry_clean):
                        return True
            except ValueError:
                continue
    except ValueError:
        pass
    return False


def get_client_ip(request: Request) -> str:
    """Extract client IP address, only honoring X-Forwarded-For if connecting peer is trusted."""
    peer_ip = request.client.host if request.client else "127.0.0.1"
    if is_trusted_proxy(peer_ip):
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return peer_ip


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate with username and password (JSON)",
)
def login_json(
    payload: LoginRequest,
    request: Request,
    db: Optional[Session] = Depends(get_optional_db),
) -> TokenResponse:
    """Authenticate credentials with rate-limiting and return a signed JWT access token."""
    client_ip = get_client_ip(request)

    # 1. Check rate limiter lockout
    is_locked, retry_after = login_rate_limiter.is_locked_out(client_ip, payload.username)
    if is_locked:
        logger.warning(
            "SECURITY EVENT: Blocked login attempt under active rate limit for user '%s' from IP %s",
            payload.username, client_ip,
        )
        if db is not None:
            try:
                audit_repo = AuditRepository(db)
                audit_repo.log_auth_event(
                    action="login_lockout",
                    ip_address=client_ip,
                    username=payload.username,
                    success=False,
                    user_agent=request.headers.get("user-agent"),
                    details={"retry_after": retry_after, "reason": "rate_limit_exceeded"},
                )
                db.commit()
            except Exception as exc:
                logger.warning("Failed to persist audit log for login lockout (%s)", type(exc).__name__)

        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed login attempts. Please retry after {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    # 2. Authenticate credentials against database (with timing mitigation)
    user = authenticate_user(payload.username, payload.password, db=db)
    if not user:
        is_now_locked, lock_duration = login_rate_limiter.record_failure(client_ip, payload.username)
        logger.warning(
            "SECURITY EVENT: Failed login attempt for user '%s' from IP %s",
            payload.username, client_ip,
        )
        if db is not None:
            try:
                audit_repo = AuditRepository(db)
                audit_repo.log_auth_event(
                    action="login_failed",
                    ip_address=client_ip,
                    username=payload.username,
                    success=False,
                    user_agent=request.headers.get("user-agent"),
                    details={"reason": "invalid_credentials", "locked_out": is_now_locked},
                )
                db.commit()
            except Exception as exc:
                logger.warning("Failed to persist audit log for login failure (%s)", type(exc).__name__)

        if is_now_locked:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Too many failed login attempts. Please retry after {lock_duration} seconds.",
                headers={"Retry-After": str(lock_duration)},
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 3. Successful authentication
    login_rate_limiter.record_success(client_ip, payload.username)
    logger.info("SECURITY EVENT: Successful login for user '%s' from IP %s", payload.username, client_ip)

    if db is not None:
        try:
            audit_repo = AuditRepository(db)
            audit_repo.log_auth_event(
                action="login_success",
                ip_address=client_ip,
                username=user["username"],
                user_id=user.get("id"),
                success=True,
                user_agent=request.headers.get("user-agent"),
                details={"role": user["role"]},
            )
            db.commit()
        except Exception as exc:
            logger.warning("Failed to persist audit log for login success (%s)", type(exc).__name__)

    expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    token = create_access_token(
        data={"sub": user["username"], "role": user["role"]},
        expires_delta=expires_delta,
    )
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in_seconds=int(expires_delta.total_seconds()),
        user={"username": user["username"], "role": user["role"]},
    )


@router.post(
    "/token",
    response_model=TokenResponse,
    summary="OAuth2-compatible token issuance (Form data)",
)
def login_oauth2(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Optional[Session] = Depends(get_optional_db),
) -> TokenResponse:
    """OAuth2 password form endpoint for Swagger UI with rate limiting."""
    client_ip = get_client_ip(request)

    # 1. Check rate limiter lockout
    is_locked, retry_after = login_rate_limiter.is_locked_out(client_ip, form_data.username)
    if is_locked:
        logger.warning(
            "SECURITY EVENT: Blocked token attempt under active rate limit for user '%s' from IP %s",
            form_data.username, client_ip,
        )
        if db is not None:
            try:
                audit_repo = AuditRepository(db)
                audit_repo.log_auth_event(
                    action="login_lockout",
                    ip_address=client_ip,
                    username=form_data.username,
                    success=False,
                    user_agent=request.headers.get("user-agent"),
                    details={"retry_after": retry_after, "reason": "rate_limit_exceeded"},
                )
                db.commit()
            except Exception as exc:
                logger.warning("Failed to persist audit log for token lockout (%s)", type(exc).__name__)

        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed login attempts. Please retry after {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    # 2. Authenticate credentials against database
    user = authenticate_user(form_data.username, form_data.password, db=db)
    if not user:
        is_now_locked, lock_duration = login_rate_limiter.record_failure(client_ip, form_data.username)
        logger.warning(
            "SECURITY EVENT: Failed token attempt for user '%s' from IP %s",
            form_data.username, client_ip,
        )
        if db is not None:
            try:
                audit_repo = AuditRepository(db)
                audit_repo.log_auth_event(
                    action="login_failed",
                    ip_address=client_ip,
                    username=form_data.username,
                    success=False,
                    user_agent=request.headers.get("user-agent"),
                    details={"reason": "invalid_credentials", "locked_out": is_now_locked},
                )
                db.commit()
            except Exception as exc:
                logger.warning("Failed to persist audit log for token failure (%s)", type(exc).__name__)

        if is_now_locked:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Too many failed login attempts. Please retry after {lock_duration} seconds.",
                headers={"Retry-After": str(lock_duration)},
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 3. Successful authentication
    login_rate_limiter.record_success(client_ip, form_data.username)
    logger.info("SECURITY EVENT: Successful token issue for user '%s' from IP %s", form_data.username, client_ip)

    if db is not None:
        try:
            audit_repo = AuditRepository(db)
            audit_repo.log_auth_event(
                action="login_success",
                ip_address=client_ip,
                username=user["username"],
                user_id=user.get("id"),
                success=True,
                user_agent=request.headers.get("user-agent"),
                details={"role": user["role"]},
            )
            db.commit()
        except Exception as exc:
            logger.warning("Failed to persist audit log for token success (%s)", type(exc).__name__)

    expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    token = create_access_token(
        data={"sub": user["username"], "role": user["role"]},
        expires_delta=expires_delta,
    )
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in_seconds=int(expires_delta.total_seconds()),
        user={"username": user["username"], "role": user["role"]},
    )


@router.get(
    "/me",
    response_model=CurrentUser,
    summary="Get current authenticated user profile and role",
)
def read_current_user(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """Verify and return the active authenticated user context."""
    return current_user


@router.post(
    "/logout",
    summary="Revoke the active JWT session token",
)
def logout(
    request: Request,
    token: Optional[str] = Depends(oauth2_scheme),
    current_user: CurrentUser = Depends(get_current_user),
    db: Optional[Session] = Depends(get_optional_db),
) -> Dict[str, str]:
    """Revoke the current user's session token and invalidate it."""
    client_ip = get_client_ip(request)
    revoked = False
    if token:
        revoke_token(token)
        revoked = True

    if db is not None:
        try:
            audit_repo = AuditRepository(db)
            audit_repo.log_auth_event(
                action="logout",
                ip_address=client_ip,
                username=current_user.username,
                success=True,
                user_agent=request.headers.get("user-agent"),
                details={"revoked": revoked, "role": current_user.role},
            )
            db.commit()
        except Exception as exc:
            logger.warning("Failed to persist audit log for logout (%s)", type(exc).__name__)

    return {"message": "Successfully logged out. Session token has been revoked."}
