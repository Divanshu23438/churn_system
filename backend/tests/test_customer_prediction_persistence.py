"""Comprehensive unit and integration tests for Customer, Prediction, Audit repositories and CSV import."""

from __future__ import annotations

from datetime import datetime, timezone
import io
import pytest
from sqlalchemy.orm import Session

from app.config import resolve_dataset_path
from app.models.customer import Customer, CustomerPrediction
from app.repositories.audit_repository import AuditRepository, sanitize_audit_details
from app.repositories.customer_repository import (
    CustomerNotFoundError,
    CustomerRepository,
    DuplicateCustomerError,
)
from app.repositories.prediction_repository import (
    InvalidPredictionError,
    PredictionNotFoundError,
    PredictionRepository,
)
from app.services.import_service import CSVImportError, CSVImportService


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


def test_customer_repository_create_and_retrieve(db_session: Session):
    repo = CustomerRepository(db_session)
    data = _create_sample_customer_dict("CUST-1001")
    customer = repo.create(data)
    assert customer.customer_id == "CUST-1001"
    assert customer.monthly_charge == 75.50
    assert customer.tenure_months == 12

    fetched = repo.get_by_customer_id("CUST-1001")
    assert fetched is not None
    assert fetched.customer_id == "CUST-1001"
    assert fetched.contract == "Month-to-Month"

    alias_fetched = repo.get_by_id("CUST-1001")
    assert alias_fetched is not None
    assert alias_fetched.customer_id == "CUST-1001"


def test_customer_repository_duplicate_rejection(db_session: Session):
    repo = CustomerRepository(db_session)
    data = _create_sample_customer_dict("CUST-DUP-1")
    repo.create(data)

    with pytest.raises(DuplicateCustomerError):
        repo.create(data)


def test_customer_repository_upsert_idempotency(db_session: Session):
    repo = CustomerRepository(db_session)
    data = _create_sample_customer_dict("CUST-UPSERT-1", monthly_charge=50.0)
    res1 = repo.upsert_many([data])
    assert res1["inserted"] == 1
    assert res1["updated"] == 0

    c1 = repo.get_by_customer_id("CUST-UPSERT-1")
    assert c1 is not None
    assert c1.monthly_charge == 50.0

    # Repeat with updated monthly charge
    data_updated = _create_sample_customer_dict("CUST-UPSERT-1", monthly_charge=85.0)
    res2 = repo.upsert_many([data_updated])
    assert res2["inserted"] == 0
    assert res2["updated"] == 1

    c2 = repo.get_by_customer_id("CUST-UPSERT-1")
    assert c2 is not None
    assert c2.monthly_charge == 85.0


def test_customer_repository_pagination_and_filtering(db_session: Session):
    repo = CustomerRepository(db_session)
    custs = [
        _create_sample_customer_dict("FILTER-01", contract="Month-to-Month", churn_label="Yes", monthly_charge=100.0),
        _create_sample_customer_dict("FILTER-02", contract="Two Year", churn_label="No", monthly_charge=40.0),
        _create_sample_customer_dict("FILTER-03", contract="Month-to-Month", churn_label="No", monthly_charge=80.0),
    ]
    repo.upsert_many(custs)

    # Filter by contract
    res = repo.list_customers(contract="Month-to-Month", sort_by="customer_id", sort_order="asc")
    assert res["total_items"] >= 2
    for item in res["items"]:
        if item.customer_id.startswith("FILTER-"):
            assert item.contract == "Month-to-Month"

    # Search filter
    search_res = repo.list_customers(search="FILTER-02")
    assert search_res["total_items"] == 1
    assert search_res["items"][0].customer_id == "FILTER-02"

    # Pagination window
    page1 = repo.list_customers(page=1, page_size=1)
    assert page1["page"] == 1
    assert page1["page_size"] == 1
    assert len(page1["items"]) == 1


def test_customer_repository_null_handling_and_defaults(db_session: Session):
    repo = CustomerRepository(db_session)
    data = _create_sample_customer_dict(
        "CUST-NULL-1",
        total_charges=None,
        total_revenue=None,
        churn_category=None,
        churn_reason=None,
        offer="No Offer",
    )
    c = repo.create(data)
    assert c.total_charges is None
    assert c.total_revenue is None
    assert c.offer == "No Offer"


def test_customer_repository_aggregates(db_session: Session):
    repo = CustomerRepository(db_session)
    aggs = repo.get_aggregates()
    assert "total_customers" in aggs
    assert "avg_monthly_charge" in aggs
    assert "total_revenue" in aggs
    assert "churned_count" in aggs


