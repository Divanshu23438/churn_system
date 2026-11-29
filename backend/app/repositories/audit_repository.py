"""Audit repository for operational and security event tracking, filtering, and sanitization."""

from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional, Set, Union
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog

logger = logging.getLogger("teleguard.repository.audit")

# Sensitive keys that must be stripped or masked from audit details
SENSITIVE_DETAIL_KEYS: Set[str] = {
    "password",
    "password_hash",
    "passwd",
    "pwd",
    "token",
    "access_token",
    "refresh_token",
    "jwt",
    "api_key",
    "secret",
    "client_secret",
    "authorization",
    "auth_header",
    "credentials",
    "credit_card",
    "card_number",
    "cvv",
    "ssn",
    "private_key",
}


def _clean_scalar(val: Any) -> Any:
    """Sanitize raw scalar values containing JWTs, bearer tokens, or keys."""
    if isinstance(val, str):
        val_clean = val.strip()
        if val_clean.lower().startswith("bearer "):
            return "[REDACTED_TOKEN]"
        if val_clean.startswith("eyJ") and len(val_clean) > 30:
            return "[REDACTED_JWT]"
        if "PRIVATE KEY" in val_clean:
            return "[REDACTED_KEY]"
    return val


def _clean_sequence(items: Any) -> List[Any]:
    """Recursively sanitize nested lists, tuples, and sets."""
    cleaned = []
    for item in items:
        if isinstance(item, dict):
            cleaned.append(sanitize_audit_details(item))
        elif isinstance(item, (list, tuple, set)):
            cleaned.append(_clean_sequence(item))
        elif isinstance(item, (str, int, float, bool)) or item is None:
            cleaned.append(_clean_scalar(item))
        else:
            cleaned.append(str(item))
    return cleaned


