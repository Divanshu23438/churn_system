"""Model and pipeline inference service (loaded once at startup, never retrained per request)."""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

import joblib
import pandas as pd
from sklearn.pipeline import Pipeline
import xgboost as xgb

from app.config import METADATA_PATH, PIPELINE_PATH
from app.ml.preprocessing import ID_COLUMN, SELECTED_FEATURES, prepare_inference_features
from app.ml.train import classify_risk, generate_retention_recommendations
from app.schemas import (
    BulkPredictionResponse,
    BulkPredictionSummary,
    CustomerFeaturesInput,
    FeatureContribution,
    PredictionResult,
)

logger = logging.getLogger("teleguard.ml.predictor")


class ChurnPredictorService:
    """Encapsulates the loaded sklearn+XGBoost pipeline and inference logic."""

    def __init__(self) -> None:
        self.pipeline: Optional[Pipeline] = None
        self.metadata: Dict[str, Any] = {}
        self.threshold: float = 0.60
        self._feature_map: Optional[Dict[str, str]] = None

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
        self._feature_map = None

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

    def _get_feature_mapping(self) -> Dict[str, str]:
        """Map transformed column names to original input feature names."""
        if self._feature_map is not None:
            return self._feature_map

        pipeline = self._ensure_loaded()
        preprocessor = pipeline.named_steps["preprocessor"]

        mapping: Dict[str, str] = {}
        for trans_name, trans, col_names in preprocessor.transformers_:
            if trans_name == "num":
                for col in col_names:
                    mapping[f"num__{col}"] = col
            elif trans_name == "cat":
                encoder = trans.named_steps["encoder"]
                for feat_name, categories in zip(col_names, encoder.categories_):
                    for cat in categories:
                        mapping[f"cat__{feat_name}_{cat}"] = feat_name

        # Safety fallback for any unmapped transformed column names
        for fname in preprocessor.get_feature_names_out():
            if fname not in mapping:
                clean = fname.replace("num__", "").replace("cat__", "")
                for col in SELECTED_FEATURES:
                    if clean == col or clean.startswith(f"{col}_"):
                        mapping[fname] = col
                        break
                if fname not in mapping:
                    mapping[fname] = clean

        self._feature_map = mapping
        return self._feature_map

    def explain_instance(
        self,
        features_df: pd.DataFrame,
        top_k: Optional[int] = 6,
        raw_instance: Optional[Dict[str, Any]] = None,
    ) -> List[FeatureContribution]:
        """Compute aggregated TreeSHAP feature contributions for a single customer instance at the original feature level."""
        pipeline = self._ensure_loaded()
        preprocessor = pipeline.named_steps["preprocessor"]
        classifier = pipeline.named_steps["classifier"]

        # Ensure features_df has required features
        if not all(col in features_df.columns for col in SELECTED_FEATURES):
            features_df = prepare_inference_features(features_df)

        transformed = preprocessor.transform(features_df)
        feature_names = preprocessor.get_feature_names_out()

        booster = classifier.get_booster()
        dmatrix = xgb.DMatrix(transformed, feature_names=list(feature_names))
        contribs = booster.predict(dmatrix, pred_contribs=True)

        instance_contribs = contribs[0, :-1]  # Exclude expected bias term at -1

        # Extract actual customer values for original features
        cust_row = features_df.iloc[0].to_dict()
        cust_values: Dict[str, Any] = {}
        for feat in SELECTED_FEATURES:
            if raw_instance and feat in raw_instance:
                val = raw_instance[feat]
            else:
                val = cust_row.get(feat)
            if hasattr(val, "item"):
                val = val.item()
            cust_values[feat] = val

        # Map each transformed column to its original feature and aggregate contributions
        feature_map = self._get_feature_mapping()
        aggregated: Dict[str, float] = {}
        for col_name, shap_val in zip(feature_names, instance_contribs):
            orig_feature = feature_map.get(col_name)
            if not orig_feature:
                orig_feature = col_name.replace("num__", "").replace("cat__", "")
            aggregated[orig_feature] = aggregated.get(orig_feature, 0.0) + float(shap_val)

        # Sort original features by absolute aggregated contribution descending
        ranked = sorted(
            aggregated.items(),
            key=lambda x: abs(x[1]),
            reverse=True,
        )

        explanations: List[FeatureContribution] = []
        items_to_take = ranked[:top_k] if (top_k is not None and top_k > 0) else ranked
        for orig_name, val in items_to_take:
            actual_val = cust_values.get(orig_name)
            if val > 0:
                impact = "Increases Churn"
            elif val < 0:
                impact = "Reduces Churn"
            else:
                impact = "Neutral"
            explanations.append(
                FeatureContribution(
                    feature=orig_name,
                    feature_value=actual_val,
                    contribution=round(float(val), 4),
                    impact=impact,
                )
            )
        return explanations

    def predict_single(self, customer: CustomerFeaturesInput) -> PredictionResult:
        """Predict churn probability, risk category, retention actions, and feature contributions."""
        raw_dict = customer.model_dump()
        df = pd.DataFrame([raw_dict])
        features_df = prepare_inference_features(df)
        batch_result = self.predict_dataframe(df)
        single_result = batch_result.predictions[0]
        try:
            single_result.feature_contributions = self.explain_instance(
                features_df, top_k=6, raw_instance=raw_dict
            )
        except Exception as exc:
            logger.warning("Error calculating TreeSHAP contributions: %s", exc)
            single_result.feature_contributions = []
        return single_result

    def predict_bulk(self, customers: List[CustomerFeaturesInput]) -> BulkPredictionResponse:
        """Predict churn for a list of validated customer records."""
        df = pd.DataFrame([c.model_dump() for c in customers])
        return self.predict_dataframe(df)