def test_prediction_repository_save_and_latest(db_session: Session):
    cust_repo = CustomerRepository(db_session)
    pred_repo = PredictionRepository(db_session)

    # Ensure customer exists for FK
    cust_repo.upsert_many([_create_sample_customer_dict("PRED-CUST-1")])

    pred = pred_repo.save_prediction(
        customer_id="PRED-CUST-1",
        churn_probability=0.75,
        predicted_churn=1,
        risk_category="High Risk",
        retention_recommendations=["Offer annual discount", "Assign dedicated manager"],
        data_split="inference",
    )
    assert pred.customer_id == "PRED-CUST-1"
    assert pred.churn_probability == 0.75
    assert pred.predicted_churn == 1
    assert pred.risk_category == "High Risk"
    assert "Offer annual discount" in pred.retention_recommendations

    latest = pred_repo.get_latest_by_customer_id("PRED-CUST-1")
    assert latest is not None
    assert latest.id == pred.id
    assert latest.churn_probability == 0.75


def test_prediction_repository_multiple_history(db_session: Session):
    cust_repo = CustomerRepository(db_session)
    pred_repo = PredictionRepository(db_session)

    cust_repo.upsert_many([_create_sample_customer_dict("HIST-CUST-1")])

    t1 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 1, 2, 12, 0, 0, tzinfo=timezone.utc)

    pred_repo.save_prediction(
        customer_id="HIST-CUST-1",
        churn_probability=0.20,
        predicted_churn=0,
        risk_category="Low Risk",
        retention_recommendations="Standard monitoring",
        predicted_at=t1,
    )
    pred_repo.save_prediction(
        customer_id="HIST-CUST-1",
        churn_probability=0.65,
        predicted_churn=1,
        risk_category="High Risk",
        retention_recommendations="Retention call",
        predicted_at=t2,
    )

    history = pred_repo.get_history_by_customer_id("HIST-CUST-1")
    assert len(history) == 2
    # Newest first
    assert history[0].churn_probability == 0.65
    assert history[1].churn_probability == 0.20


def test_prediction_repository_probability_and_risk_validation(db_session: Session):
    pred_repo = PredictionRepository(db_session)

    # Probability < 0
    with pytest.raises(InvalidPredictionError):
        pred_repo.save_prediction(
            customer_id="X",
            churn_probability=-0.1,
            predicted_churn=0,
            risk_category="Low Risk",
            retention_recommendations="",
        )

    # Probability > 1
    with pytest.raises(InvalidPredictionError):
        pred_repo.save_prediction(
            customer_id="X",
            churn_probability=1.05,
            predicted_churn=0,
            risk_category="Low Risk",
            retention_recommendations="",
        )

    # Invalid predicted_churn
    with pytest.raises(InvalidPredictionError):
        pred_repo.save_prediction(
            customer_id="X",
            churn_probability=0.5,
            predicted_churn=2,
            risk_category="Medium Risk",
            retention_recommendations="",
        )

    # Invalid risk category
    with pytest.raises(InvalidPredictionError):
        pred_repo.save_prediction(
            customer_id="X",
            churn_probability=0.5,
            predicted_churn=0,
            risk_category="Critical Hazard",
            retention_recommendations="",
        )


def test_prediction_repository_transaction_rollback(db_session: Session):
    pred_repo = PredictionRepository(db_session)
    cust_repo = CustomerRepository(db_session)
    cust_repo.upsert_many([_create_sample_customer_dict("ROLLBACK-CUST")])

    try:
        with db_session.begin_nested():
            pred_repo.save_prediction(
                customer_id="ROLLBACK-CUST",
                churn_probability=0.45,
                predicted_churn=0,
                risk_category="Medium Risk",
                retention_recommendations="Proactive check-in",
            )
            # Intentionally raise an error to trigger rollback
            raise RuntimeError("Forced simulation error")
    except RuntimeError:
        pass

    latest = pred_repo.get_latest_by_customer_id("ROLLBACK-CUST")
    assert latest is None


def test_audit_repository_persist_and_pagination(db_session: Session):
    audit_repo = AuditRepository(db_session)

    entry = audit_repo.log_auth_event(
        action="login_success",
        ip_address="192.168.1.50",
        username="auditor",
        success=True,
        details={"method": "password", "session": "xyz"},
    )
    assert entry.action == "login_success"
    assert entry.username == "auditor"
    assert entry.ip_address == "192.168.1.50"

    logs = audit_repo.list_logs(action="login_success")
    assert logs["total_items"] >= 1
    assert any(log.username == "auditor" for log in logs["items"])


