"""Customer directory, individual lookup, and model schema metadata endpoints."""

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth import CurrentUser, get_current_user
from app.dependencies import get_analytics, get_predictor
from app.ml.predictor import ChurnPredictorService
from app.services.analytics import DashboardAnalyticsService

router = APIRouter(prefix="/api/v1", tags=["Customers & Metadata"])


@router.get("/customers", summary="List customers with churn predictions and filtering")
def list_customers(
    page: int = Query(default=1, ge=1, description="Page number (1-indexed)."),
    page_size: int = Query(default=20, ge=1, le=200, description="Items per page (1-200)."),
    risk_category: Optional[Literal["Low Risk", "Medium Risk", "High Risk"]] = Query(
        default=None,
        description="Filter by risk category.",
    ),
    predicted_churn: Optional[int] = Query(
        default=None,
        ge=0,
        le=1,
        description="Filter by predicted churn (0 or 1).",
    ),
    actual_churn: Optional[int] = Query(
        default=None,
        ge=0,
        le=1,
        description="Filter by actual dataset churn label (0 or 1).",
    ),
    contract: Optional[Literal["Month-to-Month", "One Year", "Two Year"]] = Query(
        default=None,
        description="Filter by contract type.",
    ),
    search: Optional[str] = Query(
        default=None,
        min_length=1,
        description="Case-insensitive substring search on CustomerID.",
    ),
    sort_by: Literal[
        "Churn_Probability",
        "MonthlyCharge",
        "TenureinMonths",
        "Age",
        "CustomerID",
        "CLTV",
    ] = Query(default="Churn_Probability"),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    analytics: DashboardAnalyticsService = Depends(get_analytics),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    """Return paginated customer records enriched with model churn probability and recommendations."""
    try:
        return analytics.list_customers(
            page=page,
            page_size=page_size,
            risk_category=risk_category,
            predicted_churn=predicted_churn,
            actual_churn=actual_churn,
            contract=contract,
            search=search,
            sort_by=sort_by,
            sort_order=sort_order,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.get("/customers/metadata", summary="Get model feature schema and valid input options")
def get_metadata(
    predictor: ChurnPredictorService = Depends(get_predictor),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    """Return trained model metadata, threshold, feature list, and allowed category options."""
    return predictor.metadata


@router.get("/customers/{customer_id}", summary="Get detailed profile and churn analysis for a customer")
def get_customer_detail(
    customer_id: str,
    analytics: DashboardAnalyticsService = Depends(get_analytics),
    predictor: ChurnPredictorService = Depends(get_predictor),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    """Return full raw customer profile, model churn prediction, risk tier, retention actions, and TreeSHAP explanation."""
    customer = analytics.get_customer_detail(customer_id, predictor=predictor)
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer '{customer_id}' not found in dataset.",
        )
    return customer