def sanitize_audit_details(details: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Recursively scrub sensitive keys, tokens, and credentials from audit event payloads."""
    if details is None:
        return None
    if not isinstance(details, dict):
        return {"value": str(details)}

    sanitized: Dict[str, Any] = {}
    for key, val in details.items():
        lower_key = str(key).lower()
        if any(sensitive in lower_key for sensitive in SENSITIVE_DETAIL_KEYS):
            sanitized[key] = "[REDACTED]"
        elif isinstance(val, dict):
            sanitized[key] = sanitize_audit_details(val)
        elif isinstance(val, (list, tuple, set)):
            sanitized[key] = _clean_sequence(val)
        elif isinstance(val, (str, int, float, bool)) or val is None:
            sanitized[key] = _clean_scalar(val)
        else:
            sanitized[key] = str(val)

    return sanitized


class AuditRepository:
    """Encapsulates persistent audit trail operations."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def log_event(
        self,
        action: str,
        ip_address: str,
        user_id: Optional[Union[uuid.UUID, str]] = None,
        username: Optional[str] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        user_agent: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        created_at: Optional[datetime] = None,
    ) -> AuditLog:
        """Create and persist a sanitized audit event."""
        if not action or not str(action).strip():
            raise ValueError("action is required for audit events.")

        clean_action = str(action).strip()
        clean_ip = str(ip_address).strip() if ip_address else "127.0.0.1"

        # Safely normalize UUID
        uid: Optional[uuid.UUID] = None
        if user_id:
            if isinstance(user_id, uuid.UUID):
                uid = user_id
            else:
                try:
                    uid = uuid.UUID(str(user_id))
                except ValueError:
                    uid = None

        sanitized_details = sanitize_audit_details(details)
        timestamp = created_at or datetime.now(timezone.utc)

        log_entry = AuditLog(
            id=uuid.uuid4(),
            user_id=uid,
            username=str(username).strip() if username else None,
            action=clean_action,
            resource_type=str(resource_type).strip() if resource_type else None,
            resource_id=str(resource_id).strip() if resource_id else None,
            ip_address=clean_ip[:45],
            user_agent=str(user_agent)[:512] if user_agent else None,
            details=sanitized_details,
            created_at=timestamp,
        )

        self.session.add(log_entry)
        self.session.flush()
        return log_entry

    def log_auth_event(
        self,
        action: str,
        ip_address: str,
        username: Optional[str] = None,
        user_id: Optional[Union[uuid.UUID, str]] = None,
        success: bool = True,
        user_agent: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> AuditLog:
        """Helper to record authentication events (login, logout, token revocation)."""
        auth_details = dict(details or {})
        auth_details["success"] = bool(success)
        return self.log_event(
            action=action,
            ip_address=ip_address,
            user_id=user_id,
            username=username,
            resource_type="auth",
            resource_id=username,
            user_agent=user_agent,
            details=auth_details,
        )

    def log_customer_change(
        self,
        action: str,
        customer_id: str,
        ip_address: str,
        username: Optional[str] = None,
        user_id: Optional[Union[uuid.UUID, str]] = None,
        details: Optional[Dict[str, Any]] = None,
        user_agent: Optional[str] = None,
    ) -> AuditLog:
        """Helper to record customer entity creation, modification, or deletion."""
        return self.log_event(
            action=action,
            ip_address=ip_address,
            user_id=user_id,
            username=username,
            resource_type="customer",
            resource_id=customer_id,
            user_agent=user_agent,
            details=details,
        )

    def log_prediction_event(
        self,
        action: str,
        customer_id: Optional[str],
        ip_address: str,
        username: Optional[str] = None,
        user_id: Optional[Union[uuid.UUID, str]] = None,
        details: Optional[Dict[str, Any]] = None,
        user_agent: Optional[str] = None,
    ) -> AuditLog:
        """Helper to record prediction inference activities."""
        return self.log_event(
            action=action,
            ip_address=ip_address,
            user_id=user_id,
            username=username,
            resource_type="prediction",
            resource_id=customer_id,
            user_agent=user_agent,
            details=details,
        )

    def list_logs(
        self,
        page: int = 1,
        page_size: int = 20,
        action: Optional[str] = None,
        username: Optional[str] = None,
        user_id: Optional[Union[uuid.UUID, str]] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """Return paginated audit log records, ordered newest first."""
        safe_page = max(1, page)
        safe_page_size = min(max(1, page_size), 200)

        stmt = select(AuditLog)
        stmt = self._apply_filters(
            stmt,
            action=action,
            username=username,
            user_id=user_id,
            resource_type=resource_type,
            resource_id=resource_id,
            start_date=start_date,
            end_date=end_date,
        )

        count_stmt = select(func.count(AuditLog.id))
        count_stmt = self._apply_filters(
            count_stmt,
            action=action,
            username=username,
            user_id=user_id,
            resource_type=resource_type,
            resource_id=resource_id,
            start_date=start_date,
            end_date=end_date,
        )
        total_items = self.session.execute(count_stmt).scalar() or 0
        total_pages = max(1, (total_items + safe_page_size - 1) // safe_page_size)

        stmt = stmt.order_by(AuditLog.created_at.desc())
        offset = (safe_page - 1) * safe_page_size
        stmt = stmt.offset(offset).limit(safe_page_size)

        items = list(self.session.execute(stmt).scalars().all())

        return {
            "page": safe_page,
            "page_size": safe_page_size,
            "total_items": total_items,
            "total_pages": total_pages,
            "items": items,
        }

    def _apply_filters(
        self,
        stmt: Any,
        action: Optional[str] = None,
        username: Optional[str] = None,
        user_id: Optional[Union[uuid.UUID, str]] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Any:
        """Apply filters to an audit log query."""
        if action:
            stmt = stmt.where(AuditLog.action == action.strip())
        if username:
            stmt = stmt.where(AuditLog.username == username.strip())
        if user_id:
            uid = user_id if isinstance(user_id, uuid.UUID) else uuid.UUID(str(user_id))
            stmt = stmt.where(AuditLog.user_id == uid)
        if resource_type:
            stmt = stmt.where(AuditLog.resource_type == resource_type.strip())
        if resource_id:
            stmt = stmt.where(AuditLog.resource_id == resource_id.strip())
        if start_date is not None:
            stmt = stmt.where(AuditLog.created_at >= start_date)
        if end_date is not None:
            stmt = stmt.where(AuditLog.created_at <= end_date)
        return stmt
