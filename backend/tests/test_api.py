"""Comprehensive integration tests for all FastAPI endpoints and ML pipeline."""

from __future__ import annotations

import io
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.auth import create_access_token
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

LOW_RISK_SAMPLE = {
    "CustomerID": "TEST-LOW-001",
    "Gender": "Female",
    "Age": 42,
    "Under30": "No",
    "SeniorCitizen": "No",
    "Married": "Yes",
    "Dependents": "Yes",
    "NumberofDependents": 2,
    "ReferredaFriend": "Yes",
    "Number_of_Referrals": 5,
    "TenureinMonths": 65,
    "Offer": "Offer A",
    "PhoneService": "Yes",
    "AvgMonthlyLongDistanceCharges": 22.5,
    "MultipleLines": "Yes",
    "InternetService": "Yes",
    "InternetType": "DSL",
    "AvgMonthlyGBDownload": 15.0,
    "OnlineSecurity": "Yes",
    "OnlineBackup": "Yes",
    "DeviceProtectionPlan": "Yes",
    "PremiumTechSupport": "Yes",
    "StreamingTV": "No",
    "StreamingMovies": "No",
    "StreamingMusic": "No",
    "UnlimitedData": "Yes",
    "Contract": "Two Year",
    "PaperlessBilling": "No",
    "PaymentMethod": "Credit Card",
    "MonthlyCharge": 55.0,
}


@pytest.fixture(scope="module")
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def admin_headers() -> dict[str, str]:
    token = create_access_token({"sub": "admin", "role": "admin"})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def analyst_headers() -> dict[str, str]:
    token = create_access_token({"sub": "analyst", "role": "analyst"})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="module")
def viewer_headers() -> dict[str, str]:
    token = create_access_token({"sub": "viewer", "role": "viewer"})
    return {"Authorization": f"Bearer {token}"}


def test_root_and_swagger_docs(client: TestClient) -> None:
    root_res = client.get("/")
    assert root_res.status_code == 200
    assert root_res.json()["swagger_ui"] == "/docs"

    docs_res = client.get("/docs")
    assert docs_res.status_code == 200
    assert "Swagger UI" in docs_res.text

    openapi_res = client.get("/openapi.json")
    assert openapi_res.status_code == 200
    assert "/api/v1/predict" in openapi_res.json()["paths"]


def test_health_endpoint(client: TestClient) -> None:
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "healthy"
    assert body["model_loaded"] is True
    assert body["dataset_loaded"] is True
    assert body["threshold"] == 0.6
    assert body["total_dataset_customers"] == 7043


def test_auth_login_endpoints_and_token_exchange(client: TestClient) -> None:
    # 1. Successful JSON login
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "admin123"},
    )
    assert login_res.status_code == 200
    login_data = login_res.json()
    assert "access_token" in login_data
    assert login_data["token_type"] == "bearer"
    assert login_data["user"]["username"] == "admin"
    assert login_data["user"]["role"] == "admin"

    # 2. Failed JSON login with invalid password
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "wrongpassword"},
    )
    assert bad_login.status_code == 401

    # 3. OAuth2 form password token endpoint
    form_res = client.post(
        "/api/v1/auth/token",
        data={"username": "analyst", "password": "analyst123"},
    )
    assert form_res.status_code == 200
    assert "access_token" in form_res.json()

    # 4. /me endpoint with Bearer token
    token = login_data["access_token"]
    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["username"] == "admin"

    # 5. /me endpoint with API Key
    api_key_res = client.get("/api/v1/auth/me", headers={"X-API-Key": settings.ADMIN_API_KEY})
    assert api_key_res.status_code == 200
    assert api_key_res.json()["role"] == "admin"


def test_unauthenticated_requests_return_401(client: TestClient) -> None:
    # Customers endpoint requires auth
    res_cust = client.get("/api/v1/customers")
    assert res_cust.status_code == 401

    # Dashboard summary requires auth
    res_dash = client.get("/api/v1/dashboard/summary")
    assert res_dash.status_code == 401

    # Prediction endpoints require auth
    res_pred = client.post("/api/v1/predict", json=HIGH_RISK_SAMPLE)
    assert res_pred.status_code == 401

    res_report = client.post("/api/v1/predict/report", json={"customer": HIGH_RISK_SAMPLE})
    assert res_report.status_code == 401

    res_bulk = client.post("/api/v1/predict/bulk", json={"customers": [HIGH_RISK_SAMPLE]})
    assert res_bulk.status_code == 401


