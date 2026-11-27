"""Individual and bulk customer churn prediction endpoints."""

from __future__ import annotations

import io
import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.auth import CurrentUser, require_analyst_or_admin
from app.config import settings
from app.dependencies import get_predictor
from app.ml.predictor import ChurnPredictorService
from app.ml.report_generator import generate_churn_report_data
from app.schemas import (
    BulkPredictionRequest,
    BulkPredictionResponse,
    ChurnReportRequest,
    ChurnReportResponse,
    CustomerFeaturesInput,
    PredictionResult,
)

router = APIRouter(prefix="/api/v1/predict", tags=["Predictions"])


@router.post(
    "",
    response_model=PredictionResult,
    summary="Predict churn for an individual customer",
)
def predict_individual(
    payload: CustomerFeaturesInput,
    predictor: ChurnPredictorService = Depends(get_predictor),
    current_user: CurrentUser = Depends(require_analyst_or_admin),
) -> PredictionResult:
    """Predict churn probability, churn label, risk tier, and retention actions for one customer."""
    return predictor.predict_single(payload)


@router.post(
    "/report",
    response_model=ChurnReportResponse,
    summary="Generate complete customer churn prediction and audit report",
)
def generate_report(
    payload: ChurnReportRequest,
    predictor: ChurnPredictorService = Depends(get_predictor),
    current_user: CurrentUser = Depends(require_analyst_or_admin),
) -> ChurnReportResponse:
    """Run model inference with TreeSHAP explainability and package a full audit report."""
    prediction = predictor.predict_single(payload.customer)
    model_name = "XGBoost Classifier"
    return generate_churn_report_data(
        customer=payload.customer,
        prediction=prediction,
        model_name=model_name,
    )


@router.post(
    "/bulk",
    response_model=BulkPredictionResponse,
    summary="Predict churn for a batch of customers (JSON)",
)
def predict_bulk_json(
    payload: BulkPredictionRequest,
    predictor: ChurnPredictorService = Depends(get_predictor),
    current_user: CurrentUser = Depends(require_analyst_or_admin),
) -> BulkPredictionResponse:
    """Predict churn probabilities and risk distribution for a JSON array of customers."""
    return predictor.predict_bulk(payload.customers)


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
    file: UploadFile = File(..., description="CSV file containing customer feature columns."),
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
            # Normalize strings for comparison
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
        return predictor.predict_dataframe(df)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
