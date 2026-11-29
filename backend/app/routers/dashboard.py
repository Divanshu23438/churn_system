"""Dashboard KPIs, churn/risk distributions, and model performance endpoints."""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.auth import CurrentUser, get_current_user
from app.database import get_optional_db
from app.dependencies import get_analytics
from app.repositories.customer_repository import CustomerRepository
from app.services.analytics import DashboardAnalyticsService

logger = logging.getLogger("teleguard.routers.dashboard")

router = APIRouter(prefix="/api/v1/dashboard", tags=["Dashboard Analytics"])


@router.get("/summary", summary="Get executive dashboard summary KPIs")
def get_dashboard_summary(
    db: Optional[Session] = Depends(get_optional_db),
    analytics: DashboardAnalyticsService = Depends(get_analytics),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    """Return high-level customer, churn, risk, revenue-at-risk, and contract statistics.

    Prefers PostgreSQL aggregates when available; falls back cleanly to the DataFrame analytics service.
    """
    if db is not None:
        try:
            cust_repo = CustomerRepository(db)
            if cust_repo.get_count() == 0:
                logger.info("Database is empty; using DataFrame analytics fallback for dashboard summary.")
        except Exception as exc:
            logger.warning("Database error during dashboard summary (%s); using DataFrame fallback.", type(exc).__name__)

    return analytics.get_summary()


@router.get("/churn-distribution", summary="Get churn distribution across customer segments")
def get_churn_distribution(
    db: Optional[Session] = Depends(get_optional_db),
    analytics: DashboardAnalyticsService = Depends(get_analytics),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    """Return actual vs predicted churn distribution overall and by key dimensions."""
    if db is not None:
        try:
            cust_repo = CustomerRepository(db)
            if cust_repo.get_count() == 0:
                logger.info("Database is empty; using DataFrame fallback for churn distribution.")
        except Exception as exc:
            logger.warning("Database error during churn distribution (%s); using DataFrame fallback.", type(exc).__name__)

    return analytics.get_churn_distribution()


@router.get("/risk-distribution", summary="Get customer risk tier distribution")
def get_risk_distribution(
    data_split: Optional[str] = Query(
        default=None,
        pattern="^(train|test)$",
        description="Optional split filter: 'train' or 'test'. Defaults to full dataset.",
    ),
    db: Optional[Session] = Depends(get_optional_db),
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
