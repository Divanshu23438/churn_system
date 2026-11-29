"""Individual and bulk customer churn prediction endpoints."""

from __future__ import annotations

import io
import logging
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
import pandas as pd
from sqlalchemy.orm import Session

from app.auth import CurrentUser, require_analyst_or_admin
from app.config import settings
from app.database import get_optional_db
from app.dependencies import get_predictor
from app.ml.predictor import ChurnPredictorService
from app.ml.report_generator import generate_churn_report_data
from app.repositories.audit_repository import AuditRepository
from app.repositories.customer_repository import CustomerRepository
from app.repositories.prediction_repository import PredictionRepository
from app.routers.auth import get_client_ip
from app.schemas import (
    BulkPredictionRequest,
    BulkPredictionResponse,
    ChurnReportRequest,
    ChurnReportResponse,
    CustomerFeaturesInput,
    PredictionResult,
)

logger = logging.getLogger("teleguard.routers.predictions")

router = APIRouter(prefix="/api/v1/predict", tags=["Predictions"])


@router.post(
    "",
    response_model=PredictionResult,
    summary="Predict churn for an individual customer",
)
def predict_individual(
    payload: CustomerFeaturesInput,
    request: Request,
    db: Optional[Session] = Depends(get_optional_db),
    predictor: ChurnPredictorService = Depends(get_predictor),
    current_user: CurrentUser = Depends(require_analyst_or_admin),
) -> PredictionResult:
    """Predict churn probability, churn label, risk tier, and retention actions for one customer.

    Persists prediction snapshot to PostgreSQL if the customer exists in the database.
    Inference remains independent and succeeds even if database persistence is unavailable.
    """
    prediction = predictor.predict_single(payload)

    if db is not None:
        try:
            cust_repo = CustomerRepository(db)
            pred_repo = PredictionRepository(db)
            audit_repo = AuditRepository(db)
            client_ip = get_client_ip(request)

            cid = payload.CustomerID.strip() if payload.CustomerID else None
            if cid and cust_repo.exists(cid):
                pred_repo.save_prediction(
                    customer_id=cid,
                    churn_probability=prediction.churn_probability,
                    predicted_churn=prediction.predicted_churn,
                    risk_category=prediction.risk_category,
                    retention_recommendations=prediction.retention_recommendations,
                    data_split="inference",
                )

            audit_repo.log_prediction_event(
                action="predict_individual",
                customer_id=cid,
                ip_address=client_ip,
                username=current_user.username,
                user_agent=request.headers.get("user-agent"),
                details={
                    "churn_probability": prediction.churn_probability,
                    "predicted_churn": prediction.predicted_churn,
                    "risk_category": prediction.risk_category,
                },
            )
            db.commit()
        except Exception as exc:
            logger.warning("Database persistence/audit error in predict_individual (%s)", exc)

    return prediction


@router.post(
    "/report",
    response_model=ChurnReportResponse,
    summary="Generate complete customer churn prediction and audit report",
)
def generate_report(
    payload: ChurnReportRequest,
    request: Request,
    db: Optional[Session] = Depends(get_optional_db),
    predictor: ChurnPredictorService = Depends(get_predictor),
    current_user: CurrentUser = Depends(require_analyst_or_admin),
) -> ChurnReportResponse:
    """Run model inference with TreeSHAP explainability and package a full audit report."""
    prediction = predictor.predict_single(payload.customer)
    model_name = "XGBoost Classifier"
    report = generate_churn_report_data(
        customer=payload.customer,
        prediction=prediction,
        model_name=model_name,
    )

    if db is not None:
        try:
            cust_repo = CustomerRepository(db)
            pred_repo = PredictionRepository(db)
            audit_repo = AuditRepository(db)
            client_ip = get_client_ip(request)

            cid = payload.customer.CustomerID.strip() if payload.customer.CustomerID else None
            if cid and cust_repo.exists(cid):
                pred_repo.save_prediction(
                    customer_id=cid,
                    churn_probability=prediction.churn_probability,
                    predicted_churn=prediction.predicted_churn,
                    risk_category=prediction.risk_category,
                    retention_recommendations=prediction.retention_recommendations,
                    data_split="inference",
                )

            audit_repo.log_prediction_event(
                action="generate_report",
                customer_id=cid,
                ip_address=client_ip,
                username=current_user.username,
                user_agent=request.headers.get("user-agent"),
                details={
                    "model_name": model_name,
                    "risk_category": report.risk_category,
                    "churn_probability": report.churn_probability,
                },
            )
            db.commit()
        except Exception as exc:
            logger.warning("Database persistence/audit error in generate_report (%s)", exc)

    return report