def test_audit_repository_username_snapshot_preservation(db_session: Session):
    audit_repo = AuditRepository(db_session)
    entry = audit_repo.log_customer_change(
        action="customer_updated",
        customer_id="CUST-AUDIT-1",
        ip_address="10.0.0.1",
        username="deleted_analyst",
        details={"field": "contract", "old": "Month-to-Month", "new": "One Year"},
    )
    assert entry.username == "deleted_analyst"
    assert entry.resource_id == "CUST-AUDIT-1"


def test_audit_repository_sanitization_removes_secrets():
    raw_details = {
        "username": "admin",
        "password": "SuperSecretPassword123!",
        "token": "eyJhbGciOi...",
        "access_token": "secret_access",
        "api_key": "tele_live_key_999",
        "nested": {
            "secret_key": "top_secret",
            "safe_counter": 42,
        },
    }
    sanitized = sanitize_audit_details(raw_details)
    assert sanitized["password"] == "[REDACTED]"
    assert sanitized["token"] == "[REDACTED]"
    assert sanitized["access_token"] == "[REDACTED]"
    assert sanitized["api_key"] == "[REDACTED]"
    assert sanitized["nested"]["secret_key"] == "[REDACTED]"
    assert sanitized["nested"]["safe_counter"] == 42
    assert sanitized["username"] == "admin"


def test_csv_import_service_customers_batch_and_idempotency(db_session: Session):
    import_svc = CSVImportService(db_session)

    csv_data = """CustomerID,Gender,Age,Under30,SeniorCitizen,Married,Dependents,NumberofDependents,Country,State,City,ZipCode,Latitude,Longitude,Population,Quarter,ReferredaFriend,Number_of_Referrals,TenureinMonths,Offer,PhoneService,AvgMonthlyLongDistanceCharges,MultipleLines,InternetService,InternetType,AvgMonthlyGBDownload,OnlineSecurity,OnlineBackup,DeviceProtectionPlan,PremiumTechSupport,StreamingTV,StreamingMovies,StreamingMusic,UnlimitedData,Contract,PaperlessBilling,PaymentMethod,MonthlyCharge,TotalCharges,TotalRefunds,TotalExtraDataCharges,TotalLongDistanceCharges,TotalRevenue,SatisfactionScore,CustomerStatus,ChurnLabel,ChurnScore,CLTV,ChurnCategory,ChurnReason
IMP-001,Male,45,No,No,Yes,No,0,United States,California,Los Angeles,90001,34.0,-118.0,50000,Q3,No,0,24,Offer A,Yes,10.0,Yes,Yes,Fiber Optic,30,Yes,Yes,No,Yes,No,Yes,No,Yes,One Year,Yes,Credit Card,85.50,2052.00,0.0,0.0,240.0,2292.00,4,Stayed,No,30,5000,,
IMP-002,Female,30,No,No,No,No,0,United States,California,San Diego,92101,32.7,-117.1,40000,Q3,No,0,6,No Offer,Yes,5.0,No,Yes,DSL,15,No,No,No,No,No,No,No,No,Month-to-Month,Yes,Bank Withdrawal,45.00,270.00,0.0,0.0,30.0,300.00,2,Churned,Yes,80,3500,Competitor,Better offer
"""
    buf = io.StringIO(csv_data)
    stats = import_svc.import_customers_csv(buf, batch_size=500)
    assert stats["inserted"] == 2
    assert stats["updated"] == 0
    assert stats["failed"] == 0

    # Repeat import -> upsert must update without duplicate error
    buf.seek(0)
    stats_repeat = import_svc.import_customers_csv(buf, batch_size=500)
    assert stats_repeat["inserted"] == 0
    assert stats_repeat["updated"] == 2
    assert stats_repeat["failed"] == 0


def test_csv_import_service_invalid_headers(db_session: Session):
    import_svc = CSVImportService(db_session)
    invalid_csv = "CustomerID,RandomCol1,RandomCol2\nCUST-1,A,B\n"
    with pytest.raises(CSVImportError):
        import_svc.import_customers_csv(io.StringIO(invalid_csv))


