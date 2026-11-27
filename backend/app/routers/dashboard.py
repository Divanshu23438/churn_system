"""Dashboard KPIs, churn/risk distributions, and model performance endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth import CurrentUser, get_current_user
from app.dependencies import get_analytics
from app.services.analytics import DashboardAnalyticsService

router = APIRouter(prefix="/api/v1/dashboard", tags=["Dashboard Analytics"])


@router.get("/summary", summary="Get executive dashboard summary KPIs")
def get_dashboard_summary(
    analytics: DashboardAnalyticsService = Depends(get_analytics),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    """Return high-level customer, churn, risk, revenue-at-risk, and contract statistics."""
    return analytics.get_summary()


@router.get("/churn-distribution", summary="Get churn distribution across customer segments")
def get_churn_distribution(
    analytics: DashboardAnalyticsService = Depends(get_analytics),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    """Return actual vs predicted churn distribution overall and by key dimensions."""
    return analytics.get_churn_distribution()


@router.get("/risk-distribution", summary="Get customer risk tier distribution")
def get_risk_distribution(
    data_split: Optional[str] = Query(
        default=None,
        pattern="^(train|test)$",
        description="Optional split filter: 'train' or 'test'. Defaults to full dataset.",
    ),
    analytics: DashboardAnalyticsService = Depends(get_analytics),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    """Return customer counts, churn rates, and revenue grouped by Low/Medium/High Risk."""
    try:
        return analytics.get_risk_distribution(data_split=data_split)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.get("/model-performance", summary="Get XGBoost model evaluation metrics")
def get_model_performance(
    analytics: DashboardAnalyticsService = Depends(get_analytics),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    """Return held-out test set metrics, confusion matrix, threshold sweep, and feature importances."""
    return analytics.get_model_performance()


@router.get("/recommendations", summary="Get aggregated retention recommendations and playbooks")
def get_recommendations(
    analytics: DashboardAnalyticsService = Depends(get_analytics),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    """Return aggregated retention recommendations, playbooks, and targeted revenue exposure."""
    return analytics.get_recommendations_summary()

