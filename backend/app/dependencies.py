"""Shared FastAPI dependencies for accessing loaded ML and analytics services."""

from fastapi import HTTPException, Request, status

from app.ml.predictor import ChurnPredictorService
from app.services.analytics import DashboardAnalyticsService


def get_predictor(request: Request) -> ChurnPredictorService:
    """Retrieve the pre-loaded ChurnPredictorService from application state."""
    predictor: ChurnPredictorService | None = getattr(request.app.state, "predictor", None)
    if predictor is None or not predictor.is_loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Churn prediction pipeline is not loaded.",
        )
    return predictor


def get_analytics(request: Request) -> DashboardAnalyticsService:
    """Retrieve the pre-loaded DashboardAnalyticsService from application state."""
    analytics: DashboardAnalyticsService | None = getattr(request.app.state, "analytics", None)
    if analytics is None or not analytics.is_loaded:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Dashboard analytics data is not loaded.",
        )
    return analytics