def test_csv_import_service_dry_run(db_session: Session):
    import_svc = CSVImportService(db_session)
    csv_data = """CustomerID,Gender,Age,Under30,SeniorCitizen,Married,Dependents,NumberofDependents,Country,State,City,ZipCode,Latitude,Longitude,Population,Quarter,ReferredaFriend,Number_of_Referrals,TenureinMonths,Offer,PhoneService,AvgMonthlyLongDistanceCharges,MultipleLines,InternetService,InternetType,AvgMonthlyGBDownload,OnlineSecurity,OnlineBackup,DeviceProtectionPlan,PremiumTechSupport,StreamingTV,StreamingMovies,StreamingMusic,UnlimitedData,Contract,PaperlessBilling,PaymentMethod,MonthlyCharge,TotalCharges,TotalRefunds,TotalExtraDataCharges,TotalLongDistanceCharges,TotalRevenue,SatisfactionScore,CustomerStatus,ChurnLabel,ChurnScore,CLTV,ChurnCategory,ChurnReason
DRY-001,Male,50,No,No,Yes,No,0,United States,California,Fresno,93701,36.7,-119.7,30000,Q3,No,0,18,No Offer,Yes,12.0,No,Yes,DSL,20,Yes,No,Yes,No,No,No,No,Yes,Month-to-Month,Yes,Credit Card,60.00,1080.00,0.0,0.0,216.0,1296.00,3,Stayed,No,40,4200,,
"""
    stats = import_svc.import_customers_csv(io.StringIO(csv_data), dry_run=True)
    assert stats["inserted"] == 1
    assert stats["dry_run"] is True

    # Confirm it was NOT committed to the database
    cust_repo = CustomerRepository(db_session)
    assert cust_repo.get_by_customer_id("DRY-001") is None


def test_csv_import_service_predictions_import(db_session: Session):
    import_svc = CSVImportService(db_session)
    cust_repo = CustomerRepository(db_session)

    # Seed matching customer
    cust_repo.upsert_many([_create_sample_customer_dict("PRED-IMP-1")])

    pred_csv = """CustomerID,DataSplit,Churn_Probability,Predicted_Churn,Risk_Category,Retention_Recommendation
PRED-IMP-1,train,0.854321,1,High Risk,Offer annual discount | Provide tech support
"""
    stats = import_svc.import_predictions_csv(io.StringIO(pred_csv))
    assert stats["inserted"] == 1
    assert stats["failed"] == 0

    pred_repo = PredictionRepository(db_session)
    latest = pred_repo.get_latest_by_customer_id("PRED-IMP-1")
    assert latest is not None
    assert latest.churn_probability == 0.854321
    assert latest.predicted_churn == 1
    assert latest.risk_category == "High Risk"


def test_csv_import_service_partial_failure_rollback(db_session: Session):
    import_svc = CSVImportService(db_session)
    cust_repo = CustomerRepository(db_session)

    # Attempt to import predictions where foreign key is violated or data is malformed
    bad_pred_csv = """CustomerID,DataSplit,Churn_Probability,Predicted_Churn,Risk_Category,Retention_Recommendation
NON_EXISTENT_CUST,train,0.95,1,High Risk,Action 1
"""
    # Should skip or fail row safely
    stats = import_svc.import_predictions_csv(io.StringIO(bad_pred_csv))
    assert stats["total_processed"] == 1


def test_csv_import_service_baseline_full_7043_integrity(db_session: Session):
    """Verify that the full 7,043 row dataset and predictions import cleanly without errors."""
    import_svc = CSVImportService(db_session)
    cust_repo = CustomerRepository(db_session)
    pred_repo = PredictionRepository(db_session)

    res = import_svc.run_full_baseline_import(batch_size=500)
    assert res["customers"]["total_processed"] == 7043
    assert res["customers"]["inserted"] == 7043
    assert res["customers"]["failed"] == 0

    assert res["predictions"]["total_processed"] == 7043
    assert res["predictions"]["inserted"] == 7043
    assert res["predictions"]["failed"] == 0

    # Repeat import to verify idempotency on full 7,043 rows
    repeat_res = import_svc.import_customers_csv(
        resolve_dataset_path(),
        batch_size=500,
    )
    assert repeat_res["total_processed"] == 7043
    assert repeat_res["inserted"] == 0
    assert repeat_res["updated"] == 7043
    assert repeat_res["failed"] == 0

    # Verify count and aggregate queries on 7,043 rows
    aggs = cust_repo.get_aggregates()
    assert aggs["total_customers"] >= 7043
    assert aggs["churned_count"] >= 1869  # standard Telco churn count