@router.post(
    "/bulk",
    response_model=BulkPredictionResponse,
    summary="Predict churn for a batch of customers (JSON)",
)
def predict_bulk_json(
    payload: BulkPredictionRequest,
    request: Request,
    db: Optional[Session] = Depends(get_optional_db),
    predictor: ChurnPredictorService = Depends(get_predictor),
    current_user: CurrentUser = Depends(require_analyst_or_admin),
) -> BulkPredictionResponse:
    """Predict churn probabilities and risk distribution for a JSON array of customers."""
    bulk_result = predictor.predict_bulk(payload.customers)

    if db is not None:
        try:
            cust_repo = CustomerRepository(db)
            pred_repo = PredictionRepository(db)
            audit_repo = AuditRepository(db)
            client_ip = get_client_ip(request)

            pred_dicts = []
            for pred_item in bulk_result.predictions:
                if pred_item.customer_id and cust_repo.exists(pred_item.customer_id):
                    pred_dicts.append({
                        "customer_id": pred_item.customer_id,
                        "churn_probability": pred_item.churn_probability,
                        "predicted_churn": pred_item.predicted_churn,
                        "risk_category": pred_item.risk_category,
                        "retention_recommendations": pred_item.retention_recommendations,
                        "data_split": "inference",
                    })

            if pred_dicts:
                pred_repo.save_many(pred_dicts)

            audit_repo.log_prediction_event(
                action="predict_bulk_json",
                customer_id=None,
                ip_address=client_ip,
                username=current_user.username,
                user_agent=request.headers.get("user-agent"),
                details={
                    "total_requested": len(payload.customers),
                    "predicted_churn_count": bulk_result.summary.predicted_churn_count,
                    "persisted_count": len(pred_dicts),
                },
            )
            db.commit()
        except Exception as exc:
            logger.warning("Database persistence/audit error in predict_bulk_json (%s)", exc)

    return bulk_result


ALLOWED_CATEGORICAL_VALUES = {
    "Gender": {"Female", "Male"},
    "Under30": {"No", "Yes"},
    "SeniorCitizen": {"No", "Yes"},
    "Married": {"No", "Yes"},
    "Dependents": {"No", "Yes"},
    "ReferredaFriend": {"No", "Yes"},
    "Offer": {"No Offer", "Offer A", "Offer B", "Offer C", "Offer D", "Offer E"},
    "PhoneService": {"No", "Yes"},
    "MultipleLines": {"No", "Yes"},
    "InternetService": {"No", "Yes"},
    "InternetType": {"Cable", "DSL", "Fiber Optic", "No Internet"},
    "OnlineSecurity": {"No", "Yes"},
    "OnlineBackup": {"No", "Yes"},
    "DeviceProtectionPlan": {"No", "Yes"},
    "PremiumTechSupport": {"No", "Yes"},
    "StreamingTV": {"No", "Yes"},
    "StreamingMovies": {"No", "Yes"},
    "StreamingMusic": {"No", "Yes"},
    "UnlimitedData": {"No", "Yes"},
    "Contract": {"Month-to-Month", "One Year", "Two Year"},
    "PaperlessBilling": {"No", "Yes"},
    "PaymentMethod": {"Bank Withdrawal", "Credit Card", "Mailed Check"},
}


