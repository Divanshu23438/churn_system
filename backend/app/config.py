"""Application configuration, constants, and path resolution with pydantic-settings."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, List, Optional

from pydantic import AliasChoices, Field, field_validator, model_validator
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
    ENVIRONMENT: str = Field(
        default="development",
        validation_alias=AliasChoices("ENVIRONMENT", "APP_ENV"),
        description="Application environment: development, staging, production",
    )
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    # Infrastructure placeholders (to be integrated in Steps 9C & 9D)
    DATABASE_URL: Optional[str] = None
    POSTGRES_DB: Optional[str] = None
    POSTGRES_USER: Optional[str] = None
    POSTGRES_PASSWORD: Optional[str] = None
    REDIS_URL: Optional[str] = None
    FRONTEND_API_URL: Optional[str] = None

    @property
    def sync_database_url(self) -> Optional[str]:
        """Return synchronous database connection URL formatted with psycopg3 driver dialect."""
        if not self.DATABASE_URL:
            return None
        url = self.DATABASE_URL.strip()
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url

    # Proxy Trust & Network Configuration (Least Privilege)
    FORWARDED_ALLOW_IPS: str = "172.20.0.0/24,127.0.0.1"
    TRUSTED_PROXIES: List[str] = [
        "127.0.0.1",
        "testclient",
        "localhost",
        "::1",
        "172.20.0.0/24",
        "172.20.0.10",
    ]

    # CORS Configuration
    FRONTEND_URL: Optional[str] = Field(
        default=None,
        description="Deployed frontend origin (e.g. https://your-app.vercel.app) automatically added to CORS_ORIGINS.",
    )
    CORS_ORIGIN_REGEX: Optional[str] = Field(
        default=None,
        description="Optional regex for allowed CORS origins in production (e.g. Vercel preview URLs).",
    )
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
    ALLOW_ENV_AUTH_FALLBACK: bool = Field(
        default=False,
        description="Allow authenticating ADMIN_USERNAME/ADMIN_PASSWORD from env vars when DATABASE_URL is not configured.",
    )
    AUTH_SECRET_KEY: str = Field(
        default="teleguard-default-dev-secret-key-change-in-production-min32chars",
        validation_alias=AliasChoices("AUTH_SECRET_KEY", "JWT_SECRET_KEY"),
        description="HMAC/JWT secret key. Must be changed in production.",
    )
    AUTH_ALGORITHM: str = Field(
        default="HS256",
        validation_alias=AliasChoices("AUTH_ALGORITHM", "JWT_ALGORITHM"),
        description="Cryptographic algorithm for JWT signing.",
    )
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
    CSV_MAX_SIZE_MB: int = Field(
        default=10,
        validation_alias=AliasChoices("CSV_MAX_SIZE_MB", "MAX_UPLOAD_SIZE"),
        description="Maximum CSV upload size in megabytes.",
    )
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
    DATASET_PATH: Optional[Path] = Field(
        default=None,
        description="Configurable filesystem path to the raw Telco customer churn CSV dataset.",
    )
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

    @field_validator("TRUSTED_PROXIES", mode="before")
    @classmethod
    def parse_trusted_proxies(cls, v: Any) -> Any:
        if isinstance(v, str):
            v_trimmed = v.strip()
            if v_trimmed.startswith("["):
                try:
                    return json.loads(v_trimmed)
                except Exception:
                    pass
            return [p.strip() for p in v.split(",") if p.strip()]
        return v

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        # Normalize CORS origins (strip trailing slashes) and append FRONTEND_URL if provided
        normalized_origins = [o.strip().rstrip("/") for o in self.CORS_ORIGINS if o and o.strip()]
        if self.FRONTEND_URL:
            fe_origin = self.FRONTEND_URL.strip().rstrip("/")
            if fe_origin and fe_origin not in normalized_origins:
                normalized_origins.append(fe_origin)
        self.CORS_ORIGINS = normalized_origins

        if self.ENVIRONMENT.lower() == "production":
            if "default" in self.AUTH_SECRET_KEY.lower() or len(self.AUTH_SECRET_KEY) < 32:
                raise ValueError(
                    "In production environment, AUTH_SECRET_KEY must be a cryptographically secure key of at least 32 characters."
                )
            if self.ADMIN_PASSWORD in ("admin123", "change-admin-password-in-production", "admin", "password"):
                raise ValueError(
                    "In production environment, default ADMIN_PASSWORD is not allowed. Set a strong ADMIN_PASSWORD in your environment."
                )
            if self.POSTGRES_PASSWORD in ("teleguard_dev_password_change_in_prod", "postgres", "password"):
                raise ValueError(
                    "In production environment, default POSTGRES_PASSWORD is not allowed. Set a strong POSTGRES_PASSWORD in your environment."
                )
        return self


settings = Settings()

# Primary and fallback raw dataset paths
DATASET_CANDIDATES = (
    PROJECT_ROOT / "data" / "TelcoCustomerChurn.csv",
    BASE_DIR / "data" / "TelcoCustomerChurn.csv",
    PROJECT_ROOT / "TelcoCustomerChurn.csv",
    ARTIFACTS_DIR / "TelcoCustomerChurn.csv",
    PROJECT_ROOT / "archive (1)" / "TelcoCustomerChurn.csv",
    PROJECT_ROOT / "TelcoCustomerChurn (1).csv",
    BASE_DIR / "archive (1)" / "TelcoCustomerChurn.csv",
)


def resolve_dataset_path() -> Path:
    """Return the configured or first existing dataset CSV path in the workspace."""
    if settings.DATASET_PATH and settings.DATASET_PATH.is_file():
        return settings.DATASET_PATH
    import os
    env_override = os.getenv("DATASET_PATH")
    if env_override and Path(env_override).is_file():
        return Path(env_override)
    for candidate in DATASET_CANDIDATES:
        if candidate.is_file():
            return candidate
    searched = ", ".join(str(p) for p in DATASET_CANDIDATES)
    raise FileNotFoundError(f"Could not find dataset CSV. Checked: {searched}")


# Backward-compatible exports
HOST = settings.HOST
PORT = settings.PORT
ENVIRONMENT = settings.ENVIRONMENT
APP_ENV = settings.ENVIRONMENT
DEBUG = settings.DEBUG
LOG_LEVEL = settings.LOG_LEVEL
DATABASE_URL = settings.DATABASE_URL
SYNC_DATABASE_URL = settings.sync_database_url
REDIS_URL = settings.REDIS_URL
FORWARDED_ALLOW_IPS = settings.FORWARDED_ALLOW_IPS
TRUSTED_PROXIES = settings.TRUSTED_PROXIES
CORS_ORIGINS = settings.CORS_ORIGINS
AUTH_ENABLED = settings.AUTH_ENABLED
AUTH_SECRET_KEY = settings.AUTH_SECRET_KEY
JWT_SECRET_KEY = settings.AUTH_SECRET_KEY
AUTH_ALGORITHM = settings.AUTH_ALGORITHM
JWT_ALGORITHM = settings.AUTH_ALGORITHM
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
DATASET_PATH = settings.DATASET_PATH
