"""Individual and bulk customer churn prediction endpoints."""

from __future__ import annotations

import io
import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from app.dependencies import get_predictor
from app.ml.predictor import ChurnPredictorService
from app.schemas import (
    BulkPredictionRequest,
    BulkPredictionResponse,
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
) -> PredictionResult:
    """Predict churn probability, churn label, risk tier, and retention actions for one customer."""
    return predictor.predict_single(payload)


@router.post(
    "/bulk",
    response_model=BulkPredictionResponse,
    summary="Predict churn for a batch of customers (JSON)",
)
def predict_bulk_json(
    payload: BulkPredictionRequest,
    predictor: ChurnPredictorService = Depends(get_predictor),
) -> BulkPredictionResponse:
    """Predict churn probabilities and risk distribution for a JSON array of customers."""
    return predictor.predict_bulk(payload.customers)


@router.post(
    "/bulk-csv",
    response_model=BulkPredictionResponse,
    summary="Predict churn for a batch of customers (CSV upload)",
)
async def predict_bulk_csv(
    file: UploadFile = File(..., description="CSV file containing customer feature columns."),
    predictor: ChurnPredictorService = Depends(get_predictor),
) -> BulkPredictionResponse:
    """Upload a CSV file of customer records to generate batch churn predictions."""
    filename = (file.filename or "").lower()
    if not filename.endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .csv files are supported for bulk CSV prediction.",
        )

    raw_bytes = await file.read()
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

    if len(df) > 10000:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="CSV exceeds maximum batch limit of 10,000 rows per request.",
        )

    try:
        return predictor.predict_dataframe(df)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