@router.post(
    "/bulk-csv",
    response_model=BulkPredictionResponse,
    summary="Predict churn for a batch of customers (CSV upload)",
)
async def predict_bulk_csv(
    request: Request,
    file: UploadFile = File(..., description="CSV file containing customer feature columns."),
    db: Optional[Session] = Depends(get_optional_db),
    predictor: ChurnPredictorService = Depends(get_predictor),
    current_user: CurrentUser = Depends(require_analyst_or_admin),
) -> BulkPredictionResponse:
    """Upload a CSV file of customer records to generate batch churn predictions."""
    filename = (file.filename or "").lower()
    if not filename.endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .csv files are supported for bulk CSV prediction.",
        )

    max_bytes = settings.CSV_MAX_SIZE_MB * 1024 * 1024
    chunks: list[bytes] = []
    total_bytes = 0
    chunk_size = 65536  # 64 KB

    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        total_bytes += len(chunk)
        if total_bytes > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"Uploaded CSV exceeds maximum allowed file size of {settings.CSV_MAX_SIZE_MB} MB.",
            )
        chunks.append(chunk)

    raw_bytes = b"".join(chunks)
    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded CSV file is empty.",
        )

    try:
        df = pd.read_csv(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unable to parse CSV file: {exc}",
        ) from exc

    if df.empty:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded CSV contains headers but zero data rows.",
        )

    if len(df) > settings.CSV_MAX_ROWS:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"CSV exceeds maximum batch limit of {settings.CSV_MAX_ROWS:,} rows per request.",
        )

    # Validate categorical column values while preserving valid missing-value handling
    for col, allowed in ALLOWED_CATEGORICAL_VALUES.items():
        if col in df.columns:
            non_null = df[col].dropna()
            normalized = non_null.apply(lambda v: str(v).strip() if pd.notna(v) else v)
            if col == "Offer":
                normalized = normalized.replace("", "No Offer")
                normalized = normalized.apply(lambda v: "No Offer" if str(v).lower() == "none" else v)
            elif col == "InternetType":
                normalized = normalized.replace("", "No Internet")
                normalized = normalized.apply(lambda v: "No Internet" if str(v).lower() == "none" else v)

            invalid = normalized[~normalized.isin(allowed)]
            if not invalid.empty:
                bad_samples = sorted(list(set(invalid.unique().tolist())))[:5]
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Invalid value(s) {bad_samples} in categorical column '{col}'. Allowed values: {sorted(allowed)}",
                )

    try:
        bulk_result = predictor.predict_dataframe(df)

        if db is not None:
            try:
                cust_repo = CustomerRepository(db)
                pred_repo = PredictionRepository(db)
                audit_repo = AuditRepository(db)
                client_ip = get_client_ip(request)

                pred_dicts = []
                for pred_item in bulk_result.predictions:
                    if pred_item.customer_id and cust_repo.exists(pred_item.customer_id):
                        pred_dicts.append({
                            "customer_id": pred_item.customer_id,
                            "churn_probability": pred_item.churn_probability,
                            "predicted_churn": pred_item.predicted_churn,
                            "risk_category": pred_item.risk_category,
                            "retention_recommendations": pred_item.retention_recommendations,
                            "data_split": "inference",
                        })

                if pred_dicts:
                    pred_repo.save_many(pred_dicts)

                audit_repo.log_prediction_event(
                    action="predict_bulk_csv",
                    customer_id=None,
                    ip_address=client_ip,
                    username=current_user.username,
                    user_agent=request.headers.get("user-agent"),
                    details={
                        "total_rows": len(df),
                        "predicted_churn_count": bulk_result.summary.predicted_churn_count,
                        "persisted_count": len(pred_dicts),
                    },
                )
                db.commit()
            except Exception as exc:
                logger.warning("Database persistence/audit error in predict_bulk_csv (%s)", exc)

        return bulk_result

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
