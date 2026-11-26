"""Model and pipeline inference service (loaded once at startup, never retrained per request)."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

import joblib
import pandas as pd
from sklearn.pipeline import Pipeline

from app.config import METADATA_PATH, PIPELINE_PATH
from app.ml.preprocessing import ID_COLUMN, prepare_inference_features
from app.ml.train import classify_risk, generate_retention_recommendations
from app.schemas import (
    BulkPredictionResponse,
    BulkPredictionSummary,
    CustomerFeaturesInput,
    PredictionResult,
)


class ChurnPredictorService:
    """Encapsulates the loaded sklearn+XGBoost pipeline and inference logic."""

    def __init__(self) -> None:
        self.pipeline: Optional[Pipeline] = None
        self.metadata: Dict[str, Any] = {}
        self.threshold: float = 0.60

    def load(self) -> None:
        """Load serialized unified pipeline and metadata from disk."""
        if not PIPELINE_PATH.is_file():
            raise FileNotFoundError(
                f"Trained pipeline artifact not found at {PIPELINE_PATH}. "
                "Run `python -m app.ml.train` first."
            )
        if not METADATA_PATH.is_file():
            raise FileNotFoundError(
                f"Model metadata artifact not found at {METADATA_PATH}. "
                "Run `python -m app.ml.train` first."
            )

        self.pipeline = joblib.load(PIPELINE_PATH)
        self.metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
        self.threshold = float(self.metadata.get("threshold", 0.60))

    @property
    def is_loaded(self) -> bool:
        return self.pipeline is not None

    def _ensure_loaded(self) -> Pipeline:
        if self.pipeline is None:
            raise RuntimeError("Model pipeline is not loaded.")
        return self.pipeline

    def predict_dataframe(self, df: pd.DataFrame) -> BulkPredictionResponse:
        """Run unified preprocessing + XGBoost prediction on a DataFrame."""
        pipeline = self._ensure_loaded()
        if df.empty:
            raise ValueError("Input batch contains zero rows.")

        cleaned_ids: List[Optional[str]]
        if ID_COLUMN in df.columns:
            cleaned_ids = [
                None if pd.isna(val) or str(val).strip() == "" else str(val).strip()
                for val in df[ID_COLUMN].tolist()
            ]
        else:
            cleaned_ids = [None] * len(df)

        features_df = prepare_inference_features(df)
        probabilities = pipeline.predict_proba(features_df)[:, 1]
        feature_records = features_df.to_dict(orient="records")

        results: List[PredictionResult] = []
        risk_counts = {"Low Risk": 0, "Medium Risk": 0, "High Risk": 0}
        churn_count = 0

        for cid, prob_raw, row_dict in zip(cleaned_ids, probabilities, feature_records):
            prob = round(float(prob_raw), 6)
            predicted = int(prob >= self.threshold)
            churn_count += predicted
            risk = classify_risk(prob)
            risk_counts[risk] += 1
            recommendations = generate_retention_recommendations(row_dict, risk)

            results.append(
                PredictionResult(
                    customer_id=cid,
                    churn_probability=prob,
                    predicted_churn=predicted,
                    churn_label="Yes" if predicted == 1 else "No",
                    risk_category=risk,  # type: ignore[arg-type]
                    threshold_used=self.threshold,
                    retention_recommendations=recommendations,
                )
            )

        total = len(results)
        avg_prob = round(sum(r.churn_probability for r in results) / total, 4)
        summary = BulkPredictionSummary(
            total_customers=total,
            predicted_churn_count=churn_count,
            predicted_retained_count=total - churn_count,
            predicted_churn_rate_percent=round((churn_count / total) * 100, 2),
            average_churn_probability=avg_prob,
            risk_distribution=risk_counts,
        )
        return BulkPredictionResponse(summary=summary, predictions=results)

    def predict_single(self, customer: CustomerFeaturesInput) -> PredictionResult:
        """Predict churn probability, risk category, and retention actions for one customer."""
        df = pd.DataFrame([customer.model_dump()])
        batch_result = self.predict_dataframe(df)
        return batch_result.predictions[0]

    def predict_bulk(self, customers: List[CustomerFeaturesInput]) -> BulkPredictionResponse:
        """Predict churn for a list of validated customer records."""
        df = pd.DataFrame([c.model_dump() for c in customers])
        return self.predict_dataframe(df)
