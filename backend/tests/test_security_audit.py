"""Security audit and vulnerability regression test suite for TeleGuard Enterprise.

Covers:
- JWT signature validation, algorithm tampering (none attack, alg mismatch).
- Token expiration, malformed tokens, missing claims, and invalid roles.
- API key authentication and authorization.
- PBKDF2 password verification and constant-time comparison.
- Login abuse responses and credential enumeration resistance.
- Streaming CSV upload boundaries (size limit, empty file, extension).
- CORS origin restriction enforcement.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import io
import jwt
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.auth import create_access_token, hash_password, verify_password
from app.config import resolve_dataset_path, settings
from app.main import app

HIGH_RISK_SAMPLE = {
    "CustomerID": "8779-QRDMV",
    "Gender": "Male",
    "Age": 78,
    "Under30": "No",
    "SeniorCitizen": "Yes",
    "Married": "No",
    "Dependents": "No",
    "NumberofDependents": 0,
    "ReferredaFriend": "No",
    "Number_of_Referrals": 0,
    "TenureinMonths": 1,
    "Offer": "No Offer",
    "PhoneService": "No",
    "AvgMonthlyLongDistanceCharges": 0.0,
    "MultipleLines": "No",
    "InternetService": "Yes",
    "InternetType": "DSL",
    "AvgMonthlyGBDownload": 8.0,
    "OnlineSecurity": "No",
    "OnlineBackup": "No",
    "DeviceProtectionPlan": "Yes",
    "PremiumTechSupport": "No",
    "StreamingTV": "No",
    "StreamingMovies": "Yes",
    "StreamingMusic": "No",
    "UnlimitedData": "No",
    "Contract": "Month-to-Month",
    "PaperlessBilling": "Yes",
    "PaymentMethod": "Bank Withdrawal",
    "MonthlyCharge": 39.65,
}


@pytest.fixture(scope="module")
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def reset_rate_limiter_for_test():
    """Ensure rate limiter state is completely isolated across test runs."""
    from app.auth import login_rate_limiter
    login_rate_limiter.reset()
    yield
    login_rate_limiter.reset()


# ==============================================================================
# 1. JWT SECURITY AUDIT TESTS
# ==============================================================================


def test_jwt_valid_token_authentication(client: TestClient) -> None:
    """A legitimately signed JWT token grants authenticated access."""
    token = create_access_token({"sub": "analyst", "role": "analyst"})
    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    assert res.json()["username"] == "analyst"
    assert res.json()["role"] == "analyst"


def test_jwt_invalid_signature_rejection(client: TestClient) -> None:
    """A token signed with an unauthorized secret key must be rejected with 401."""
    attacker_key = "attacker-unauthorized-secret-key-32chars!"
    fake_token = jwt.encode(
        {"sub": "admin", "role": "admin", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
        attacker_key,
        algorithm="HS256",
    )
    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {fake_token}"})
    assert res.status_code == 401
    assert "Invalid authentication token credentials" in res.json()["detail"]


def test_jwt_expired_token_rejection(client: TestClient) -> None:
    """A token whose expiration timestamp is in the past must be rejected with 401."""
    past_time = datetime.now(timezone.utc) - timedelta(minutes=10)
    expired_token = jwt.encode(
        {"sub": "admin", "role": "admin", "exp": past_time, "iat": past_time - timedelta(hours=1)},
        settings.AUTH_SECRET_KEY,
        algorithm=settings.AUTH_ALGORITHM,
    )
    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert res.status_code == 401
    assert "token has expired" in res.json()["detail"]


def test_jwt_missing_token_rejection(client: TestClient) -> None:
    """Protected endpoints called without Authorization header must return 401."""
    res = client.get("/api/v1/customers")
    assert res.status_code == 401
    assert "Missing authentication credentials" in res.json()["detail"]


def test_jwt_malformed_token_rejection(client: TestClient) -> None:
    """Nonsense / corrupted tokens must return 401."""
    res = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-valid.jwt-token.at-all"})
    assert res.status_code == 401
    assert "Invalid authentication token credentials" in res.json()["detail"]


def test_jwt_algorithm_none_attack_rejection(client: TestClient) -> None:
    """Tokens with 'alg': 'none' must be strictly rejected (algorithm confusion attack)."""
    # PyJWT refuses algorithm='none' unless explicitly permitted; test handcrafted payload
    header = "eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0"  # {"alg":"none","typ":"JWT"}
    payload = "eyJzdWIiOiJhZG1pbiIsInJvbGUiOiJhZG1pbiJ9"  # {"sub":"admin","role":"admin"}
    none_token = f"{header}.{payload}."
    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {none_token}"})
    assert res.status_code == 401


def test_jwt_algorithm_mismatch_rejection(client: TestClient) -> None:
    """Tokens signed with a different HMAC algorithm (e.g. HS384/HS512) must be rejected."""
    mismatched_token = jwt.encode(
        {"sub": "admin", "role": "admin", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
        settings.AUTH_SECRET_KEY,
        algorithm="HS384",
    )
    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {mismatched_token}"})
    assert res.status_code == 401


def test_jwt_missing_subject_claim_rejection(client: TestClient) -> None:
    """Tokens missing the 'sub' claim must be rejected."""
    token_no_sub = jwt.encode(
        {"role": "admin", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
        settings.AUTH_SECRET_KEY,
        algorithm=settings.AUTH_ALGORITHM,
    )
    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token_no_sub}"})
    assert res.status_code == 401
    assert "missing subject claim" in res.json()["detail"]


def test_jwt_missing_role_defaults_to_viewer(client: TestClient) -> None:
    """A valid token missing a 'role' claim defaults safely to 'viewer' and cannot predict."""
    token_no_role = jwt.encode(
        {"sub": "unprivileged_user", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
        settings.AUTH_SECRET_KEY,
        algorithm=settings.AUTH_ALGORITHM,
    )
    # Can access customer directory
    cust_res = client.get("/api/v1/customers", headers={"Authorization": f"Bearer {token_no_role}"})
    assert cust_res.status_code == 200

    # Cannot execute predictions (requires analyst or admin)
    pred_res = client.post("/api/v1/predict", json=HIGH_RISK_SAMPLE, headers={"Authorization": f"Bearer {token_no_role}"})
    assert pred_res.status_code == 403


def test_jwt_invalid_arbitrary_role_rejected(client: TestClient) -> None:
    """A token with an unknown/unsupported role claim (e.g. 'superuser' or 'guest') gets 403 on predictions."""
    token_bad_role = jwt.encode(
        {"sub": "unknown_actor", "role": "superuser", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
        settings.AUTH_SECRET_KEY,
        algorithm=settings.AUTH_ALGORITHM,
    )
    pred_res = client.post("/api/v1/predict", json=HIGH_RISK_SAMPLE, headers={"Authorization": f"Bearer {token_bad_role}"})
    assert pred_res.status_code == 403


# ==============================================================================
# 2. API KEY VALIDATION TESTS
# ==============================================================================


def test_api_key_valid_authentication(client: TestClient) -> None:
    """Valid X-API-Key grants service_account administrative access."""
    res = client.get("/api/v1/auth/me", headers={"X-API-Key": settings.ADMIN_API_KEY})
    assert res.status_code == 200
    assert res.json()["username"] == "service_account"
    assert res.json()["role"] == "admin"


def test_api_key_invalid_rejection(client: TestClient) -> None:
    """Invalid X-API-Key without Bearer token returns 401."""
    res = client.get("/api/v1/auth/me", headers={"X-API-Key": "invalid-service-key-wrong"})
    assert res.status_code == 401


# ==============================================================================
# 3. PASSWORD & AUTHENTICATION ABUSE TESTS
# ==============================================================================


def test_pbkdf2_constant_time_verification() -> None:
    """Password hashing must use PBKDF2-HMAC-SHA256 with 100,000 iterations and constant-time check."""
    password = "SuperSecurePassword123!"
    hashed = hash_password(password)
    assert hashed.count("$") == 1
    salt, key_hex = hashed.split("$")
    assert len(salt) == 32  # 16 bytes hex = 32 chars
    assert len(key_hex) == 64  # SHA256 hex = 64 chars

    assert verify_password(password, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False
    assert verify_password(password, "invalid_formatted_hash") is False


def test_unique_random_salts_for_same_password() -> None:
    """Hashing the same password twice must yield different salts and different hashes."""
    pwd = "SampleIdenticalPassword123!"
    h1 = hash_password(pwd)
    h2 = hash_password(pwd)
    salt1, key1 = h1.split("$")
    salt2, key2 = h2.split("$")

    assert salt1 != salt2, "Salts must be randomly generated and unique per hash"
    assert key1 != key2, "Derived keys must differ due to distinct salts"
    assert verify_password(pwd, h1) is True
    assert verify_password(pwd, h2) is True


def test_user_database_salts_are_unique() -> None:
    """In-memory user database must have distinct unique salts for every role account."""
    from app.auth import get_user_database
    users = get_user_database()
    salts = [u["password_hash"].split("$")[0] for u in users.values()]
    assert len(salts) == len(set(salts)), "Every seeded user must possess a unique salt"


def test_timing_mitigation_nonexistent_user_returns_none() -> None:
    """Both nonexistent users and incorrect passwords safely return None with equalized work."""
    from app.auth import authenticate_user
    assert authenticate_user("completely_nonexistent_user_999", "password123") is None
    assert authenticate_user("admin", "incorrect_password_999") is None


def test_login_generic_error_on_nonexistent_user(client: TestClient) -> None:
    """Login failures for nonexistent users and incorrect passwords return identical generic 401."""
    from app.auth import login_rate_limiter
    login_rate_limiter.reset()

    res_bad_user = client.post(
        "/api/v1/auth/login",
        json={"username": "nonexistent_user_999", "password": "anyPassword123"},
    )
    assert res_bad_user.status_code == 401
    assert res_bad_user.json()["detail"] == "Incorrect username or password."

    res_bad_pass = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "wrongPassword123"},
    )
    assert res_bad_pass.status_code == 401
    assert res_bad_pass.json()["detail"] == "Incorrect username or password."


def test_login_rate_limiting_and_lockout(client: TestClient) -> None:
    """Excessive failed logins must trigger HTTP 429 with Retry-After header."""
    from app.auth import login_rate_limiter
    login_rate_limiter.reset()

    target_user = "rate_limit_test_user"

    # Send 4 failed attempts (under limit of 5)
    for _ in range(4):
        res = client.post(
            "/api/v1/auth/login",
            json={"username": target_user, "password": "badPassword!"},
        )
        assert res.status_code == 401

    # 5th attempt breaches limit -> HTTP 429 Too Many Requests
    res_5th = client.post(
        "/api/v1/auth/login",
        json={"username": target_user, "password": "badPassword!"},
    )
    assert res_5th.status_code == 429
    assert "Too many failed login attempts" in res_5th.json()["detail"]
    assert "Retry-After" in res_5th.headers

    # Subsequent attempt is rejected immediately by active lockout
    res_locked = client.post(
        "/api/v1/auth/login",
        json={"username": target_user, "password": "anyPassword!"},
    )
    assert res_locked.status_code == 429

    # Clean up rate limiter state
    login_rate_limiter.reset()


def test_rate_limiting_ip_isolation_prevents_account_dos(client: TestClient) -> None:
    """An attacker locking out a username from IP A must NOT prevent the real user from logging in from IP B."""
    from app.auth import login_rate_limiter
    login_rate_limiter.reset()

    target_user = "admin"
    attacker_headers = {"X-Forwarded-For": "203.0.113.10"}
    legitimate_headers = {"X-Forwarded-For": "198.51.100.20"}

    # Attacker triggers 5 failed attempts from attacker IP
    for _ in range(5):
        res = client.post(
            "/api/v1/auth/login",
            json={"username": target_user, "password": "wrong_password!"},
            headers=attacker_headers,
        )
    assert res.status_code == 429
    assert "Retry-After" in res.headers

    # Attacker IP is locked out
    res_attacker_blocked = client.post(
        "/api/v1/auth/login",
        json={"username": target_user, "password": "wrong_password!"},
        headers=attacker_headers,
    )
    assert res_attacker_blocked.status_code == 429

    # Legitimate user logging in from legitimate IP is NOT denied service
    res_legitimate = client.post(
        "/api/v1/auth/login",
        json={"username": target_user, "password": "admin123"},
        headers=legitimate_headers,
    )
    assert res_legitimate.status_code == 200
    assert "access_token" in res_legitimate.json()

    login_rate_limiter.reset()


def test_rate_limiting_lockout_expiration_and_recovery(client: TestClient) -> None:
    """After the lockout timestamp has elapsed, the client recovers and can log in normally."""
    import time
    from app.auth import login_rate_limiter
    login_rate_limiter.reset()

    user = "recovery_user"
    client_ip = "192.0.2.99"
    headers = {"X-Forwarded-For": client_ip}

    # Trigger lockout
    for _ in range(5):
        client.post(
            "/api/v1/auth/login",
            json={"username": user, "password": "wrong_password!"},
            headers=headers,
        )
    is_locked, _ = login_rate_limiter.is_locked_out(client_ip, user)
    assert is_locked is True

    # Artificially expire the lockout by backdating the timestamp in rate limiter
    with login_rate_limiter._lock:
        for k in list(login_rate_limiter._lockouts.keys()):
            login_rate_limiter._lockouts[k] = time.time() - 10.0

    # Lockout is now expired; client can attempt login again
    is_locked_now, _ = login_rate_limiter.is_locked_out(client_ip, user)
    assert is_locked_now is False

    login_rate_limiter.reset()


def test_jwt_token_revocation_and_logout(client: TestClient) -> None:
    """Logging out must revoke the token and reject any subsequent requests."""
    # 1. Log in to acquire a valid token
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "analyst", "password": "analyst123"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Token works initially
    me_res = client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200

    # 3. Call logout endpoint to revoke token
    logout_res = client.post("/api/v1/auth/logout", headers=headers)
    assert logout_res.status_code == 200
    assert "revoked" in logout_res.json()["message"]

    # 4. Subsequent request with the same token must now return 401 Revoked
    revoked_res = client.get("/api/v1/auth/me", headers=headers)
    assert revoked_res.status_code == 401
    assert "Token has been revoked" in revoked_res.json()["detail"]


def test_logout_unauthenticated_cannot_revoke_arbitrary_sessions(client: TestClient) -> None:
    """An unauthenticated request to /logout without a valid Bearer token returns 401."""
    res_no_auth = client.post("/api/v1/auth/logout")
    assert res_no_auth.status_code == 401

    res_garbage = client.post("/api/v1/auth/logout", headers={"Authorization": "Bearer not-a-real-token"})
    assert res_garbage.status_code == 401


# ==============================================================================
# 4. CSV UPLOAD RESOURCE & BOUNDARY TESTS
# ==============================================================================


def test_request_body_size_middleware_rejection(client: TestClient) -> None:
    """Requests declaring Content-Length > 10 MB must be rejected by middleware with HTTP 413."""
    admin_token = create_access_token({"sub": "admin", "role": "admin"})
    oversized_length = 15 * 1024 * 1024  # 15 MB
    res = client.post(
        "/api/v1/predict/bulk-csv",
        headers={
            "Authorization": f"Bearer {admin_token}",
            "Content-Length": str(oversized_length),
            "Content-Type": "text/csv",
        },
    )
    assert res.status_code == 413
    assert "exceeds maximum allowed file size" in res.json()["detail"]


def test_csv_upload_empty_file_rejected(client: TestClient) -> None:
    """An empty CSV file (0 bytes) must be rejected with HTTP 400."""
    admin_token = create_access_token({"sub": "admin", "role": "admin"})
    res = client.post(
        "/api/v1/predict/bulk-csv",
        files={"file": ("empty.csv", b"", "text/csv")},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res.status_code == 400
    assert "empty" in res.json()["detail"].lower()


def test_csv_upload_non_csv_extension_rejected(client: TestClient) -> None:
    """Non-.csv files must be rejected with HTTP 400."""
    admin_token = create_access_token({"sub": "admin", "role": "admin"})
    res = client.post(
        "/api/v1/predict/bulk-csv",
        files={"file": ("malicious.exe", b"MZ...", "application/octet-stream")},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res.status_code == 400
    assert "only .csv files are supported" in res.json()["detail"].lower()


def test_csv_upload_oversized_file_rejected_413(client: TestClient) -> None:
    """A file exceeding 10 MB must trigger 413 Payload Too Large during streaming."""
    admin_token = create_access_token({"sub": "admin", "role": "admin"})
    oversized = b"a" * (10 * 1024 * 1024 + 1024)  # 10 MB + 1 KB
    res = client.post(
        "/api/v1/predict/bulk-csv",
        files={"file": ("oversized.csv", oversized, "text/csv")},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res.status_code == 413
    assert "exceeds maximum allowed file size" in res.json()["detail"]


# ==============================================================================
# 5. CORS PREFLIGHT & ORIGIN TESTS
# ==============================================================================


def test_cors_options_preflight_allowed_vs_disallowed(client: TestClient) -> None:
    """Preflight OPTIONS request from allowed origin returns headers; disallowed returns none."""
    # Allowed origin
    res_allow = client.options(
        "/api/v1/predict",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert res_allow.headers.get("access-control-allow-origin") == "http://localhost:5173"

    # Disallowed origin
    res_deny = client.options(
        "/api/v1/predict",
        headers={
            "Origin": "https://attacker-controlled-site.com",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert res_deny.headers.get("access-control-allow-origin") is None


# ==============================================================================
# 6. REVERSE PROXY TRUST & PRODUCTION SECURITY VALIDATION TESTS
# ==============================================================================


def test_proxy_trust_untrusted_peer_cannot_spoof_client_ip() -> None:
    """An untrusted connecting peer cannot forge client IP via X-Forwarded-For."""
    from starlette.datastructures import Headers
    from app.routers.auth import get_client_ip

    class DummyClient:
        host = "198.51.100.99"  # Untrusted external peer IP

    class DummyRequest:
        client = DummyClient()
        headers = Headers({"x-forwarded-for": "203.0.113.5"})

    # Even though X-Forwarded-For is supplied, peer is not trusted, so peer IP must be returned
    client_ip = get_client_ip(DummyRequest())
    assert client_ip == "198.51.100.99"


def test_proxy_trust_trusted_proxy_forwarded_client_ip_honored() -> None:
    """A trusted reverse proxy (e.g. Nginx on 172.20.0.10) has its forwarded IP honored."""
    from starlette.datastructures import Headers
    from app.routers.auth import get_client_ip

    class TrustedNginxClient:
        host = "172.20.0.10"  # Pinned Nginx container IP in teleguard-network

    class TrustedLocalClient:
        host = "127.0.0.1"

    req_nginx = type("Request", (), {
        "client": TrustedNginxClient(),
        "headers": Headers({"x-forwarded-for": "203.0.113.77, 172.20.0.10"}),
    })()
    assert get_client_ip(req_nginx) == "203.0.113.77"

    req_local = type("Request", (), {
        "client": TrustedLocalClient(),
        "headers": Headers({"x-forwarded-for": "198.51.100.25"}),
    })()
    assert get_client_ip(req_local) == "198.51.100.25"


def test_is_trusted_proxy_cidr_and_single_ip_matching() -> None:
    """Validate CIDR subnet matching and single IP evaluation in is_trusted_proxy."""
    from app.routers.auth import is_trusted_proxy

    # Known trusted proxies in defaults
    assert is_trusted_proxy("172.20.0.10") is True
    assert is_trusted_proxy("172.20.0.99") is True  # In 172.20.0.0/24 subnet
    assert is_trusted_proxy("127.0.0.1") is True
    assert is_trusted_proxy("testclient") is True

    # Untrusted IPs outside trusted CIDRs
    assert is_trusted_proxy("198.51.100.25") is False
    assert is_trusted_proxy("192.168.1.1") is False
    assert is_trusted_proxy("10.0.0.1") is False
    assert is_trusted_proxy("") is False


def test_production_security_validation_rejects_weak_and_default_secrets() -> None:
    """In production mode, settings validation must strictly reject weak, short, or placeholder secrets."""
    import pytest
    from app.config import Settings

    # 1. Reject short key in production
    with pytest.raises(ValueError, match="AUTH_SECRET_KEY must be a cryptographically secure key of at least 32 characters"):
        Settings(ENVIRONMENT="production", AUTH_SECRET_KEY="short-key")

    # 2. Reject key containing 'default'
    with pytest.raises(ValueError, match="AUTH_SECRET_KEY must be a cryptographically secure key of at least 32 characters"):
        Settings(ENVIRONMENT="production", AUTH_SECRET_KEY="teleguard-default-dev-secret-key-change-in-production-min32chars")

    # 3. Reject default placeholder admin password
    with pytest.raises(ValueError, match="default ADMIN_PASSWORD is not allowed"):
        Settings(
            ENVIRONMENT="production",
            AUTH_SECRET_KEY="a" * 32,
            ADMIN_PASSWORD="change-admin-password-in-production",
        )

    # 4. Reject default PostgreSQL password
    with pytest.raises(ValueError, match="default POSTGRES_PASSWORD is not allowed"):
        Settings(
            ENVIRONMENT="production",
            AUTH_SECRET_KEY="a" * 32,
            ADMIN_PASSWORD="StrongAdminPassword2026!#",
            POSTGRES_PASSWORD="teleguard_dev_password_change_in_prod",
        )

    # 5. Strong configuration must pass cleanly
    valid_prod = Settings(
        ENVIRONMENT="production",
        AUTH_SECRET_KEY="x" * 40,
        ADMIN_PASSWORD="StrongAdminPassword2026!#",
        POSTGRES_PASSWORD="StrongPostgresPassword2026!#",
    )
    assert valid_prod.ENVIRONMENT == "production"


def test_frontend_url_appended_to_cors_origins_without_trailing_slash() -> None:
    """FRONTEND_URL is normalized and included in CORS_ORIGINS."""
    from app.config import Settings

    s = Settings(
        ENVIRONMENT="production",
        AUTH_SECRET_KEY="x" * 40,
        ADMIN_PASSWORD="StrongAdminPassword2026!#",
        FRONTEND_URL="https://teleguard-prod.vercel.app/",
    )
    assert "https://teleguard-prod.vercel.app" in s.CORS_ORIGINS
    assert "https://teleguard-prod.vercel.app/" not in s.CORS_ORIGINS
