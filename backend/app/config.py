"""Application configuration, constants, and path resolution."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BASE_DIR.parent
ARTIFACTS_DIR = BASE_DIR / "artifacts"

# Primary and fallback raw dataset paths
DATASET_CANDIDATES = (
    PROJECT_ROOT / "TelcoCustomerChurn (1).csv",
    PROJECT_ROOT / "archive (1)" / "TelcoCustomerChurn.csv",
)

PIPELINE_PATH = ARTIFACTS_DIR / "churn_pipeline.joblib"
PREPROCESSOR_PATH = ARTIFACTS_DIR / "preprocessor.joblib"
MODEL_PATH = ARTIFACTS_DIR / "xgboost_model.joblib"
METADATA_PATH = ARTIFACTS_DIR / "model_metadata.json"
EVALUATION_REPORT_PATH = ARTIFACTS_DIR / "evaluation_report.json"
DATASET_PREDICTIONS_PATH = ARTIFACTS_DIR / "dataset_predictions.csv"

DEFAULT_THRESHOLD = 0.60
LOW_RISK_UPPER = 0.30
HIGH_RISK_LOWER = 0.60

API_TITLE = "Telecom Customer Retention & Churn Prediction API"
API_VERSION = "1.0.0"
API_DESCRIPTION = (
    "Production FastAPI backend for predicting telecommunication customer churn "
    "using a unified scikit-learn preprocessing and XGBoost classification pipeline, "
    "with risk segmentation, retention recommendations, and dashboard analytics."
)


def resolve_dataset_path() -> Path:
    """Return the first existing dataset CSV path in the workspace."""
    for candidate in DATASET_CANDIDATES:
        if candidate.is_file():
            return candidate
    searched = ", ".join(str(p) for p in DATASET_CANDIDATES)
    raise FileNotFoundError(f"Could not find dataset CSV. Checked: {searched}")