def test_authorization_role_restrictions_return_403(
    client: TestClient, viewer_headers: dict[str, str], analyst_headers: dict[str, str]
) -> None:
    # Viewer can read customers and dashboard
    cust_res = client.get("/api/v1/customers", headers=viewer_headers)
    assert cust_res.status_code == 200

    dash_res = client.get("/api/v1/dashboard/summary", headers=viewer_headers)
    assert dash_res.status_code == 200

    # Viewer CANNOT run predictions or reports (requires analyst or admin)
    pred_res = client.post("/api/v1/predict", json=HIGH_RISK_SAMPLE, headers=viewer_headers)
    assert pred_res.status_code == 403
    assert "lacks required permissions" in pred_res.json()["detail"]

    report_res = client.post(
        "/api/v1/predict/report", json={"customer": HIGH_RISK_SAMPLE}, headers=viewer_headers
    )
    assert report_res.status_code == 403

    bulk_res = client.post(
        "/api/v1/predict/bulk", json={"customers": [HIGH_RISK_SAMPLE]}, headers=viewer_headers
    )
    assert bulk_res.status_code == 403

    # Analyst CAN run predictions
    analyst_pred = client.post("/api/v1/predict", json=HIGH_RISK_SAMPLE, headers=analyst_headers)
    assert analyst_pred.status_code == 200


