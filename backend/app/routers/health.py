"""Root and health check endpoints."""

from fastapi import APIRouter, Depends

from app.config import API_TITLE, API_VERSION
from app.dependencies import get_analytics, get_predictor
from app.ml.predictor import ChurnPredictorService
from app.schemas import HealthResponse
from app.services.analytics import DashboardAnalyticsService

router = APIRouter(tags=["Health"])


@router.get("/", summary="API root overview")
def read_root() -> dict:
    """Return service identification and interactive documentation links."""
    return {
        "service": API_TITLE,
        "version": API_VERSION,
        "swagger_ui": "/docs",
        "redoc": "/redoc",
        "openapi_schema": "/openapi.json",
        "health": "/health",
    }


@router.get("/health", response_model=HealthResponse, summary="Service health check")
@router.get("/api/v1/health", response_model=HealthResponse, include_in_schema=False)
def health_check(
    predictor: ChurnPredictorService = Depends(get_predictor),
    analytics: DashboardAnalyticsService = Depends(get_analytics),
) -> HealthResponse:
    """Verify the pre-trained model pipeline and dataset analytics are loaded."""
    total_customers = int(len(analytics.predictions_df)) if analytics.predictions_df is not None else 0
    return HealthResponse(
        status="healthy",
        model_loaded=predictor.is_loaded,
        dataset_loaded=analytics.is_loaded,
        model_type=str(predictor.metadata.get("model", "XGBClassifier")),
        threshold=predictor.threshold,
        total_dataset_customers=total_customers,
        trained_at_utc=str(predictor.metadata.get("trained_at_utc", "")),
    )
