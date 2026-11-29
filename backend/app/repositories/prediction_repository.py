"""Prediction repository for managing customer churn prediction history and batch records."""

from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional, Set, Union
import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, joinedload

from app.models.customer import CustomerPrediction

logger = logging.getLogger("teleguard.repository.prediction")

VALID_RISK_CATEGORIES: Set[str] = {"Low Risk", "Medium Risk", "High Risk"}


class InvalidPredictionError(ValueError):
    """Raised when prediction values violate probability, binary churn, or tier constraints."""
    pass


class PredictionNotFoundError(ValueError):
    """Raised when a specific prediction record is not found."""
    pass


class PredictionRepository:
    """Encapsulates database operations for CustomerPrediction historical entities."""

    ALLOWED_SORT_FIELDS: Set[str] = {
        "predicted_at",
        "churn_probability",
        "predicted_churn",
        "risk_category",
        "customer_id",
        "data_split",
    }

    def __init__(self, session: Session) -> None:
        self.session = session

    def save_prediction(
        self,
        customer_id: str,
        churn_probability: float,
        predicted_churn: int,
        risk_category: str,
        retention_recommendations: Union[str, List[str]],
        data_split: str = "inference",
        prediction_id: Optional[Union[uuid.UUID, str]] = None,
        predicted_at: Optional[datetime] = None,
    ) -> CustomerPrediction:
        """Persist a single customer prediction snapshot with domain constraint validation."""
        if not customer_id or not str(customer_id).strip():
            raise InvalidPredictionError("customer_id is required.")

        clean_cid = str(customer_id).strip()

        # Validate probability range
        if churn_probability < 0.0 or churn_probability > 1.0:
            raise InvalidPredictionError(
                f"churn_probability must be between 0.0 and 1.0; received {churn_probability}."
            )

        # Validate predicted churn flag
        if predicted_churn not in (0, 1):
            raise InvalidPredictionError(
                f"predicted_churn must be 0 or 1; received {predicted_churn}."
            )

        # Validate risk category
        clean_risk = risk_category.strip() if risk_category else ""
        if clean_risk not in VALID_RISK_CATEGORIES:
            raise InvalidPredictionError(
                f"risk_category must be one of {VALID_RISK_CATEGORIES}; received '{risk_category}'."
            )

        # Normalize recommendations string
        if isinstance(retention_recommendations, list):
            recommendations_str = " | ".join(str(r).strip() for r in retention_recommendations if str(r).strip())
        else:
            recommendations_str = str(retention_recommendations).strip()

        # Generate or convert UUID
        pred_uuid = (
            uuid.UUID(str(prediction_id)) if prediction_id else uuid.uuid4()
        )
        timestamp = predicted_at or datetime.now(timezone.utc)

        prediction = CustomerPrediction(
            id=pred_uuid,
            customer_id=clean_cid,
            data_split=data_split or "inference",
            churn_probability=float(churn_probability),
            predicted_churn=int(predicted_churn),
            risk_category=clean_risk,
            retention_recommendations=recommendations_str,
            predicted_at=timestamp,
        )

        self.session.add(prediction)
        self.session.flush()
        return prediction

    def get_by_id(self, prediction_id: Union[uuid.UUID, str]) -> Optional[CustomerPrediction]:
        """Fetch a specific prediction by UUID."""
        if isinstance(prediction_id, str):
            try:
                prediction_id = uuid.UUID(prediction_id)
            except ValueError:
                return None
        stmt = select(CustomerPrediction).where(CustomerPrediction.id == prediction_id)
        return self.session.execute(stmt).scalar_one_or_none()

    def get_latest_by_customer_id(self, customer_id: str) -> Optional[CustomerPrediction]:
        """Fetch the most recent prediction recorded for a customer."""
        if not customer_id:
            return None
        stmt = (
            select(CustomerPrediction)
            .where(CustomerPrediction.customer_id == customer_id.strip())
            .order_by(CustomerPrediction.predicted_at.desc())
            .limit(1)
        )
        return self.session.execute(stmt).scalar_one_or_none()

    def get_history_by_customer_id(
        self,
        customer_id: str,
        limit: int = 50,
    ) -> List[CustomerPrediction]:
        """Fetch historical predictions for a customer, newest first."""
        if not customer_id:
            return []
        safe_limit = min(max(1, limit), 200)
        stmt = (
            select(CustomerPrediction)
            .where(CustomerPrediction.customer_id == customer_id.strip())
            .order_by(CustomerPrediction.predicted_at.desc())
            .limit(safe_limit)
        )
        return list(self.session.execute(stmt).scalars().all())

    def list_predictions(
        self,
        page: int = 1,
        page_size: int = 20,
        customer_id: Optional[str] = None,
        predicted_churn: Optional[int] = None,
        risk_category: Optional[str] = None,
        data_split: Optional[str] = None,
        min_probability: Optional[float] = None,
        max_probability: Optional[float] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        sort_by: str = "predicted_at",
        sort_order: str = "desc",
    ) -> Dict[str, Any]:
        """Return paginated predictions with filtering and sorting."""
        safe_page = max(1, page)
        safe_page_size = min(max(1, page_size), 200)

        stmt = select(CustomerPrediction)
        stmt = self._apply_filters(
            stmt,
            customer_id=customer_id,
            predicted_churn=predicted_churn,
            risk_category=risk_category,
            data_split=data_split,
            min_probability=min_probability,
            max_probability=max_probability,
            start_date=start_date,
            end_date=end_date,
        )

        count_stmt = select(func.count(CustomerPrediction.id))
        count_stmt = self._apply_filters(
            count_stmt,
            customer_id=customer_id,
            predicted_churn=predicted_churn,
            risk_category=risk_category,
            data_split=data_split,
            min_probability=min_probability,
            max_probability=max_probability,
            start_date=start_date,
            end_date=end_date,
        )
        total_items = self.session.execute(count_stmt).scalar() or 0
        total_pages = max(1, (total_items + safe_page_size - 1) // safe_page_size)

        sort_field = sort_by.strip().lower() if sort_by else "predicted_at"
        if sort_field not in self.ALLOWED_SORT_FIELDS:
            sort_field = "predicted_at"

        sort_col = getattr(CustomerPrediction, sort_field)
        if sort_order.lower() == "asc":
            stmt = stmt.order_by(sort_col.asc())
        else:
            stmt = stmt.order_by(sort_col.desc())

        offset = (safe_page - 1) * safe_page_size
        stmt = stmt.offset(offset).limit(safe_page_size)

        items = list(self.session.execute(stmt).scalars().all())

        return {
            "page": safe_page,
            "page_size": safe_page_size,
            "total_items": total_items,
            "total_pages": total_pages,
            "items": items,
        }

    def save_many(
        self,
        predictions_data: List[Dict[str, Any]],
        batch_size: int = 500,
    ) -> Dict[str, int]:
        """Persist a batch of prediction records in chunks with validation."""
        if not predictions_data:
            return {"inserted": 0, "total": 0}

        inserted_count = 0
        total = len(predictions_data)

        for i in range(0, total, batch_size):
            chunk = predictions_data[i : i + batch_size]
            for row in chunk:
                cid = str(row.get("customer_id") or row.get("CustomerID") or "").strip()
                prob = float(row.get("churn_probability") or row.get("Churn_Probability") or 0.0)
                pred_churn = int(row.get("predicted_churn") or row.get("Predicted_Churn") or 0)
                risk = str(row.get("risk_category") or row.get("Risk_Category") or "").strip()
                recs = row.get("retention_recommendations") or row.get("Retention_Recommendation") or ""
                split = str(row.get("data_split") or row.get("DataSplit") or "inference").strip()
                pred_id = row.get("id")
                pred_at = row.get("predicted_at")

                self.save_prediction(
                    customer_id=cid,
                    churn_probability=prob,
                    predicted_churn=pred_churn,
                    risk_category=risk,
                    retention_recommendations=recs,
                    data_split=split,
                    prediction_id=pred_id,
                    predicted_at=pred_at,
                )
                inserted_count += 1

            self.session.flush()

        return {"inserted": inserted_count, "total": total}

    def delete_by_customer_id(self, customer_id: str) -> int:
        """Delete all predictions for a customer."""
        if not customer_id:
            return 0
        stmt = delete(CustomerPrediction).where(
            CustomerPrediction.customer_id == customer_id.strip()
        )
        result = self.session.execute(stmt)
        self.session.flush()
        return result.rowcount or 0

    def _apply_filters(
        self,
        stmt: Any,
        customer_id: Optional[str] = None,
        predicted_churn: Optional[int] = None,
        risk_category: Optional[str] = None,
        data_split: Optional[str] = None,
        min_probability: Optional[float] = None,
        max_probability: Optional[float] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Any:
        """Apply prediction filters to a SELECT statement."""
        if customer_id:
            stmt = stmt.where(CustomerPrediction.customer_id == customer_id.strip())
        if predicted_churn is not None:
            stmt = stmt.where(CustomerPrediction.predicted_churn == predicted_churn)
        if risk_category:
            stmt = stmt.where(CustomerPrediction.risk_category == risk_category.strip())
        if data_split:
            stmt = stmt.where(CustomerPrediction.data_split == data_split.strip())
        if min_probability is not None:
            stmt = stmt.where(CustomerPrediction.churn_probability >= min_probability)
        if max_probability is not None:
            stmt = stmt.where(CustomerPrediction.churn_probability <= max_probability)
        if start_date is not None:
            stmt = stmt.where(CustomerPrediction.predicted_at >= start_date)
        if end_date is not None:
            stmt = stmt.where(CustomerPrediction.predicted_at <= end_date)
        return stmt