def test_cors_allowed_and_disallowed_origins(client: TestClient) -> None:
    # Allowed origin: frontend dev server
    res_allowed = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert res_allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"

    # Disallowed origin
    res_disallowed = client.options(
        "/api/v1/health",
        headers={
            "Origin": "https://malicious-telecom-phishing.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert res_disallowed.headers.get("access-control-allow-origin") is None


def test_csv_upload_chunked_size_limit_rejection_413(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    # 11MB file exceeds default 10MB limit
    oversized_data = b"x" * (11 * 1024 * 1024)
    res = client.post(
        "/api/v1/predict/bulk-csv",
        files={"file": ("large_attack.csv", oversized_data, "text/csv")},
        headers=admin_headers,
    )
    assert res.status_code == 413
    assert "exceeds maximum allowed file size" in res.json()["detail"]


def test_csv_upload_boundary_size_file_success(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    # Valid CSV well under the 10MB limit succeeds
    raw_df = pd.read_csv(resolve_dataset_path()).head(3)
    buf = io.StringIO()
    raw_df.to_csv(buf, index=False)

    res = client.post(
        "/api/v1/predict/bulk-csv",
        files={"file": ("small_valid.csv", buf.getvalue(), "text/csv")},
        headers=admin_headers,
    )
    assert res.status_code == 200
    assert res.json()["summary"]["total_customers"] == 3


def test_predict_individual_and_customer_id_invariance(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    res1 = client.post("/api/v1/predict", json=HIGH_RISK_SAMPLE, headers=admin_headers)
    assert res1.status_code == 200
    body1 = res1.json()
    assert body1["customer_id"] == "8779-QRDMV"
    assert 0.0 <= body1["churn_probability"] <= 1.0
    assert body1["risk_category"] in {"Low Risk", "Medium Risk", "High Risk"}
    assert len(body1["retention_recommendations"]) >= 1
    assert "feature_contributions" in body1
    assert len(body1["feature_contributions"]) > 0
    assert body1["feature_contributions"][0]["impact"] in {"Increases Churn", "Reduces Churn"}

    # Changing CustomerID must not alter model probability (CustomerID excluded from training)
    modified = {**HIGH_RISK_SAMPLE, "CustomerID": "DIFFERENT-ID-999"}
    res2 = client.post("/api/v1/predict", json=modified, headers=admin_headers)
    assert res2.status_code == 200
    body2 = res2.json()
    assert body2["customer_id"] == "DIFFERENT-ID-999"
    assert body2["churn_probability"] == body1["churn_probability"]

    # Low risk sample check
    res_low = client.post("/api/v1/predict", json=LOW_RISK_SAMPLE, headers=admin_headers)
    assert res_low.status_code == 200
    low_body = res_low.json()
    assert low_body["risk_category"] == "Low Risk"
    assert low_body["predicted_churn"] == 0


def test_predict_report_generation_endpoint(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    payload = {
        "customer": HIGH_RISK_SAMPLE,
    }
    res = client.post("/api/v1/predict/report", json=payload, headers=admin_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["customer_id"] == "8779-QRDMV"
    assert data["model_name"] == "XGBoost Classifier"
    assert data["risk_category"] in {"Low Risk", "Medium Risk", "High Risk"}
    assert "report_markdown" in data
    assert "report_json" in data
    assert "report_csv" in data
    assert "customer_input_details" in data
    assert data["customer_input_details"]["MonthlyCharge"] == HIGH_RISK_SAMPLE["MonthlyCharge"]
    assert data["customer_input_details"]["Contract"] == HIGH_RISK_SAMPLE["Contract"]
    assert "8779-QRDMV" in data["report_markdown"]
    assert "FULL CUSTOMER DETAILS & PROFILE" in data["report_markdown"]
    assert "Month-to-Month" in data["report_markdown"]
    assert "KEY RISK DRIVERS" in data["report_markdown"]
    assert "XGBoost Classifier" in data["report_markdown"]


def test_csv_formula_injection_sanitization_and_bypass_prevention(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    from app.ml.report_generator import sanitize_csv_value

    # Neutralized formula and command triggers
    assert sanitize_csv_value("=1+1") == "'=1+1"
    assert sanitize_csv_value(" =1+1") == "' =1+1"
    assert sanitize_csv_value("  =1+1") == "'  =1+1"
    assert sanitize_csv_value("\t=1+1") == "'\t=1+1"
    assert sanitize_csv_value("\n=1+1") == "'\n=1+1"
    assert sanitize_csv_value("\r=1+1") == "'\r=1+1"
    assert sanitize_csv_value("@SUM(A1:A10)") == "'@SUM(A1:A10)"
    assert sanitize_csv_value("-cmd|' /C calc'!A0") == "'-cmd|' /C calc'!A0"

    # Legitimate numeric values must remain numeric and unquoted
    assert sanitize_csv_value("-0.4073") == "-0.4073"
    assert sanitize_csv_value("+1234") == "+1234"
    assert sanitize_csv_value("85.5") == "85.5"
    assert sanitize_csv_value(-0.4073) == -0.4073
    assert sanitize_csv_value(85.5) == 85.5
    assert sanitize_csv_value(1234) == 1234

    # End-to-end report endpoint CSV generation with formula customer id
    malicious = {**HIGH_RISK_SAMPLE, "CustomerID": "  =1+1"}
    res = client.post("/api/v1/predict/report", json={"customer": malicious}, headers=admin_headers)
    assert res.status_code == 200
    report_data = res.json()
    assert report_data["model_name"] == "XGBoost Classifier"
    assert "'=1+1" in report_data["report_csv"]


def test_predict_individual_validation_error(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    invalid = {**HIGH_RISK_SAMPLE, "Age": 10, "Contract": "Weekly"}
    res = client.post("/api/v1/predict", json=invalid, headers=admin_headers)
    assert res.status_code == 422
    assert res.json()["error"] == "Validation Error"


def test_predict_bulk_json(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    res = client.post(
        "/api/v1/predict/bulk",
        json={"customers": [HIGH_RISK_SAMPLE, LOW_RISK_SAMPLE]},
        headers=admin_headers,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["summary"]["total_customers"] == 2
    assert len(body["predictions"]) == 2
    assert body["predictions"][0]["customer_id"] == "8779-QRDMV"
    assert body["predictions"][1]["customer_id"] == "TEST-LOW-001"


def test_predict_bulk_csv_using_actual_dataset_rows(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    raw_df = pd.read_csv(resolve_dataset_path()).head(5)
    csv_buffer = io.StringIO()
    raw_df.to_csv(csv_buffer, index=False)

    res = client.post(
        "/api/v1/predict/bulk-csv",
        files={"file": ("sample_customers.csv", csv_buffer.getvalue(), "text/csv")},
        headers=admin_headers,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["summary"]["total_customers"] == 5
    assert [p["customer_id"] for p in body["predictions"]] == raw_df["CustomerID"].tolist()


def test_predict_bulk_csv_validation_errors(
    client: TestClient, admin_headers: dict[str, str]
) -> None:
    # Non-CSV extension rejected
    bad_ext = client.post(
        "/api/v1/predict/bulk-csv",
        files={"file": ("data.txt", b"hello", "text/plain")},
        headers=admin_headers,
    )
    assert bad_ext.status_code == 400

    # Missing required feature columns rejected
    missing_cols = client.post(
        "/api/v1/predict/bulk-csv",
        files={"file": ("bad.csv", b"CustomerID,Age\n123,45\n", "text/csv")},
        headers=admin_headers,
    )
    assert missing_cols.status_code == 422


def test_dashboard_endpoints(
    client: TestClient, viewer_headers: dict[str, str]
) -> None:
    summary = client.get("/api/v1/dashboard/summary", headers=viewer_headers)
    assert summary.status_code == 200
    s_body = summary.json()
    assert s_body["total_customers"] == 7043
    assert sum(s_body["risk_distribution"].values()) == 7043
    assert len(s_body["contract_breakdown"]) == 3

    churn_dist = client.get("/api/v1/dashboard/churn-distribution", headers=viewer_headers)
    assert churn_dist.status_code == 200
    c_body = churn_dist.json()
    assert c_body["overall"]["total_customers"] == 7043
    assert len(c_body["by_contract"]) == 3
    assert len(c_body["by_tenure_cohort"]) == 4

    risk_dist = client.get("/api/v1/dashboard/risk-distribution", headers=viewer_headers)
    assert risk_dist.status_code == 200
    r_body = risk_dist.json()
    assert r_body["total_customers"] == 7043
    assert [t["risk_category"] for t in r_body["risk_tiers"]] == [
        "Low Risk",
        "Medium Risk",
        "High Risk",
    ]

    risk_test = client.get("/api/v1/dashboard/risk-distribution?data_split=test", headers=viewer_headers)
    assert risk_test.status_code == 200
    assert risk_test.json()["total_customers"] == 1409

    perf = client.get("/api/v1/dashboard/model-performance", headers=viewer_headers)
    assert perf.status_code == 200
    p_body = perf.json()
    assert p_body["selected_threshold_metrics"]["threshold"] == 0.6
    assert p_body["selected_threshold_metrics"]["roc_auc"] > 0.80
    assert len(p_body["top_feature_importances"]) == 15


def test_customers_and_metadata_endpoints(
    client: TestClient, viewer_headers: dict[str, str]
) -> None:
    list_res = client.get("/api/v1/customers?page=1&page_size=10&risk_category=High%20Risk", headers=viewer_headers)
    assert list_res.status_code == 200
    list_body = list_res.json()
    assert len(list_body["items"]) == 10
    assert all(item["risk_category"] == "High Risk" for item in list_body["items"])

    detail_res = client.get("/api/v1/customers/8779-QRDMV", headers=viewer_headers)
    assert detail_res.status_code == 200
    detail_body = detail_res.json()
    assert detail_body["customer_id"] == "8779-QRDMV"
    assert detail_body["profile"]["CustomerID"] == "8779-QRDMV"
    assert "feature_contributions" in detail_body["prediction"]
    assert len(detail_body["prediction"]["feature_contributions"]) > 0

    not_found = client.get("/api/v1/customers/DOES-NOT-EXIST", headers=viewer_headers)
    assert not_found.status_code == 404

    meta_res = client.get("/api/v1/customers/metadata", headers=viewer_headers)
    assert meta_res.status_code == 200
    assert meta_res.json()["number_of_features"] == 29
