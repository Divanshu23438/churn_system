"""Authentication endpoints for user login, OAuth2 token issuance, session verification, and revocation."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm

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

logger = logging.getLogger("teleguard.security")
router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def get_client_ip(request: Request) -> str:
    """Extract client IP address, respecting X-Forwarded-For when present."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "127.0.0.1"


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Authenticate with username and password (JSON)",
)
def login_json(payload: LoginRequest, request: Request) -> TokenResponse:
    """Authenticate credentials with rate-limiting and return a signed JWT access token."""
    client_ip = get_client_ip(request)

    # 1. Check rate limiter lockout
    is_locked, retry_after = login_rate_limiter.is_locked_out(client_ip, payload.username)
    if is_locked:
        logger.warning(
            "SECURITY EVENT: Blocked login attempt under active rate limit for user '%s' from IP %s",
            payload.username, client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed login attempts. Please retry after {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    # 2. Authenticate credentials (with timing mitigation)
    user = authenticate_user(payload.username, payload.password)
    if not user:
        is_now_locked, lock_duration = login_rate_limiter.record_failure(client_ip, payload.username)
        logger.warning(
            "SECURITY EVENT: Failed login attempt for user '%s' from IP %s",
            payload.username, client_ip,
        )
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
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed login attempts. Please retry after {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    # 2. Authenticate credentials
    user = authenticate_user(form_data.username, form_data.password)
    if not user:
        is_now_locked, lock_duration = login_rate_limiter.record_failure(client_ip, form_data.username)
        logger.warning(
            "SECURITY EVENT: Failed token attempt for user '%s' from IP %s",
            form_data.username, client_ip,
        )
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
    token: Optional[str] = Depends(oauth2_scheme),
    current_user: CurrentUser = Depends(get_current_user),
) -> Dict[str, str]:
    """Revoke the current user's session token and invalidate it."""
    if token:
        revoke_token(token)
    return {"message": "Successfully logged out. Session token has been revoked."}
