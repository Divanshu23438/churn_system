"""Customer repository for customer profile lookups, filtering, pagination, and bulk upsert."""

from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional, Set, Union

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, selectinload

from app.models.customer import Customer

logger = logging.getLogger("teleguard.repository.customer")


class CustomerNotFoundError(ValueError):
    """Raised when a customer identifier is not found in the database."""
    pass


class DuplicateCustomerError(ValueError):
    """Raised when attempting to create a customer with an existing customer_id."""
    pass


class CustomerRepository:
    """Encapsulates database operations for Customer profile entities."""

    # Allowed sorting fields to prevent arbitrary query injection
    ALLOWED_SORT_FIELDS: Set[str] = {
        "customer_id",
        "gender",
        "age",
        "tenure_months",
        "contract",
        "internet_type",
        "payment_method",
        "monthly_charge",
        "total_charges",
        "total_revenue",
        "satisfaction_score",
        "cltv",
        "created_at",
        "updated_at",
    }

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_customer_id(
        self,
        customer_id: str,
        include_predictions: bool = False,
    ) -> Optional[Customer]:
        """Fetch a single customer by customer_id string (e.g. '7590-VHVEG')."""
        if not customer_id or not isinstance(customer_id, str):
            return None
        clean_id = customer_id.strip()
        stmt = select(Customer).where(Customer.customer_id == clean_id)
        if include_predictions:
            stmt = stmt.options(selectinload(Customer.predictions))
        return self.session.execute(stmt).scalar_one_or_none()

    def get_by_id(
        self,
        customer_id: str,
        include_predictions: bool = False,
    ) -> Optional[Customer]:
        """Alias for get_by_customer_id."""
        return self.get_by_customer_id(customer_id, include_predictions=include_predictions)

    def exists(self, customer_id: str) -> bool:
        """Check if a customer exists by customer_id."""
        if not customer_id:
            return False
        stmt = select(func.count(Customer.customer_id)).where(
            Customer.customer_id == customer_id.strip()
        )
        return (self.session.execute(stmt).scalar() or 0) > 0

    def get_count(
        self,
        search: Optional[str] = None,
        churn_label: Optional[str] = None,
        customer_status: Optional[str] = None,
        contract: Optional[str] = None,
        internet_type: Optional[str] = None,
    ) -> int:
        """Return total customer count matching optional filter criteria."""
        stmt = select(func.count(Customer.customer_id))
        stmt = self._apply_filters(
            stmt,
            search=search,
            churn_label=churn_label,
            customer_status=customer_status,
            contract=contract,
            internet_type=internet_type,
        )
        return self.session.execute(stmt).scalar() or 0

    def create(self, customer_data: Union[Dict[str, Any], Customer]) -> Customer:
        """Create and persist a new customer entity."""
        if isinstance(customer_data, Customer):
            customer = customer_data
        else:
            cid = customer_data.get("customer_id")
            if not cid or not str(cid).strip():
                raise ValueError("customer_id is required and cannot be empty.")
            clean_cid = str(cid).strip()
            if self.exists(clean_cid):
                raise DuplicateCustomerError(f"Customer '{clean_cid}' already exists.")
            data = dict(customer_data)
            data["customer_id"] = clean_cid
            customer = Customer(**data)

        self.session.add(customer)
        self.session.flush()
        return customer

    def update(
        self,
        customer_id: str,
        update_data: Dict[str, Any],
    ) -> Optional[Customer]:
        """Update an existing customer's attributes."""
        customer = self.get_by_customer_id(customer_id)
        if customer is None:
            return None

        # Exclude primary key and created_at from mutation
        immutable_keys = {"customer_id", "created_at"}
        for key, val in update_data.items():
            if key not in immutable_keys and hasattr(customer, key):
                setattr(customer, key, val)

        customer.updated_at = datetime.now(timezone.utc)
        self.session.flush()
        return customer

    def delete(self, customer_id: str) -> bool:
        """Delete a customer record (cascades to predictions via foreign key)."""
        customer = self.get_by_customer_id(customer_id)
        if customer is None:
            return False
        self.session.delete(customer)
        self.session.flush()
        return True

    def list_customers(
        self,
        page: int = 1,
        page_size: int = 20,
        search: Optional[str] = None,
        churn_label: Optional[str] = None,
        customer_status: Optional[str] = None,
        contract: Optional[str] = None,
        internet_type: Optional[str] = None,
        min_tenure: Optional[int] = None,
        max_tenure: Optional[int] = None,
        min_monthly_charge: Optional[float] = None,
        max_monthly_charge: Optional[float] = None,
        sort_by: str = "customer_id",
        sort_order: str = "asc",
        include_predictions: bool = False,
    ) -> Dict[str, Any]:
        """Return paginated customer records with search, filtering, and sorting."""
        safe_page = max(1, page)
        safe_page_size = min(max(1, page_size), 200)

        # Base query for items
        stmt = select(Customer)
        if include_predictions:
            stmt = stmt.options(selectinload(Customer.predictions))

        # Filter application
        stmt = self._apply_filters(
            stmt,
            search=search,
            churn_label=churn_label,
            customer_status=customer_status,
            contract=contract,
            internet_type=internet_type,
            min_tenure=min_tenure,
            max_tenure=max_tenure,
            min_monthly_charge=min_monthly_charge,
            max_monthly_charge=max_monthly_charge,
        )

        # Total count query using the same filters
        count_stmt = select(func.count(Customer.customer_id))
        count_stmt = self._apply_filters(
            count_stmt,
            search=search,
            churn_label=churn_label,
            customer_status=customer_status,
            contract=contract,
            internet_type=internet_type,
            min_tenure=min_tenure,
            max_tenure=max_tenure,
            min_monthly_charge=min_monthly_charge,
            max_monthly_charge=max_monthly_charge,
        )
        total_items = self.session.execute(count_stmt).scalar() or 0
        total_pages = max(1, (total_items + safe_page_size - 1) // safe_page_size)

        # Sorting
        sort_field = sort_by.strip().lower() if sort_by else "customer_id"
        if sort_field not in self.ALLOWED_SORT_FIELDS:
            sort_field = "customer_id"

        sort_col = getattr(Customer, sort_field)
        if sort_order.lower() == "desc":
            stmt = stmt.order_by(sort_col.desc())
        else:
            stmt = stmt.order_by(sort_col.asc())

        # Pagination window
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

    def get_aggregates(self) -> Dict[str, Any]:
        """Compute summary aggregates across all customers."""
        stmt = select(
            func.count(Customer.customer_id).label("total_customers"),
            func.avg(Customer.monthly_charge).label("avg_monthly_charge"),
            func.sum(Customer.total_revenue).label("total_revenue"),
            func.avg(Customer.tenure_months).label("avg_tenure"),
            func.count(Customer.customer_id).filter(Customer.churn_label == "Yes").label("churned_count"),
        )
        row = self.session.execute(stmt).one()
        return {
            "total_customers": int(row.total_customers or 0),
            "avg_monthly_charge": round(float(row.avg_monthly_charge or 0.0), 2),
            "total_revenue": round(float(row.total_revenue or 0.0), 2),
            "avg_tenure_months": round(float(row.avg_tenure or 0.0), 1),
            "churned_count": int(row.churned_count or 0),
        }

    def upsert_many(
        self,
        customers_data: List[Dict[str, Any]],
        batch_size: int = 500,
    ) -> Dict[str, int]:
        """Upsert a list of customer records in batches.

        Idempotent: inserts new customers and updates existing records.
        Returns counts of inserted and updated rows.
        """
        if not customers_data:
            return {"inserted": 0, "updated": 0, "total": 0}

        inserted_count = 0
        updated_count = 0
        total = len(customers_data)

        for i in range(0, total, batch_size):
            chunk = customers_data[i : i + batch_size]
            chunk_ids = [str(c["customer_id"]).strip() for c in chunk if "customer_id" in c]
            if not chunk_ids:
                continue

            # Query existing IDs in chunk
            stmt = select(Customer.customer_id).where(Customer.customer_id.in_(chunk_ids))
            existing_ids = set(self.session.execute(stmt).scalars().all())

            for row_dict in chunk:
                cid = str(row_dict["customer_id"]).strip()
                clean_data = dict(row_dict)
                clean_data["customer_id"] = cid

                if cid in existing_ids:
                    # Update existing customer
                    self.update(cid, clean_data)
                    updated_count += 1
                else:
                    # Insert new customer
                    customer = Customer(**clean_data)
                    self.session.add(customer)
                    existing_ids.add(cid)
                    inserted_count += 1

            self.session.flush()

        return {
            "inserted": inserted_count,
            "updated": updated_count,
            "total": total,
        }

    def _apply_filters(
        self,
        stmt: Any,
        search: Optional[str] = None,
        churn_label: Optional[str] = None,
        customer_status: Optional[str] = None,
        contract: Optional[str] = None,
        internet_type: Optional[str] = None,
        min_tenure: Optional[int] = None,
        max_tenure: Optional[int] = None,
        min_monthly_charge: Optional[float] = None,
        max_monthly_charge: Optional[float] = None,
    ) -> Any:
        """Apply common filter predicates to a SELECT statement."""
        if search and search.strip():
            stmt = stmt.where(Customer.customer_id.ilike(f"%{search.strip()}%"))
        if churn_label:
            stmt = stmt.where(Customer.churn_label == churn_label.strip())
        if customer_status:
            stmt = stmt.where(Customer.customer_status == customer_status.strip())
        if contract:
            stmt = stmt.where(Customer.contract == contract.strip())
        if internet_type:
            stmt = stmt.where(Customer.internet_type == internet_type.strip())
        if min_tenure is not None:
            stmt = stmt.where(Customer.tenure_months >= min_tenure)
        if max_tenure is not None:
            stmt = stmt.where(Customer.tenure_months <= max_tenure)
        if min_monthly_charge is not None:
            stmt = stmt.where(Customer.monthly_charge >= min_monthly_charge)
        if max_monthly_charge is not None:
            stmt = stmt.where(Customer.monthly_charge <= max_monthly_charge)
        return stmt

    def list_enriched_customers(
        self,
        page: int = 1,
        page_size: int = 20,
        risk_category: Optional[str] = None,
        predicted_churn: Optional[int] = None,
        actual_churn: Optional[int] = None,
        contract: Optional[str] = None,
        search: Optional[str] = None,
        sort_by: str = "Churn_Probability",
        sort_order: str = "desc",
    ) -> Dict[str, Any]:
        """Return paginated customer records enriched with their latest churn prediction."""
        from app.models.customer import CustomerPrediction

        allowed_sort = {
            "Churn_Probability",
            "MonthlyCharge",
            "TenureinMonths",
            "Age",
            "CustomerID",
            "CLTV",
        }
        if sort_by not in allowed_sort:
            raise ValueError(f"sort_by must be one of {sorted(allowed_sort)}")

        safe_page = max(1, page)
        safe_page_size = min(max(1, page_size), 200)

        # Subquery finding the deterministic latest prediction per customer using row_number window function
        ranked_preds = (
            select(
                CustomerPrediction.id.label("pred_id"),
                CustomerPrediction.customer_id.label("pred_customer_id"),
                func.row_number()
                .over(
                    partition_by=CustomerPrediction.customer_id,
                    order_by=[
                        CustomerPrediction.predicted_at.desc(),
                        CustomerPrediction.id.desc(),
                    ],
                )
                .label("rn"),
            )
            .subquery()
        )
        latest_pred_subq = (
            select(ranked_preds.c.pred_id, ranked_preds.c.pred_customer_id)
            .where(ranked_preds.c.rn == 1)
            .subquery()
        )

        base_stmt = (
            select(Customer, CustomerPrediction)
            .outerjoin(latest_pred_subq, Customer.customer_id == latest_pred_subq.c.pred_customer_id)
            .outerjoin(CustomerPrediction, CustomerPrediction.id == latest_pred_subq.c.pred_id)
        )
        count_stmt = (
            select(func.count(Customer.customer_id))
            .outerjoin(latest_pred_subq, Customer.customer_id == latest_pred_subq.c.pred_customer_id)
            .outerjoin(CustomerPrediction, CustomerPrediction.id == latest_pred_subq.c.pred_id)
        )

        # Apply search and contract filters
        if search and search.strip():
            clause = Customer.customer_id.ilike(f"%{search.strip()}%")
            base_stmt = base_stmt.where(clause)
            count_stmt = count_stmt.where(clause)

        if contract:
            clause = Customer.contract == contract.strip()
            base_stmt = base_stmt.where(clause)
            count_stmt = count_stmt.where(clause)

        if actual_churn is not None:
            expected_label = "Yes" if actual_churn == 1 else "No"
            clause = Customer.churn_label == expected_label
            base_stmt = base_stmt.where(clause)
            count_stmt = count_stmt.where(clause)

        if risk_category:
            clause = CustomerPrediction.risk_category == risk_category.strip()
            base_stmt = base_stmt.where(clause)
            count_stmt = count_stmt.where(clause)

        if predicted_churn is not None:
            clause = CustomerPrediction.predicted_churn == predicted_churn
            base_stmt = base_stmt.where(clause)
            count_stmt = count_stmt.where(clause)

        total_items = self.session.execute(count_stmt).scalar() or 0
        total_pages = max(1, (total_items + safe_page_size - 1) // safe_page_size)

        # Apply sorting
        sort_col_map = {
            "Churn_Probability": func.coalesce(CustomerPrediction.churn_probability, 0.0),
            "MonthlyCharge": Customer.monthly_charge,
            "TenureinMonths": Customer.tenure_months,
            "Age": Customer.age,
            "CustomerID": Customer.customer_id,
            "CLTV": func.coalesce(Customer.cltv, 0),
        }
        sort_col = sort_col_map[sort_by]
        if sort_order.lower() == "asc":
            base_stmt = base_stmt.order_by(sort_col.asc(), Customer.customer_id.asc())
        else:
            base_stmt = base_stmt.order_by(sort_col.desc(), Customer.customer_id.asc())

        offset = (safe_page - 1) * safe_page_size
        base_stmt = base_stmt.offset(offset).limit(safe_page_size)

        rows = self.session.execute(base_stmt).all()

        items = []
        for cust, pred in rows:
            recs: List[str] = []
            if pred and pred.retention_recommendations:
                recs = [r.strip() for r in str(pred.retention_recommendations).split("|") if r.strip()]

            items.append({
                "customer_id": str(cust.customer_id),
                "data_split": str(pred.data_split if pred else "inference"),
                "gender": str(cust.gender),
                "age": int(cust.age),
                "tenure_months": int(cust.tenure_months),
                "contract": str(cust.contract),
                "internet_type": str(cust.internet_type or "No Internet"),
                "payment_method": str(cust.payment_method),
                "monthly_charge": round(float(cust.monthly_charge), 2),
                "actual_churn": 1 if cust.churn_label == "Yes" else 0,
                "churn_probability": round(float(pred.churn_probability), 6) if pred else 0.0,
                "predicted_churn": int(pred.predicted_churn) if pred else 0,
                "risk_category": str(pred.risk_category if pred else "Low Risk"),
                "retention_recommendations": recs,
            })

        return {
            "page": safe_page,
            "page_size": safe_page_size,
            "total_items": total_items,
            "total_pages": total_pages,
            "items": items,
        }

    def get_customer_detail_profile(
        self,
        customer_id: str,
        predictor: Optional[Any] = None,
    ) -> Optional[Dict[str, Any]]:
        """Return complete customer profile, latest prediction, and TreeSHAP explainability."""
        import pandas as pd

        customer = self.get_by_customer_id(customer_id, include_predictions=True)
        if customer is None:
            return None

        clean_id = str(customer.customer_id).strip()

        # Database to PascalCase feature name mapping
        db_to_pascal = {
            "customer_id": "CustomerID",
            "gender": "Gender",
            "age": "Age",
            "under_30": "Under30",
            "senior_citizen": "SeniorCitizen",
            "married": "Married",
            "dependents": "Dependents",
            "number_of_dependents": "NumberofDependents",
            "referred_a_friend": "ReferredaFriend",
            "number_of_referrals": "Number_of_Referrals",
            "tenure_months": "TenureinMonths",
            "offer": "Offer",
            "phone_service": "PhoneService",
            "avg_monthly_long_distance_charges": "AvgMonthlyLongDistanceCharges",
            "multiple_lines": "MultipleLines",
            "internet_service": "InternetService",
            "internet_type": "InternetType",
            "avg_monthly_gb_download": "AvgMonthlyGBDownload",
            "online_security": "OnlineSecurity",
            "online_backup": "OnlineBackup",
            "device_protection_plan": "DeviceProtectionPlan",
            "premium_tech_support": "PremiumTechSupport",
            "streaming_tv": "StreamingTV",
            "streaming_movies": "StreamingMovies",
            "streaming_music": "StreamingMusic",
            "unlimited_data": "UnlimitedData",
            "contract": "Contract",
            "paperless_billing": "PaperlessBilling",
            "payment_method": "PaymentMethod",
            "monthly_charge": "MonthlyCharge",
            "total_charges": "TotalCharges",
            "total_refunds": "TotalRefunds",
            "total_extra_data_charges": "TotalExtraDataCharges",
            "total_long_distance_charges": "TotalLongDistanceCharges",
            "total_revenue": "TotalRevenue",
            "customer_status": "CustomerStatus",
            "churn_label": "ChurnLabel",
            "churn_category": "ChurnCategory",
            "churn_reason": "ChurnReason",
            "cltv": "CLTV",
            "country": "Country",
            "state": "State",
            "city": "City",
            "zip_code": "ZipCode",
            "latitude": "Latitude",
            "longitude": "Longitude",
        }

        # Build raw attribute profile with both database column names and PascalCase aliases
        col_names = [col.name for col in Customer.__table__.columns if col.name not in ("created_at", "updated_at")]
        profile: Dict[str, Any] = {}
        pascal_profile: Dict[str, Any] = {}
        for col_name in col_names:
            val = getattr(customer, col_name)
            profile[col_name] = val
            pascal_name = db_to_pascal.get(col_name)
            if pascal_name:
                profile[pascal_name] = val
                pascal_profile[pascal_name] = val

        # Latest prediction
        pred = None
        if customer.predictions:
            pred = sorted(customer.predictions, key=lambda p: (p.predicted_at, str(p.id)), reverse=True)[0]

        recs: List[str] = []
        if pred and pred.retention_recommendations:
            recs = [r.strip() for r in str(pred.retention_recommendations).split("|") if r.strip()]

        # TreeSHAP instance explainability if predictor is available
        feature_contributions = []
        if predictor is not None and getattr(predictor, "is_loaded", False):
            try:
                from app.ml.preprocessing import prepare_inference_features

                inst_df = pd.DataFrame([pascal_profile])
                feat_df = prepare_inference_features(inst_df)
                feature_contributions = [
                    c.model_dump()
                    for c in predictor.explain_instance(feat_df, top_k=6, raw_instance=pascal_profile)
                ]
            except Exception:
                feature_contributions = []

        pred_dict = {
            "churn_probability": round(float(pred.churn_probability), 6) if pred else 0.0,
            "predicted_churn": int(pred.predicted_churn) if pred else 0,
            "churn_label": "Yes" if (pred and pred.predicted_churn == 1) else "No",
            "risk_category": str(pred.risk_category if pred else "Low Risk"),
            "actual_churn": 1 if customer.churn_label == "Yes" else 0,
            "retention_recommendations": recs,
            "threshold_used": 0.60,
            "feature_contributions": feature_contributions,
        }

        return {
            "customer_id": clean_id,
            "data_split": str(pred.data_split if pred else "inference"),
            "prediction": pred_dict,
            "profile": profile,
            "feature_contributions": feature_contributions,
        }
