"""Tests for persistent audit logging integration, security scrubbing, transaction behavior,
and edge-case review findings (tie-breaking, fallback, prediction import idempotency).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import io
from typing import Any, Dict, Generator
from unittest.mock import MagicMock, patch
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth import create_access_token, hash_password, login_rate_limiter
from app.config import settings
from app.database.base import Base
from app.database.session import get_db, get_optional_db, reset_engine
from app.main import app
from app.models.audit_log import AuditLog
from app.models.customer import Customer, CustomerPrediction
from app.models.user import Role, User
from app.repositories.audit_repository import (
    AuditRepository,
    sanitize_audit_details,
)
from app.repositories.customer_repository import CustomerRepository
from app.repositories.prediction_repository import PredictionRepository
from app.services.import_service import CSVImportService


@pytest.fixture(scope="module")
def client() -> Generator[TestClient, None, None]:
    """Module-scoped TestClient that runs within the FastAPI lifespan context."""
    with TestClient(app) as c:
        yield c


def _create_sample_customer_dict(customer_id: str = "TEST-001", **kwargs) -> dict:
    base = {
        "customer_id": customer_id,
        "gender": "Female",
        "age": 35,
        "under_30": "No",
        "senior_citizen": "No",
        "married": "Yes",
        "dependents": "No",
        "number_of_dependents": 0,
        "referred_a_friend": "No",
        "number_of_referrals": 0,
        "country": "United States",
        "state": "California",
        "city": "San Francisco",
        "zip_code": "94105",
        "latitude": 37.789,
        "longitude": -122.401,
        "population": 50000,
        "quarter": "Q3",
        "tenure_months": 12,
        "offer": "No Offer",
        "phone_service": "Yes",
        "avg_monthly_long_distance_charges": 15.5,
        "multiple_lines": "No",
        "internet_service": "Yes",
        "internet_type": "Fiber Optic",
        "avg_monthly_gb_download": 25.0,
        "online_security": "Yes",
        "online_backup": "No",
        "device_protection_plan": "No",
        "premium_tech_support": "Yes",
        "streaming_tv": "No",
        "streaming_movies": "No",
        "streaming_music": "No",
        "unlimited_data": "Yes",
        "contract": "Month-to-Month",
        "paperless_billing": "Yes",
        "payment_method": "Credit Card",
        "monthly_charge": 75.50,
        "total_charges": 906.00,
        "total_refunds": 0.0,
        "total_extra_data_charges": 0.0,
        "total_long_distance_charges": 186.0,
        "total_revenue": 1092.00,
        "satisfaction_score": 4,
        "customer_status": "Stayed",
        "churn_label": "No",
        "churn_score": 25,
        "cltv": 4500,
        "churn_category": None,
        "churn_reason": None,
    }
    base.update(kwargs)
    return base


def _seed_test_user(session: Session, username: str = "audit_user", role_name: str = "analyst", password: str = "AuditPass123!") -> User:
    """Seed a role and user with verified credentials."""
    from app.repositories.user_repository import UserRepository
    user_repo = UserRepository(session)
    existing = user_repo.get_by_username(username)
    if existing:
        return existing
    p_hash = hash_password(password)
    return user_repo.create_user(
        username=username,
        password_hash=p_hash,
        email=f"{username}@teleguard.test",
        role_names=[role_name],
    )


def _auth_headers_for(username: str, role: str = "analyst") -> dict[str, str]:
    token = create_access_token(data={"sub": username, "role": role})
    return {"Authorization": f"Bearer {token}"}


def _seed_customer(session: Session, customer_id: str) -> Customer:
    repo = CustomerRepository(session)
    data = _create_sample_customer_dict(customer_id)
    return repo.create(data)


# ---------------------------------------------------------------------------
# 1. Login Audit Tests (Success, Failure, Lockout)
# ---------------------------------------------------------------------------

def test_audit_logging_successful_and_failed_login(client: TestClient, db_session: Session):
    """Verify that successful and failed logins persist appropriate audit records without credentials."""
    _seed_test_user(db_session, "login_auditee", "analyst", "SecurePass123!")

    # 1. Failed login with bad password
    bad_resp = client.post(
        "/api/v1/auth/login",
        json={"username": "login_auditee", "password": "WrongPassword!"},
    )
    assert bad_resp.status_code == 401

    # Check audit log for failure
    db_session.expire_all()
    audit_repo = AuditRepository(db_session)
    fail_logs = audit_repo.list_logs(action="login_failed", username="login_auditee")
    assert fail_logs["total_items"] >= 1
    fail_log = fail_logs["items"][0]
    assert fail_log.action == "login_failed"
    assert fail_log.username == "login_auditee"
    assert fail_log.details.get("success") is False
    assert fail_log.details.get("reason") == "invalid_credentials"
    # Ensure password is NOT stored anywhere in details
    assert "password" not in str(fail_log.details).lower()
    assert "wrongpassword" not in str(fail_log.details).lower()

    # 2. Successful login
    ok_resp = client.post(
        "/api/v1/auth/login",
        json={"username": "login_auditee", "password": "SecurePass123!"},
    )
    assert ok_resp.status_code == 200

    # Check audit log for success
    db_session.expire_all()
    succ_logs = audit_repo.list_logs(action="login_success", username="login_auditee")
    assert succ_logs["total_items"] >= 1
    succ_log = succ_logs["items"][0]
    assert succ_log.action == "login_success"
    assert succ_log.username == "login_auditee"
    assert succ_log.details.get("success") is True
    assert succ_log.details.get("role") == "analyst"
    assert "password" not in str(succ_log.details).lower()


def test_audit_logging_login_rate_limit_lockout(client: TestClient, db_session: Session):
    """Verify that rate limiter lockouts trigger a login_lockout audit log."""
    _seed_test_user(db_session, "lockout_target", "viewer", "ValidPass123!")

    # Force record multiple failures to trigger lockout
    ip = "192.168.1.100"
    for _ in range(6):
        login_rate_limiter.record_failure(ip, "lockout_target")

    # Next attempt should return 429
    resp = client.post(
        "/api/v1/auth/login",
        json={"username": "lockout_target", "password": "ValidPass123!"},
        headers={"X-Forwarded-For": ip},
    )
    assert resp.status_code == 429

    db_session.expire_all()
    audit_repo = AuditRepository(db_session)
    lock_logs = audit_repo.list_logs(action="login_lockout", username="lockout_target")
    assert lock_logs["total_items"] >= 1
    lock_log = lock_logs["items"][0]
    assert lock_log.action == "login_lockout"
    assert lock_log.details.get("reason") == "rate_limit_exceeded"
    assert "retry_after" in lock_log.details

    # Clean up rate limiter state
    login_rate_limiter.record_success(ip, "lockout_target")


# ---------------------------------------------------------------------------
# 2. Logout & Revocation Audit Tests
# ---------------------------------------------------------------------------

def test_audit_logging_logout_and_revocation(client: TestClient, db_session: Session):
    """Verify that user logout creates an audit record recording session revocation."""
    _seed_test_user(db_session, "logout_user", "analyst", "Secret123!")
    headers = _auth_headers_for("logout_user", "analyst")

    resp = client.post("/api/v1/auth/logout", headers=headers)
    assert resp.status_code == 200

    db_session.expire_all()
    audit_repo = AuditRepository(db_session)
    logs = audit_repo.list_logs(action="logout", username="logout_user")
    assert logs["total_items"] >= 1
    log = logs["items"][0]
    assert log.action == "logout"
    assert log.username == "logout_user"
    assert log.details.get("revoked") is True
    # Ensure raw bearer token string is not leaked in audit details
    assert "bearer" not in str(log.details).lower()


# ---------------------------------------------------------------------------
# 3. Prediction & Customer Detail Access Audit Tests
# ---------------------------------------------------------------------------

def test_audit_logging_predictions_and_reports(client: TestClient, db_session: Session):
    """Verify that predictions, report generation, and batch predictions create audit logs."""
    _seed_test_user(db_session, "pred_analyst", "analyst")
    _seed_customer(db_session, "AUDIT-CUST-1")
    headers = _auth_headers_for("pred_analyst", "analyst")

    payload = {
        "CustomerID": "AUDIT-CUST-1",
        "Gender": "Female",
        "Age": 35,
        "Under30": "No",
        "SeniorCitizen": "No",
        "Married": "Yes",
        "Dependents": "No",
        "NumberofDependents": 0,
        "ReferredaFriend": "No",
        "Number_of_Referrals": 0,
        "TenureinMonths": 24,
        "Offer": "No Offer",
        "PhoneService": "Yes",
        "AvgMonthlyLongDistanceCharges": 10.0,
        "MultipleLines": "No",
        "InternetService": "Yes",
        "InternetType": "Fiber Optic",
        "AvgMonthlyGBDownload": 25.0,
        "OnlineSecurity": "Yes",
        "OnlineBackup": "Yes",
        "DeviceProtectionPlan": "No",
        "PremiumTechSupport": "No",
        "StreamingTV": "Yes",
        "StreamingMovies": "Yes",
        "StreamingMusic": "No",
        "UnlimitedData": "Yes",
        "Contract": "Month-to-Month",
        "PaperlessBilling": "Yes",
        "PaymentMethod": "Credit Card",
        "MonthlyCharge": 85.0,
    }

    # 1. Single prediction
    resp = client.post("/api/v1/predict", json=payload, headers=headers)
    assert resp.status_code == 200

    # 2. Report generation
    resp_report = client.post("/api/v1/predict/report", json={"customer": payload}, headers=headers)
    assert resp_report.status_code == 200

    # 3. Bulk JSON prediction
    resp_bulk = client.post("/api/v1/predict/bulk", json={"customers": [payload]}, headers=headers)
    assert resp_bulk.status_code == 200

    db_session.expire_all()
    audit_repo = AuditRepository(db_session)

    # Verify single prediction audit
    p_logs = audit_repo.list_logs(action="predict_individual", username="pred_analyst")
    assert p_logs["total_items"] >= 1
    assert p_logs["items"][0].resource_id == "AUDIT-CUST-1"

    # Verify report audit
    r_logs = audit_repo.list_logs(action="generate_report", username="pred_analyst")
    assert r_logs["total_items"] >= 1

    # Verify bulk JSON audit
    b_logs = audit_repo.list_logs(action="predict_bulk_json", username="pred_analyst")
    assert b_logs["total_items"] >= 1


def test_audit_logging_customer_detail_access(client: TestClient, db_session: Session):
    """Verify that viewing customer details logs an audit event, but 404 does not."""
    _seed_test_user(db_session, "reader_user", "viewer")
    _seed_customer(db_session, "DETAIL-CUST-1")
    headers = _auth_headers_for("reader_user", "viewer")

    # 1. Successful access
    resp = client.get("/api/v1/customers/DETAIL-CUST-1", headers=headers)
    assert resp.status_code == 200

    db_session.expire_all()
    audit_repo = AuditRepository(db_session)
    logs = audit_repo.list_logs(action="customer_detail_access", resource_id="DETAIL-CUST-1")
    assert logs["total_items"] >= 1
    assert logs["items"][0].username == "reader_user"

    # 2. Not found access (404)
    resp_404 = client.get("/api/v1/customers/NON-EXISTENT-XYZ", headers=headers)
    assert resp_404.status_code == 404

    # Confirm no audit success event was logged for non-existent customer
    logs_404 = audit_repo.list_logs(action="customer_detail_access", resource_id="NON-EXISTENT-XYZ")
    assert logs_404["total_items"] == 0


# ---------------------------------------------------------------------------
# 4. Sensitive Data Scrubbing Tests
# ---------------------------------------------------------------------------

def test_audit_recursive_sensitive_data_scrubbing():
    """Verify that sanitize_audit_details recursively scrubs passwords, tokens, JWTs, and keys."""
    raw_payload = {
        "user": {
            "name": "alice",
            "password": "SuperSecretPassword123!",
            "password_hash": "pbkdf2:sha256:600000$randomsalt$hashvalue",
            "api_key": "sec_live_998877665544",
            "nested": {
                "jwt": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgN",
                "client_secret": "my_client_secret_value",
                "auth_header": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.xyz",
                "credit_card": "4111-2222-3333-4444",
                "cvv": "123",
            },
        },
        "items_list": [
            "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.token1",
            "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.token2_without_bearer_prefix",
            {"internal_password": "nested_list_password"},
            ["deeply_nested_list", "Bearer eyJxyz12345678901234567890"],
        ],
        "safe_data": {
            "model_name": "XGBoost",
            "churn_probability": 0.45,
            "risk_category": "Medium Risk",
        },
    }

    sanitized = sanitize_audit_details(raw_payload)

    # Verify keys scrubbed
    assert sanitized["user"]["password"] == "[REDACTED]"
    assert sanitized["user"]["password_hash"] == "[REDACTED]"
    assert sanitized["user"]["api_key"] == "[REDACTED]"
    assert sanitized["user"]["nested"]["jwt"] == "[REDACTED]"
    assert sanitized["user"]["nested"]["client_secret"] == "[REDACTED]"
    assert sanitized["user"]["nested"]["auth_header"] == "[REDACTED]"
    assert sanitized["user"]["nested"]["credit_card"] == "[REDACTED]"
    assert sanitized["user"]["nested"]["cvv"] == "[REDACTED]"

    # Verify nested list elements scrubbed
    assert sanitized["items_list"][0] == "[REDACTED_TOKEN]"
    assert sanitized["items_list"][1] == "[REDACTED_JWT]"
    assert sanitized["items_list"][2]["internal_password"] == "[REDACTED]"
    assert sanitized["items_list"][3][0] == "deeply_nested_list"
    assert sanitized["items_list"][3][1] == "[REDACTED_TOKEN]"

    # Verify safe fields remain intact
    assert sanitized["safe_data"]["model_name"] == "XGBoost"
    assert sanitized["safe_data"]["churn_probability"] == 0.45
    assert sanitized["safe_data"]["risk_category"] == "Medium Risk"


# ---------------------------------------------------------------------------
# 5. User Deletion and Audit Record Retention Test
# ---------------------------------------------------------------------------

def test_audit_record_retention_on_user_deletion(db_session: Session):
    """Verify that deleting a user sets audit_logs.user_id to NULL but retains the audit record and username snapshot."""
    user = _seed_test_user(db_session, "ephemeral_user", "analyst")
    user_id = user.id

    audit_repo = AuditRepository(db_session)
    log = audit_repo.log_event(
        action="test_action",
        ip_address="127.0.0.1",
        user_id=user_id,
        username=user.username,
        resource_type="test",
        details={"info": "pre-deletion"},
    )
    db_session.commit()
    log_id = log.id

    # Verify user_id is set
    persisted_log = audit_repo.session.get(AuditLog, log_id)
    assert persisted_log.user_id == user_id
    assert persisted_log.username == "ephemeral_user"

    # Delete user
    db_session.delete(user)
    db_session.commit()

    # Re-fetch audit log: it MUST still exist, user_id MUST be None (SET NULL), username snapshot preserved
    db_session.expire_all()
    retained_log = db_session.get(AuditLog, log_id)
    assert retained_log is not None
    assert retained_log.user_id is None
    assert retained_log.username == "ephemeral_user"
    assert retained_log.details.get("info") == "pre-deletion"


# ---------------------------------------------------------------------------
# 6. Audit Transaction Behavior & Write Failure Safety
# ---------------------------------------------------------------------------

def test_audit_write_failure_does_not_break_business_operation(client: TestClient, db_session: Session):
    """Verify that if AuditRepository throws an exception, the API endpoint handles it gracefully without leaking DB errors."""
    _seed_test_user(db_session, "safe_user", "viewer", "SafePass123!")
    headers = _auth_headers_for("safe_user", "viewer")
    _seed_customer(db_session, "SAFE-CUST-1")

    # Patch log_customer_change to simulate a database failure during audit logging
    with patch.object(AuditRepository, "log_customer_change", side_effect=RuntimeError("Simulated audit write failure")):
        resp = client.get("/api/v1/customers/SAFE-CUST-1", headers=headers)
        # Business operation should still succeed (200) rather than raising 500
        assert resp.status_code == 200
        assert resp.json()["customer_id"] == "SAFE-CUST-1"


# ---------------------------------------------------------------------------
# 7. Database Query Failure and DataFrame Fallback Test
# ---------------------------------------------------------------------------

def test_database_query_failure_activates_dataframe_fallback(client: TestClient, db_session: Session):
    """Verify that when a database query fails after session creation, endpoints fall back cleanly to DataFrame analytics."""
    headers = _auth_headers_for("test_analyst", "analyst")

    # Simulate query failure inside CustomerRepository.list_enriched_customers
    with patch.object(CustomerRepository, "list_enriched_customers", side_effect=RuntimeError("Simulated DB query error")):
        resp = client.get("/api/v1/customers", headers=headers)
        # Fallback to DataFrame analytics returns 200 with dataset customers
        assert resp.status_code == 200
        data = resp.json()
        assert "items" in data
        assert data["total_items"] > 0
        assert len(data["items"]) > 0


# ---------------------------------------------------------------------------
# 8. Deterministic Tie-Breaking for Identical Timestamps
# ---------------------------------------------------------------------------

def test_latest_prediction_timestamp_tie_breaking(db_session: Session):
    """Verify that when two predictions have identical timestamps, list_enriched_customers returns exactly one row deterministically."""
    cust_repo = CustomerRepository(db_session)
    pred_repo = PredictionRepository(db_session)

    # Seed one customer
    _seed_customer(db_session, "TIE-CUST-1")

    same_time = datetime(2026, 11, 28, 12, 0, 0, tzinfo=timezone.utc)
    id_older = uuid.UUID("a0000000-0000-0000-0000-000000000001")
    id_newer = uuid.UUID("b0000000-0000-0000-0000-000000000002")

    # Insert two predictions with identical timestamps but different IDs and probabilities
    pred_repo.save_prediction(
        customer_id="TIE-CUST-1",
        churn_probability=0.25,
        predicted_churn=0,
        risk_category="Low Risk",
        retention_recommendations="Action A",
        prediction_id=id_older,
        predicted_at=same_time,
    )
    pred_repo.save_prediction(
        customer_id="TIE-CUST-1",
        churn_probability=0.75,
        predicted_churn=1,
        risk_category="High Risk",
        retention_recommendations="Action B",
        prediction_id=id_newer,
        predicted_at=same_time,
    )
    db_session.commit()

    # Query enriched customers for TIE-CUST-1
    result = cust_repo.list_enriched_customers(page=1, page_size=20, search="TIE-CUST-1")
    assert result["total_items"] == 1
    assert len(result["items"]) == 1

    matched = result["items"][0]
    assert matched["customer_id"] == "TIE-CUST-1"
    # Secondary order by id desc should pick id_newer (0.75)
    assert matched["churn_probability"] == 0.75
    assert matched["risk_category"] == "High Risk"


# ---------------------------------------------------------------------------
# 9. Prediction CSV Import Idempotency Preserves History
# ---------------------------------------------------------------------------

def test_prediction_csv_import_idempotency_preserves_history(db_session: Session):
    """Verify that re-running import_predictions_csv is idempotent and does not delete genuine prediction history."""
    import_svc = CSVImportService(db_session)
    cust_repo = CustomerRepository(db_session)
    pred_repo = PredictionRepository(db_session)

    # 1. Seed customer
    _seed_customer(db_session, "IDEM-CUST-1")

    # 2. Seed genuine runtime history (inference split)
    pred_repo.save_prediction(
        customer_id="IDEM-CUST-1",
        churn_probability=0.33,
        predicted_churn=0,
        risk_category="Medium Risk",
        retention_recommendations="Live runtime action",
        data_split="inference",
        predicted_at=datetime(2026, 11, 20, 10, 0, 0, tzinfo=timezone.utc),
    )
    db_session.commit()

    # 3. Import baseline predictions CSV
    csv_content = """CustomerID,DataSplit,Churn_Probability,Predicted_Churn,Risk_Category,Retention_Recommendation
IDEM-CUST-1,train,0.88,1,High Risk,Baseline action
"""
    first_run = import_svc.import_predictions_csv(io.StringIO(csv_content), idempotent=True)
    assert first_run["inserted"] == 1
    assert first_run["skipped"] == 0

    # 4. Re-import the exact same CSV
    second_run = import_svc.import_predictions_csv(io.StringIO(csv_content), idempotent=True)
    assert second_run["inserted"] == 0
    assert second_run["skipped"] == 1

    # 5. Verify total history count is 2 (the genuine runtime history + the single imported baseline row)
    history = pred_repo.get_history_by_customer_id("IDEM-CUST-1")
    assert len(history) == 2
    splits = {p.data_split for p in history}
    assert splits == {"inference", "train"}
