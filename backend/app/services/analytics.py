"""Dataset-backed and model-backed analytics service for dashboard endpoints."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

import pandas as pd

from app.config import (
    DATASET_PREDICTIONS_PATH,
    EVALUATION_REPORT_PATH,
    resolve_dataset_path,
)
from app.ml.preprocessing import clean_dataframe


class DashboardAnalyticsService:
    """Serves dashboard KPIs, distributions, evaluation metrics, and customer records."""

    def __init__(self) -> None:
        self.raw_df: Optional[pd.DataFrame] = None
        self.predictions_df: Optional[pd.DataFrame] = None
        self.evaluation_report: Dict[str, Any] = {}

    def load(self) -> None:
        """Load dataset, model-generated dataset predictions, and evaluation report."""
        dataset_path = resolve_dataset_path()
        self.raw_df = clean_dataframe(pd.read_csv(dataset_path)).drop_duplicates(
            subset=["CustomerID"]
        ).reset_index(drop=True)

        if not DATASET_PREDICTIONS_PATH.is_file():
            raise FileNotFoundError(
                f"Dataset predictions artifact not found at {DATASET_PREDICTIONS_PATH}. "
                "Run `python -m app.ml.train` first."
            )
        if not EVALUATION_REPORT_PATH.is_file():
            raise FileNotFoundError(
                f"Evaluation report artifact not found at {EVALUATION_REPORT_PATH}. "
                "Run `python -m app.ml.train` first."
            )

        self.predictions_df = pd.read_csv(DATASET_PREDICTIONS_PATH)
        self.evaluation_report = json.loads(
            EVALUATION_REPORT_PATH.read_text(encoding="utf-8")
        )

    @property
    def is_loaded(self) -> bool:
        return self.raw_df is not None and self.predictions_df is not None

    def _ensure_loaded(self) -> pd.DataFrame:
        if self.predictions_df is None or self.raw_df is None:
            raise RuntimeError("Analytics data is not loaded.")
        return self.predictions_df

    def get_summary(self) -> Dict[str, Any]:
        """Return overall KPIs, risk counts, revenue exposure, and top churn reasons."""
        df = self._ensure_loaded()
        total = int(len(df))
        actual_churned = int((df["Actual_Churn"] == 1).sum())
        actual_retained = total - actual_churned
        predicted_churned = int((df["Predicted_Churn"] == 1).sum())

        risk_order = ["Low Risk", "Medium Risk", "High Risk"]
        risk_counts = {
            tier: int((df["Risk_Category"] == tier).sum()) for tier in risk_order
        }

        total_monthly_rev = float(df["MonthlyCharge"].sum())
        at_risk_monthly_rev = float(
            df.loc[df["Risk_Category"] == "High Risk", "MonthlyCharge"].sum()
        )

        top_reasons_series = (
            df["ChurnReason"]
            .dropna()
            .value_counts()
            .head(5)
        )
        top_churn_reasons = [
            {"reason": str(reason), "count": int(count)}
            for reason, count in top_reasons_series.items()
        ]

        contract_breakdown = []
        for contract, group in df.groupby("Contract"):
            contract_breakdown.append(
                {
                    "contract": str(contract),
                    "total_customers": int(len(group)),
                    "actual_churn_count": int(group["Actual_Churn"].sum()),
                    "actual_churn_rate_percent": round(
                        float(group["Actual_Churn"].mean() * 100), 2
                    ),
                    "predicted_churn_count": int(group["Predicted_Churn"].sum()),
                    "average_churn_probability": round(
                        float(group["Churn_Probability"].mean()), 4
                    ),
                }
            )

        return {
            "total_customers": total,
            "actual_churned_customers": actual_churned,
            "actual_retained_customers": actual_retained,
            "actual_churn_rate_percent": round((actual_churned / total) * 100, 2),
            "predicted_churned_customers": predicted_churned,
            "predicted_retained_customers": total - predicted_churned,
            "predicted_churn_rate_percent": round((predicted_churned / total) * 100, 2),
            "average_churn_probability": round(float(df["Churn_Probability"].mean()), 4),
            "average_monthly_charge": round(float(df["MonthlyCharge"].mean()), 2),
            "average_tenure_months": round(float(df["TenureinMonths"].mean()), 2),
            "total_monthly_revenue": round(total_monthly_rev, 2),
            "high_risk_monthly_revenue_at_risk": round(at_risk_monthly_rev, 2),
            "risk_distribution": risk_counts,
            "top_churn_reasons": top_churn_reasons,
            "contract_breakdown": contract_breakdown,
        }

    def _segment_churn_breakdown(self, df: pd.DataFrame, column: str) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        for value, group in df.groupby(column, observed=False):
            total = int(len(group))
            actual_churn = int(group["Actual_Churn"].sum())
            predicted_churn = int(group["Predicted_Churn"].sum())
            rows.append(
                {
                    "segment": str(value),
                    "total_customers": total,
                    "actual_churned": actual_churn,
                    "actual_retained": total - actual_churn,
                    "actual_churn_rate_percent": round((actual_churn / total) * 100, 2),
                    "predicted_churned": predicted_churn,
                    "predicted_churn_rate_percent": round((predicted_churn / total) * 100, 2),
                    "average_churn_probability": round(
                        float(group["Churn_Probability"].mean()), 4
                    ),
                }
            )
        return sorted(rows, key=lambda item: item["actual_churn_rate_percent"], reverse=True)

    def get_churn_distribution(self) -> Dict[str, Any]:
        """Return actual and predicted churn distributions across key customer segments."""
        df = self._ensure_loaded()
        total = int(len(df))
        actual_yes = int((df["Actual_Churn"] == 1).sum())
        pred_yes = int((df["Predicted_Churn"] == 1).sum())

        tenure_df = df.copy()
        tenure_df["TenureCohort"] = pd.cut(
            tenure_df["TenureinMonths"],
            bins=[-1, 12, 24, 48, 120],
            labels=["0-12 Months", "13-24 Months", "25-48 Months", "49+ Months"],
        )

        return {
            "overall": {
                "total_customers": total,
                "actual": {
                    "churned": actual_yes,
                    "retained": total - actual_yes,
                    "churn_rate_percent": round((actual_yes / total) * 100, 2),
                },
                "predicted": {
                    "churned": pred_yes,
                    "retained": total - pred_yes,
                    "churn_rate_percent": round((pred_yes / total) * 100, 2),
                },
            },
            "by_contract": self._segment_churn_breakdown(df, "Contract"),
            "by_internet_type": self._segment_churn_breakdown(df, "InternetType"),
            "by_payment_method": self._segment_churn_breakdown(df, "PaymentMethod"),
            "by_offer": self._segment_churn_breakdown(df, "Offer"),
            "by_tenure_cohort": self._segment_churn_breakdown(tenure_df, "TenureCohort"),
        }

    def get_risk_distribution(self, data_split: Optional[str] = None) -> Dict[str, Any]:
        """Return risk tier breakdown across full dataset or a specific split ('train'/'test')."""
        df = self._ensure_loaded()
        if data_split:
            df = df[df["DataSplit"] == data_split]
            if df.empty:
                raise ValueError(f"No records found for data_split='{data_split}'.")

        total = int(len(df))
        tiers = ["Low Risk", "Medium Risk", "High Risk"]
        breakdown: List[Dict[str, Any]] = []

        for tier in tiers:
            group = df[df["Risk_Category"] == tier]
            count = int(len(group))
            actual_churners = int(group["Actual_Churn"].sum()) if count > 0 else 0
            avg_prob = round(float(group["Churn_Probability"].mean()), 4) if count > 0 else 0.0
            monthly_rev = round(float(group["MonthlyCharge"].sum()), 2) if count > 0 else 0.0
            breakdown.append(
                {
                    "risk_category": tier,
                    "customer_count": count,
                    "percentage_of_customers": round((count / total) * 100, 2) if total else 0.0,
                    "actual_churners": actual_churners,
                    "actual_churn_rate_percent": round((actual_churners / count) * 100, 2)
                    if count
                    else 0.0,
                    "average_churn_probability": avg_prob,
                    "monthly_revenue": monthly_rev,
                }
            )

        return {
            "scope": data_split or "full_dataset",
            "total_customers": total,
            "risk_tiers": breakdown,
        }

    def get_model_performance(self) -> Dict[str, Any]:
        """Return stored evaluation metrics from the held-out test set."""
        self._ensure_loaded()
        return self.evaluation_report

    def list_customers(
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
        """Return paginated, filtered, and sorted customer predictions from the dataset."""
        df = self._ensure_loaded().copy()

        if risk_category:
            df = df[df["Risk_Category"] == risk_category]
        if predicted_churn is not None:
            df = df[df["Predicted_Churn"] == predicted_churn]
        if actual_churn is not None:
            df = df[df["Actual_Churn"] == actual_churn]
        if contract:
            df = df[df["Contract"] == contract]
        if search:
            term = search.strip().lower()
            df = df[df["CustomerID"].str.lower().str.contains(term, na=False)]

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

        ascending = sort_order.lower() == "asc"
        df = df.sort_values(by=sort_by, ascending=ascending, kind="mergesort")

        total_matching = int(len(df))
        total_pages = max(1, (total_matching + page_size - 1) // page_size)
        offset = (page - 1) * page_size
        page_df = df.iloc[offset : offset + page_size]

        items = []
        for _, row in page_df.iterrows():
            items.append(
                {
                    "customer_id": str(row["CustomerID"]),
                    "data_split": str(row["DataSplit"]),
                    "gender": str(row["Gender"]),
                    "age": int(row["Age"]),
                    "tenure_months": int(row["TenureinMonths"]),
                    "contract": str(row["Contract"]),
                    "internet_type": str(row["InternetType"]),
                    "payment_method": str(row["PaymentMethod"]),
                    "monthly_charge": round(float(row["MonthlyCharge"]), 2),
                    "actual_churn": int(row["Actual_Churn"]),
                    "churn_probability": round(float(row["Churn_Probability"]), 6),
                    "predicted_churn": int(row["Predicted_Churn"]),
                    "risk_category": str(row["Risk_Category"]),
                    "retention_recommendations": [
                        rec.strip()
                        for rec in str(row["Retention_Recommendation"]).split("|")
                        if rec.strip()
                    ],
                }
            )

        return {
            "page": page,
            "page_size": page_size,
            "total_items": total_matching,
            "total_pages": total_pages,
            "items": items,
        }

    def get_customer_detail(
        self, customer_id: str, predictor: Optional[Any] = None
    ) -> Optional[Dict[str, Any]]:
        """Return full customer profile plus model prediction, feature explainability, and recommendations."""
        pred_df = self._ensure_loaded()
        assert self.raw_df is not None

        clean_id = customer_id.strip()
        pred_match = pred_df[pred_df["CustomerID"] == clean_id]
        raw_match = self.raw_df[self.raw_df["CustomerID"] == clean_id]
        if pred_match.empty or raw_match.empty:
            return None

        pred_row = pred_match.iloc[0]
        raw_row = raw_match.iloc[0].where(pd.notna(raw_match.iloc[0]), None).to_dict()
        # Convert numpy scalars to native Python types for clean JSON serialization
        profile = {
            key: (val.item() if hasattr(val, "item") else val)
            for key, val in raw_row.items()
        }

        # Calculate instance-level TreeSHAP feature contributions if predictor is provided
        feature_contributions = []
        if predictor is not None and getattr(predictor, "is_loaded", False):
            try:
                from app.ml.preprocessing import prepare_inference_features

                inst_df = pd.DataFrame([profile])
                feat_df = prepare_inference_features(inst_df)
                feature_contributions = [
                    c.model_dump()
                    for c in predictor.explain_instance(feat_df, top_k=6, raw_instance=profile)
                ]
            except Exception:
                feature_contributions = []

        return {
            "customer_id": clean_id,
            "data_split": str(pred_row["DataSplit"]),
            "prediction": {
                "churn_probability": round(float(pred_row["Churn_Probability"]), 6),
                "predicted_churn": int(pred_row["Predicted_Churn"]),
                "churn_label": "Yes" if int(pred_row["Predicted_Churn"]) == 1 else "No",
                "risk_category": str(pred_row["Risk_Category"]),
                "actual_churn": int(pred_row["Actual_Churn"]),
                "retention_recommendations": [
                    rec.strip()
                    for rec in str(pred_row["Retention_Recommendation"]).split("|")
                    if rec.strip()
                ],
                "feature_contributions": feature_contributions,
            },
            "profile": profile,
        }

    def get_recommendations_summary(self) -> Dict[str, Any]:
        """Return aggregated retention recommendations and playbook metrics across at-risk customers."""
        df = self._ensure_loaded()
        at_risk_df = df[df["Risk_Category"].isin(["High Risk", "Medium Risk"])]

        recs_series = (
            at_risk_df["Retention_Recommendation"]
            .dropna()
            .str.split("|")
            .explode()
            .str.strip()
        )
        recs_series = recs_series[
            recs_series != "Continue regular engagement and monitor customer satisfaction"
        ]
        playbook_counts = [
            {"playbook": str(pb), "target_customers": int(cnt)}
            for pb, cnt in recs_series.value_counts().items()
        ]

        total_targeted = int(len(at_risk_df))
        monthly_revenue_addressed = float(at_risk_df["MonthlyCharge"].sum())
        high_risk_count = int((df["Risk_Category"] == "High Risk").sum())
        medium_risk_count = int((df["Risk_Category"] == "Medium Risk").sum())

        return {
            "total_targeted_customers": total_targeted,
            "high_risk_customers": high_risk_count,
            "medium_risk_customers": medium_risk_count,
            "monthly_revenue_addressed": round(monthly_revenue_addressed, 2),
            "playbooks": playbook_counts,
        }
