"""Customer directory, individual lookup, and model schema metadata endpoints."""

import logging
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.auth import CurrentUser, get_current_user
from app.database import get_optional_db
from app.dependencies import get_analytics, get_predictor
from app.ml.predictor import ChurnPredictorService
from app.repositories.audit_repository import AuditRepository
from app.repositories.customer_repository import CustomerRepository
from app.routers.auth import get_client_ip
from app.services.analytics import DashboardAnalyticsService

logger = logging.getLogger("teleguard.routers.customers")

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
    db: Optional[Session] = Depends(get_optional_db),
    analytics: DashboardAnalyticsService = Depends(get_analytics),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    """Return paginated customer records enriched with model churn probability and recommendations.

    Reads from PostgreSQL via CustomerRepository when database is available and populated;
    falls back cleanly to DataFrame-backed analytics service when database is unpopulated or offline.
    """
    # 1. Attempt database-backed query if session is available
    if db is not None:
        try:
            cust_repo = CustomerRepository(db)
            if cust_repo.get_count() > 0:
                return cust_repo.list_enriched_customers(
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
            else:
                logger.info("Database customer table is empty; using DataFrame analytics fallback.")
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        except Exception as exc:
            logger.warning(
                "Database error during list_customers (%s); activating DataFrame fallback.",
                type(exc).__name__,
            )

    # 2. Controlled DataFrame fallback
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
    request: Request,
    db: Optional[Session] = Depends(get_optional_db),
    analytics: DashboardAnalyticsService = Depends(get_analytics),
    predictor: ChurnPredictorService = Depends(get_predictor),
    current_user: CurrentUser = Depends(get_current_user),
) -> dict:
    """Return full customer profile, model churn prediction, risk tier, retention actions, and TreeSHAP explanation."""
    clean_id = customer_id.strip()

    result = None
    # 1. Attempt database-backed lookup
    if db is not None:
        try:
            cust_repo = CustomerRepository(db)
            result = cust_repo.get_customer_detail_profile(clean_id, predictor=predictor)
        except Exception as exc:
            logger.warning(
                "Database error during get_customer_detail (%s); activating DataFrame fallback.",
                type(exc).__name__,
            )

    # 2. Fall back to DataFrame analytics if not found in DB
    if result is None:
        result = analytics.get_customer_detail(clean_id, predictor=predictor)

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer '{clean_id}' not found in dataset.",
        )

    # 3. Log audit event for customer detail access
    if db is not None:
        try:
            client_ip = get_client_ip(request)
            audit_repo = AuditRepository(db)
            audit_repo.log_customer_change(
                action="customer_detail_access",
                customer_id=clean_id,
                ip_address=client_ip,
                username=current_user.username,
                user_agent=request.headers.get("user-agent"),
                details={"customer_id": clean_id},
            )
            db.commit()
        except Exception as exc:
            logger.warning("Failed to persist audit log for customer detail access (%s)", type(exc).__name__)

    return result
