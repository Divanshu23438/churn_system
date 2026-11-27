"""Application configuration, constants, and path resolution with pydantic-settings."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, List, Optional

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BASE_DIR.parent
ARTIFACTS_DIR = BASE_DIR / "artifacts"


class Settings(BaseSettings):
    """Structured environment configuration for TeleGuard Enterprise."""

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BASE_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Server Runtime
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    ENVIRONMENT: str = "development"  # development, staging, production

    # CORS Configuration
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]

    # Authentication & Security
    AUTH_ENABLED: bool = True
    AUTH_SECRET_KEY: str = Field(
        default="teleguard-default-dev-secret-key-change-in-production-min32chars",
        description="HMAC/JWT secret key. Must be changed in production.",
    )
    AUTH_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = Field(
        default="admin123",
        description="Default admin password. Configurable via ADMIN_PASSWORD environment variable.",
    )
    ADMIN_API_KEY: Optional[str] = "teleguard-default-dev-api-key-secret"

    # Login Rate Limiting & Abuse Protection
    RATE_LIMIT_LOGIN_ATTEMPTS: int = 5
    RATE_LIMIT_LOGIN_WINDOW_SECONDS: int = 60
    RATE_LIMIT_LOCKOUT_SECONDS: int = 300

    # CSV Upload Protection Limits
    CSV_MAX_SIZE_MB: int = 10
    CSV_MAX_ROWS: int = 10000

    # Model Defaults & Risk Segmentation
    DEFAULT_THRESHOLD: float = 0.60
    LOW_RISK_UPPER: float = 0.30
    HIGH_RISK_LOWER: float = 0.60

    API_TITLE: str = "Telecom Customer Retention & Churn Prediction API"
    API_VERSION: str = "1.0.0"
    API_DESCRIPTION: str = (
        "Production FastAPI backend for predicting telecommunication customer churn "
        "using a unified scikit-learn preprocessing and XGBoost classification pipeline, "
        "with risk segmentation, retention recommendations, and dashboard analytics."
    )

    # Artifact File Paths
    PIPELINE_PATH: Path = ARTIFACTS_DIR / "churn_pipeline.joblib"
    PREPROCESSOR_PATH: Path = ARTIFACTS_DIR / "preprocessor.joblib"
    MODEL_PATH: Path = ARTIFACTS_DIR / "xgboost_model.joblib"
    METADATA_PATH: Path = ARTIFACTS_DIR / "model_metadata.json"
    EVALUATION_REPORT_PATH: Path = ARTIFACTS_DIR / "evaluation_report.json"
    DATASET_PREDICTIONS_PATH: Path = ARTIFACTS_DIR / "dataset_predictions.csv"

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: Any) -> Any:
        if isinstance(v, str):
            v_trimmed = v.strip()
            if v_trimmed.startswith("["):
                try:
                    return json.loads(v_trimmed)
                except Exception:
                    pass
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        if self.ENVIRONMENT.lower() == "production":
            if "default" in self.AUTH_SECRET_KEY.lower() or len(self.AUTH_SECRET_KEY) < 32:
                raise ValueError(
                    "In production environment, AUTH_SECRET_KEY must be a cryptographically secure key of at least 32 characters."
                )
            if self.ADMIN_PASSWORD == "admin123":
                raise ValueError(
                    "In production environment, default ADMIN_PASSWORD is not allowed. Set a strong ADMIN_PASSWORD in your environment."
                )
        return self


settings = Settings()

# Primary and fallback raw dataset paths
DATASET_CANDIDATES = (
    PROJECT_ROOT / "TelcoCustomerChurn (1).csv",
    PROJECT_ROOT / "archive (1)" / "TelcoCustomerChurn.csv",
)


def resolve_dataset_path() -> Path:
    """Return the first existing dataset CSV path in the workspace."""
    for candidate in DATASET_CANDIDATES:
        if candidate.is_file():
            return candidate
    searched = ", ".join(str(p) for p in DATASET_CANDIDATES)
    raise FileNotFoundError(f"Could not find dataset CSV. Checked: {searched}")


# Backward-compatible exports
HOST = settings.HOST
PORT = settings.PORT
ENVIRONMENT = settings.ENVIRONMENT
CORS_ORIGINS = settings.CORS_ORIGINS
AUTH_ENABLED = settings.AUTH_ENABLED
AUTH_SECRET_KEY = settings.AUTH_SECRET_KEY
AUTH_ALGORITHM = settings.AUTH_ALGORITHM
ACCESS_TOKEN_EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES
ADMIN_USERNAME = settings.ADMIN_USERNAME
ADMIN_PASSWORD = settings.ADMIN_PASSWORD
ADMIN_API_KEY = settings.ADMIN_API_KEY
CSV_MAX_SIZE_MB = settings.CSV_MAX_SIZE_MB
CSV_MAX_ROWS = settings.CSV_MAX_ROWS
DEFAULT_THRESHOLD = settings.DEFAULT_THRESHOLD
LOW_RISK_UPPER = settings.LOW_RISK_UPPER
HIGH_RISK_LOWER = settings.HIGH_RISK_LOWER
API_TITLE = settings.API_TITLE
API_VERSION = settings.API_VERSION
API_DESCRIPTION = settings.API_DESCRIPTION
PIPELINE_PATH = settings.PIPELINE_PATH
PREPROCESSOR_PATH = settings.PREPROCESSOR_PATH
MODEL_PATH = settings.MODEL_PATH
METADATA_PATH = settings.METADATA_PATH
EVALUATION_REPORT_PATH = settings.EVALUATION_REPORT_PATH
DATASET_PREDICTIONS_PATH = settings.DATASET_PREDICTIONS_PATH
