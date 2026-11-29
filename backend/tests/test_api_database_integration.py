"""Unit and integration tests for customer, prediction, and analytics API database integration."""

from __future__ import annotations

import io
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.auth import create_access_token
from app.main import app
from app.ml.train import classify_risk
from app.models.customer import Customer, CustomerPrediction
from app.repositories.audit_repository import AuditRepository
from app.repositories.customer_repository import CustomerRepository
from app.repositories.prediction_repository import PredictionRepository


@pytest.fixture(scope="module")
def client() -> TestClient:
    """Yield a TestClient managing the application lifespan."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def auth_headers() -> dict[str, str]:
    """Return bearer token headers for an analyst user."""
    token = create_access_token(
        data={"sub": "test_analyst", "role": "analyst"},
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def admin_headers() -> dict[str, str]:
    """Return bearer token headers for an admin user."""
    token = create_access_token(
        data={"sub": "test_admin", "role": "admin"},
    )
    return {"Authorization": f"Bearer {token}"}


def _seed_sample_customer(session: Session, cid: str = "API-CUST-1", contract: str = "Month-to-Month") -> Customer:
    """Helper to seed a valid customer record."""
    repo = CustomerRepository(session)
    data = {
        "customer_id": cid,
        "gender": "Female",
        "age": 42,
        "under_30": "No",
        "senior_citizen": "No",
        "married": "Yes",
        "dependents": "No",
        "number_of_dependents": 0,
        "referred_a_friend": "No",
        "number_of_referrals": 0,
        "country": "United States",
        "state": "California",
        "city": "San Jose",
        "zip_code": "95113",
        "latitude": 37.3382,
        "longitude": -121.8863,
        "population": 60000,
        "quarter": "Q3",
        "tenure_months": 15,
        "offer": "No Offer",
        "phone_service": "Yes",
        "avg_monthly_long_distance_charges": 12.0,
        "multiple_lines": "No",
        "internet_service": "Yes",
        "internet_type": "Fiber Optic",
        "avg_monthly_gb_download": 30.0,
        "online_security": "Yes",
        "online_backup": "No",
        "device_protection_plan": "No",
        "premium_tech_support": "No",
        "streaming_tv": "Yes",
        "streaming_movies": "Yes",
        "streaming_music": "No",
        "unlimited_data": "Yes",
        "contract": contract,
        "paperless_billing": "Yes",
        "payment_method": "Credit Card",
        "monthly_charge": 89.50,
        "total_charges": 1342.50,
        "total_refunds": 0.0,
        "total_extra_data_charges": 0.0,
        "total_long_distance_charges": 180.0,
        "total_revenue": 1522.50,
        "satisfaction_score": 4,
        "customer_status": "Stayed",
        "churn_label": "No",
        "churn_score": 20,
        "cltv": 5200,
        "churn_category": None,
        "churn_reason": None,
    }
    cust = repo.create(data)
    session.commit()
    return cust


def test_risk_boundary_classification_at_exact_thresholds():
    """Verify that probability and risk category agree, especially at boundary values 0.30 and 0.60."""
    # Low Risk: probability < 0.30
    assert classify_risk(0.0) == "Low Risk"
    assert classify_risk(0.15) == "Low Risk"
    assert classify_risk(0.299999) == "Low Risk"

    # Medium Risk: 0.30 <= probability < 0.60
    assert classify_risk(0.30) == "Medium Risk"  # Exact lower boundary
    assert classify_risk(0.300001) == "Medium Risk"
    assert classify_risk(0.45) == "Medium Risk"
    assert classify_risk(0.599999) == "Medium Risk"

    # High Risk: probability >= 0.60
    assert classify_risk(0.60) == "High Risk"  # Exact upper boundary
    assert classify_risk(0.600001) == "High Risk"
    assert classify_risk(0.85) == "High Risk"
    assert classify_risk(1.0) == "High Risk"


def test_customer_listing_endpoint_schema_and_pagination(client: TestClient, auth_headers: dict[str, str], db_session: Session):
    """Test /api/v1/customers endpoint structure, keys, and pagination."""
    # Ensure a customer is seeded in database
    _seed_sample_customer(db_session, "PAGINATE-01")

    resp = client.get("/api/v1/customers?page=1&page_size=10", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()

    assert "page" in data
    assert "page_size" in data
    assert "total_items" in data
    assert "total_pages" in data
    assert "items" in data
    assert isinstance(data["items"], list)
    assert len(data["items"]) >= 1

    # Check item field contracts
    item = data["items"][0]
    required_keys = {
        "customer_id",
        "gender",
        "age",
        "tenure_months",
        "contract",
        "internet_type",
        "payment_method",
        "monthly_charge",
        "actual_churn",
        "churn_probability",
        "predicted_churn",
        "risk_category",
        "retention_recommendations",
    }
    assert required_keys.issubset(set(item.keys()))


def test_customer_detail_endpoint_success_and_404(client: TestClient, auth_headers: dict[str, str], db_session: Session):
    """Test /api/v1/customers/{customer_id} returns 200 for existing and 404 for nonexistent."""
    _seed_sample_customer(db_session, "DETAIL-CUST-99")

    # Successful detail lookup
    resp = client.get("/api/v1/customers/DETAIL-CUST-99", headers=auth_headers)
    assert resp.status_code == 200
    detail = resp.json()
    assert detail["customer_id"] == "DETAIL-CUST-99"
    assert "profile" in detail
    assert "prediction" in detail

    # Nonexistent customer returns 404
    resp_404 = client.get("/api/v1/customers/TOTALLY-NONEXISTENT-XYZ", headers=auth_headers)
    assert resp_404.status_code == 404
    assert "not found" in resp_404.json()["detail"].lower()


def test_customer_detail_read_does_not_create_duplicate_prediction(client: TestClient, auth_headers: dict[str, str], db_session: Session):
    """Test that merely reading a customer profile does not create duplicate prediction records."""
    cust = _seed_sample_customer(db_session, "READ-NO-DUP")

    pred_repo = PredictionRepository(db_session)
    pred_repo.save_prediction(
        customer_id="READ-NO-DUP",
        churn_probability=0.72,
        predicted_churn=1,
        risk_category="High Risk",
        retention_recommendations="Offer discount",
    )
    db_session.commit()

    initial_count = len(pred_repo.get_history_by_customer_id("READ-NO-DUP"))
    assert initial_count == 1

    # Read profile multiple times
    for _ in range(3):
        resp = client.get("/api/v1/customers/READ-NO-DUP", headers=auth_headers)
        assert resp.status_code == 200

    # Ensure count remains 1
    after_count = len(pred_repo.get_history_by_customer_id("READ-NO-DUP"))
    assert after_count == 1


def test_predict_individual_persists_prediction_for_known_customer(client: TestClient, auth_headers: dict[str, str], db_session: Session):
    """Test that /api/v1/predict saves a prediction snapshot when CustomerID matches a known customer."""
    _seed_sample_customer(db_session, "KNOWN-PRED-1")

    payload = {
        "CustomerID": "KNOWN-PRED-1",
        "Gender": "Female",
        "Age": 42,
        "Under30": "No",
        "SeniorCitizen": "No",
        "Married": "Yes",
        "Dependents": "No",
        "NumberofDependents": 0,
        "ReferredaFriend": "No",
        "Number_of_Referrals": 0,
        "TenureinMonths": 15,
        "Offer": "No Offer",
        "PhoneService": "Yes",
        "AvgMonthlyLongDistanceCharges": 12.0,
        "MultipleLines": "No",
        "InternetService": "Yes",
        "InternetType": "Fiber Optic",
        "AvgMonthlyGBDownload": 30.0,
        "OnlineSecurity": "Yes",
        "OnlineBackup": "No",
        "DeviceProtectionPlan": "No",
        "PremiumTechSupport": "No",
        "StreamingTV": "Yes",
        "StreamingMovies": "Yes",
        "StreamingMusic": "No",
        "UnlimitedData": "Yes",
        "Contract": "Month-to-Month",
        "PaperlessBilling": "Yes",
        "PaymentMethod": "Credit Card",
        "MonthlyCharge": 89.50,
    }

    resp = client.post("/api/v1/predict", json=payload, headers=auth_headers)
    assert resp.status_code == 200
    res_data = resp.json()
    assert "churn_probability" in res_data
    assert "risk_category" in res_data

    # Verify prediction was persisted in DB
    db_session.expire_all()
    pred_repo = PredictionRepository(db_session)
    latest = pred_repo.get_latest_by_customer_id("KNOWN-PRED-1")
    assert latest is not None
    assert latest.churn_probability == res_data["churn_probability"]
    assert latest.risk_category == res_data["risk_category"]

    # Verify audit event was recorded
    audit_repo = AuditRepository(db_session)
    logs = audit_repo.list_logs(action="predict_individual", resource_id="KNOWN-PRED-1")
    assert logs["total_items"] >= 1
    assert logs["items"][0].username == "test_analyst"


def test_predict_individual_unknown_customer_succeeds_without_db_error(client: TestClient, auth_headers: dict[str, str], db_session: Session):
    """Test that /api/v1/predict with an unknown customer ID still succeeds without database exception."""
    payload = {
        "CustomerID": "ANONYMOUS-UNPERSISTED",
        "Gender": "Male",
        "Age": 30,
        "Under30": "No",
        "SeniorCitizen": "No",
        "Married": "No",
        "Dependents": "No",
        "NumberofDependents": 0,
        "ReferredaFriend": "No",
        "Number_of_Referrals": 0,
        "TenureinMonths": 6,
        "Offer": "No Offer",
        "PhoneService": "Yes",
        "AvgMonthlyLongDistanceCharges": 5.0,
        "MultipleLines": "No",
        "InternetService": "Yes",
        "InternetType": "DSL",
        "AvgMonthlyGBDownload": 10.0,
        "OnlineSecurity": "No",
        "OnlineBackup": "No",
        "DeviceProtectionPlan": "No",
        "PremiumTechSupport": "No",
        "StreamingTV": "No",
        "StreamingMovies": "No",
        "StreamingMusic": "No",
        "UnlimitedData": "No",
        "Contract": "Month-to-Month",
        "PaperlessBilling": "Yes",
        "PaymentMethod": "Bank Withdrawal",
        "MonthlyCharge": 45.00,
    }

    resp = client.post("/api/v1/predict", json=payload, headers=auth_headers)
    assert resp.status_code == 200
    assert "churn_probability" in resp.json()

    # Verify no prediction record was saved
    pred_repo = PredictionRepository(db_session)
    assert pred_repo.get_latest_by_customer_id("ANONYMOUS-UNPERSISTED") is None


def test_dashboard_summary_endpoint(client: TestClient, auth_headers: dict[str, str]):
    """Test /api/v1/dashboard/summary response contract and metrics."""
    resp = client.get("/api/v1/dashboard/summary", headers=auth_headers)
    assert resp.status_code == 200
    summary = resp.json()

    expected_fields = {
        "total_customers",
        "actual_churned_customers",
        "actual_retained_customers",
        "actual_churn_rate_percent",
        "predicted_churned_customers",
        "predicted_retained_customers",
        "predicted_churn_rate_percent",
        "average_churn_probability",
        "average_monthly_charge",
        "average_tenure_months",
        "total_monthly_revenue",
        "high_risk_monthly_revenue_at_risk",
        "risk_distribution",
        "top_churn_reasons",
        "contract_breakdown",
    }
    assert expected_fields.issubset(set(summary.keys()))
    assert summary["total_customers"] > 0
