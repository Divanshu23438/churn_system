"""Training, evaluation, threshold analysis, and artifact persistence for XGBoost churn pipeline."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import joblib
import numpy as np
import pandas as pd
import sklearn
import xgboost
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from xgboost import XGBClassifier

from app.config import (
    ARTIFACTS_DIR,
    DATASET_PREDICTIONS_PATH,
    DEFAULT_THRESHOLD,
    EVALUATION_REPORT_PATH,
    HIGH_RISK_LOWER,
    LOW_RISK_UPPER,
    METADATA_PATH,
    MODEL_PATH,
    PIPELINE_PATH,
    PREPROCESSOR_PATH,
    resolve_dataset_path,
)
from app.ml.preprocessing import (
    CATEGORICAL_FEATURES,
    ID_COLUMN,
    NUMERIC_FEATURES,
    SELECTED_FEATURES,
    build_preprocessor,
    prepare_training_data,
)


def classify_risk(churn_probability: float) -> str:
    """Assign Low Risk, Medium Risk, or High Risk from churn probability."""
    if churn_probability < LOW_RISK_UPPER:
        return "Low Risk"
    if churn_probability < HIGH_RISK_LOWER:
        return "Medium Risk"
    return "High Risk"


def generate_retention_recommendations(row: Dict[str, Any], risk_category: str) -> List[str]:
    """Generate actionable retention recommendations based on risk tier and customer attributes."""
    if risk_category == "Low Risk":
        return ["Continue regular engagement and monitor customer satisfaction"]

    recommendations: List[str] = []
    if row.get("Contract") == "Month-to-Month":
        recommendations.append("Offer annual contract incentive")

    monthly_charge = row.get("MonthlyCharge")
    if monthly_charge is not None and pd.notna(monthly_charge) and float(monthly_charge) >= 80:
        recommendations.append("Review monthly pricing and available plans")

    if row.get("PremiumTechSupport") == "No":
        recommendations.append("Offer technical support package")

    if row.get("OnlineSecurity") == "No":
        recommendations.append("Offer online security package")

    tenure = row.get("TenureinMonths")
    if tenure is not None and pd.notna(tenure) and float(tenure) <= 12:
        recommendations.append("Provide new customer loyalty benefits")

    if row.get("PaymentMethod") == "Mailed Check":
        recommendations.append("Offer convenient automatic payment options")

    if not recommendations:
        recommendations.append("Contact customer to understand service concerns")

    return recommendations


def _build_xgb_classifier(scale_pos_weight: float) -> XGBClassifier:
    """Create the configured XGBClassifier instance."""
    return XGBClassifier(
        n_estimators=400,
        max_depth=4,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        scale_pos_weight=scale_pos_weight,
        eval_metric="logloss",
        random_state=42,
        n_jobs=-1,
    )


def _compute_metrics(
    y_true: pd.Series, y_prob: np.ndarray, threshold: float
) -> Dict[str, Any]:
    """Compute classification and ranking evaluation metrics at a given threshold."""
    y_pred = (y_prob >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    report = classification_report(
        y_true,
        y_pred,
        target_names=["Not Churned", "Churned"],
        output_dict=True,
        zero_division=0,
    )
    return {
        "threshold": round(float(threshold), 4),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 4),
        "confusion_matrix": {
            "true_negative": int(tn),
            "false_positive": int(fp),
            "false_negative": int(fn),
            "true_positive": int(tp),
            "matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
        },
        "classification_report": report,
    }


def _evaluate_thresholds(
    X_train: pd.DataFrame, y_train: pd.Series, scale_pos_weight: float
) -> List[Dict[str, Any]]:
    """Run validation-split threshold sweep from 0.20 to 0.80 in steps of 0.05."""
    X_fit, X_val, y_fit, y_val = train_test_split(
        X_train,
        y_train,
        test_size=0.20,
        random_state=42,
        stratify=y_train,
    )
    val_pipeline = Pipeline(
        steps=[
            ("preprocessor", build_preprocessor()),
            ("classifier", _build_xgb_classifier(scale_pos_weight)),
        ]
    )
    val_pipeline.fit(X_fit, y_fit)
    y_val_prob = val_pipeline.predict_proba(X_val)[:, 1]

    sweep: List[Dict[str, Any]] = []
    for threshold in np.arange(0.20, 0.81, 0.05):
        t = round(float(threshold), 2)
        y_val_pred = (y_val_prob >= t).astype(int)
        tn, fp, fn, tp = confusion_matrix(y_val, y_val_pred, labels=[0, 1]).ravel()
        sweep.append(
            {
                "threshold": t,
                "precision": round(float(precision_score(y_val, y_val_pred, zero_division=0)), 4),
                "recall": round(float(recall_score(y_val, y_val_pred, zero_division=0)), 4),
                "f1_score": round(float(f1_score(y_val, y_val_pred, zero_division=0)), 4),
                "false_positives": int(fp),
                "missed_churners": int(fn),
                "identified_churners": int(tp),
            }
        )
    return sweep


def _extract_feature_importances(pipeline: Pipeline, top_n: int = 15) -> List[Dict[str, Any]]:
    """Extract top transformed feature importances from the fitted pipeline."""
    preprocessor = pipeline.named_steps["preprocessor"]
    classifier = pipeline.named_steps["classifier"]
    feature_names = preprocessor.get_feature_names_out()
    importances = classifier.feature_importances_

    paired = sorted(
        zip(feature_names, importances),
        key=lambda item: float(item[1]),
        reverse=True,
    )[:top_n]

    return [
        {
            "feature": str(name).replace("num__", "").replace("cat__", ""),
            "importance": round(float(score), 6),
        }
        for name, score in paired
    ]


def train_and_save_artifacts(dataset_path: Path | None = None) -> Dict[str, Any]:
    """Train the unified preprocessing + XGBoost pipeline, evaluate it, and save all artifacts."""
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    source_path = dataset_path or resolve_dataset_path()
    raw_df = pd.read_csv(source_path)

    X, y, customer_ids, cleaned_df = prepare_training_data(raw_df)

    neg_count = int((y == 0).sum())
    pos_count = int((y == 1).sum())
    scale_pos_weight = neg_count / pos_count

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.20,
        random_state=42,
        stratify=y,
    )

    threshold_sweep = _evaluate_thresholds(X_train, y_train, scale_pos_weight)

    pipeline = Pipeline(
        steps=[
            ("preprocessor", build_preprocessor()),
            ("classifier", _build_xgb_classifier(scale_pos_weight)),
        ]
    )
    pipeline.fit(X_train, y_train)

    threshold = DEFAULT_THRESHOLD
    y_test_prob = pipeline.predict_proba(X_test)[:, 1]
    test_metrics = _compute_metrics(y_test, y_test_prob, threshold)

    # Also record default 0.50 metrics for transparent comparison
    default_threshold_metrics = _compute_metrics(y_test, y_test_prob, 0.50)

    # Generate full-dataset predictions using the fitted pipeline for dashboard & customer APIs
    full_probs = pipeline.predict_proba(X)[:, 1]
    full_preds = (full_probs >= threshold).astype(int)
    risk_categories = [classify_risk(float(p)) for p in full_probs]

    feature_dicts = X.to_dict(orient="records")
    recommendations = [
        " | ".join(generate_retention_recommendations(row, risk))
        for row, risk in zip(feature_dicts, risk_categories)
    ]

    split_labels = pd.Series("train", index=cleaned_df.index)
    split_labels.loc[X_test.index] = "test"

    predictions_df = pd.DataFrame(
        {
            ID_COLUMN: customer_ids,
            "DataSplit": split_labels,
            "Actual_Churn": y.values,
            "Churn_Probability": np.round(full_probs, 6),
            "Predicted_Churn": full_preds,
            "Risk_Category": risk_categories,
            "Retention_Recommendation": recommendations,
        }
    )
    for col in [
        "Gender",
        "Age",
        "SeniorCitizen",
        "TenureinMonths",
        "Contract",
        "InternetService",
        "InternetType",
        "Offer",
        "PaymentMethod",
        "MonthlyCharge",
        "TotalCharges",
        "TotalRevenue",
        "SatisfactionScore",
        "CLTV",
        "ChurnCategory",
        "ChurnReason",
    ]:
        if col in cleaned_df.columns:
            predictions_df[col] = cleaned_df[col].values

    predictions_df.to_csv(DATASET_PREDICTIONS_PATH, index=False)

    # Persist unified pipeline and standalone components
    joblib.dump(pipeline, PIPELINE_PATH)
    joblib.dump(pipeline.named_steps["preprocessor"], PREPROCESSOR_PATH)
    joblib.dump(pipeline.named_steps["classifier"], MODEL_PATH)

    # Build feature schema metadata for validation & frontend UI forms
    categorical_options = {
        col: sorted(X[col].dropna().astype(str).unique().tolist())
        for col in CATEGORICAL_FEATURES
    }
    numeric_ranges = {
        col: {
            "min": round(float(X[col].min()), 2),
            "max": round(float(X[col].max()), 2),
            "median": round(float(X[col].median()), 2),
        }
        for col in NUMERIC_FEATURES
    }

    metadata = {
        "project": "Telecom Customer Retention & Churn Prediction System",
        "model": "XGBClassifier",
        "pipeline_type": "sklearn.pipeline.Pipeline",
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_file": source_path.name,
        "total_records": int(len(cleaned_df)),
        "train_records": int(len(X_train)),
        "test_records": int(len(X_test)),
        "threshold": threshold,
        "risk_thresholds": {
            "low_risk": f"< {LOW_RISK_UPPER:.2f}",
            "medium_risk": f"{LOW_RISK_UPPER:.2f} to < {HIGH_RISK_LOWER:.2f}",
            "high_risk": f">= {HIGH_RISK_LOWER:.2f}",
        },
        "number_of_features": len(SELECTED_FEATURES),
        "selected_features": SELECTED_FEATURES,
        "numeric_features": NUMERIC_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "categorical_options": categorical_options,
        "numeric_ranges": numeric_ranges,
        "excluded_id_column": ID_COLUMN,
        "excluded_leakage_columns": [
            "CustomerStatus",
            "ChurnScore",
            "ChurnCategory",
            "ChurnReason",
        ],
        "versions": {
            "scikit_learn": sklearn.__version__,
            "xgboost": xgboost.__version__,
            "pandas": pd.__version__,
        },
    }
    METADATA_PATH.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    evaluation_report = {
        "model": "XGBoost Classifier (Unified Pipeline)",
        "evaluated_at_utc": metadata["trained_at_utc"],
        "dataset_split": {
            "total_samples": int(len(X)),
            "train_samples": int(len(X_train)),
            "test_samples": int(len(X_test)),
            "test_size_ratio": 0.20,
            "stratified": True,
            "random_state": 42,
            "class_distribution": {
                "not_churned": neg_count,
                "churned": pos_count,
                "churn_rate_percent": round(pos_count / len(y) * 100, 2),
                "scale_pos_weight": round(scale_pos_weight, 4),
            },
        },
        "selected_threshold_metrics": test_metrics,
        "default_0_50_threshold_metrics": default_threshold_metrics,
        "validation_threshold_sweep": threshold_sweep,
        "top_feature_importances": _extract_feature_importances(pipeline, top_n=15),
    }
    EVALUATION_REPORT_PATH.write_text(json.dumps(evaluation_report, indent=2), encoding="utf-8")

    return {
        "metadata": metadata,
        "evaluation_report": evaluation_report,
    }


if __name__ == "__main__":
    summary = train_and_save_artifacts()
    metrics = summary["evaluation_report"]["selected_threshold_metrics"]
    print("Training and evaluation complete.")
    print(json.dumps(metrics, indent=2))
