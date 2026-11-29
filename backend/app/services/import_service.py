"""CSV streaming, data validation, and batch persistence service for customers and predictions."""

from __future__ import annotations

import io
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Union

import pandas as pd
from sqlalchemy.orm import Session

from app.config import (
    DATASET_PREDICTIONS_PATH,
    resolve_dataset_path,
)
from app.models.customer import Customer, CustomerPrediction
from app.repositories.customer_repository import CustomerRepository
from app.repositories.prediction_repository import (
    VALID_RISK_CATEGORIES,
    InvalidPredictionError,
    PredictionRepository,
)

logger = logging.getLogger("teleguard.service.import")

# Column mapping from raw customer CSV header to Customer ORM attributes
CSV_TO_CUSTOMER_MAP: Dict[str, str] = {
    "CustomerID": "customer_id",
    "Gender": "gender",
    "Age": "age",
    "Under30": "under_30",
    "SeniorCitizen": "senior_citizen",
    "Married": "married",
    "Dependents": "dependents",
    "NumberofDependents": "number_of_dependents",
    "Country": "country",
    "State": "state",
    "City": "city",
    "ZipCode": "zip_code",
    "Latitude": "latitude",
    "Longitude": "longitude",
    "Population": "population",
    "Quarter": "quarter",
    "ReferredaFriend": "referred_a_friend",
    "Number_of_Referrals": "number_of_referrals",
    "TenureinMonths": "tenure_months",
    "Offer": "offer",
    "PhoneService": "phone_service",
    "AvgMonthlyLongDistanceCharges": "avg_monthly_long_distance_charges",
    "MultipleLines": "multiple_lines",
    "InternetService": "internet_service",
    "InternetType": "internet_type",
    "AvgMonthlyGBDownload": "avg_monthly_gb_download",
    "OnlineSecurity": "online_security",
    "OnlineBackup": "online_backup",
    "DeviceProtectionPlan": "device_protection_plan",
    "PremiumTechSupport": "premium_tech_support",
    "StreamingTV": "streaming_tv",
    "StreamingMovies": "streaming_movies",
    "StreamingMusic": "streaming_music",
    "UnlimitedData": "unlimited_data",
    "Contract": "contract",
    "PaperlessBilling": "paperless_billing",
    "PaymentMethod": "payment_method",
    "MonthlyCharge": "monthly_charge",
    "TotalCharges": "total_charges",
    "TotalRefunds": "total_refunds",
    "TotalExtraDataCharges": "total_extra_data_charges",
    "TotalLongDistanceCharges": "total_long_distance_charges",
    "TotalRevenue": "total_revenue",
    "SatisfactionScore": "satisfaction_score",
    "CustomerStatus": "customer_status",
    "ChurnLabel": "churn_label",
    "ChurnScore": "churn_score",
    "CLTV": "cltv",
    "ChurnCategory": "churn_category",
    "ChurnReason": "churn_reason",
}

REQUIRED_CUSTOMER_CSV_COLUMNS: Set[str] = {
    "CustomerID",
    "Gender",
    "Age",
    "Under30",
    "SeniorCitizen",
    "Married",
    "Dependents",
    "TenureinMonths",
    "PhoneService",
    "MultipleLines",
    "InternetService",
    "Contract",
    "PaperlessBilling",
    "PaymentMethod",
    "MonthlyCharge",
}

INTEGER_COLUMNS: Set[str] = {
    "age",
    "number_of_dependents",
    "number_of_referrals",
    "tenure_months",
    "population",
    "satisfaction_score",
    "churn_score",
    "cltv",
}

FLOAT_COLUMNS: Set[str] = {
    "latitude",
    "longitude",
    "avg_monthly_long_distance_charges",
    "avg_monthly_gb_download",
    "monthly_charge",
    "total_charges",
    "total_refunds",
    "total_extra_data_charges",
    "total_long_distance_charges",
    "total_revenue",
}


class CSVImportError(ValueError):
    """Raised when CSV structure or required headers fail validation."""
    pass


class CSVImportService:
    """Streams, cleans, and batch-inserts dataset records into PostgreSQL/SQLAlchemy."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.customer_repo = CustomerRepository(session)
        self.prediction_repo = PredictionRepository(session)

    def import_customers_csv(
        self,
        file_path_or_buffer: Union[str, Path, io.StringIO, io.BytesIO],
        batch_size: int = 500,
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        """Stream customer CSV in bounded chunks and idempotently upsert into customers table."""
        stats = {
            "total_processed": 0,
            "inserted": 0,
            "updated": 0,
            "skipped": 0,
            "failed": 0,
            "dry_run": dry_run,
        }

        # Validate headers first on a single row
        header_df = pd.read_csv(file_path_or_buffer, nrows=1, dtype=str, keep_default_na=False)
        missing_required = REQUIRED_CUSTOMER_CSV_COLUMNS - set(header_df.columns)
        if missing_required:
            raise CSVImportError(f"Customer CSV missing required columns: {sorted(missing_required)}")

        # Reset buffer if it's seekable
        if hasattr(file_path_or_buffer, "seek"):
            file_path_or_buffer.seek(0)

        chunk_iter = pd.read_csv(
            file_path_or_buffer,
            chunksize=batch_size,
            dtype=str,
            keep_default_na=False,
        )

        for chunk_df in chunk_iter:
            chunk_records: List[Dict[str, Any]] = []

            for _, raw_row in chunk_df.iterrows():
                row_dict = raw_row.to_dict()
                cid = row_dict.get("CustomerID", "").strip()
                if not cid:
                    stats["skipped"] += 1
                    continue

                cleaned_record: Dict[str, Any] = {}
                try:
                    for csv_col, model_attr in CSV_TO_CUSTOMER_MAP.items():
                        raw_val = row_dict.get(csv_col)
                        val_str = str(raw_val).strip() if raw_val is not None else ""

                        if model_attr in INTEGER_COLUMNS:
                            if val_str and val_str.lower() not in ("nan", "none", "null"):
                                try:
                                    cleaned_record[model_attr] = int(float(val_str))
                                except ValueError:
                                    cleaned_record[model_attr] = 0
                            else:
                                cleaned_record[model_attr] = 0 if model_attr in ("number_of_dependents", "number_of_referrals") else None

                        elif model_attr in FLOAT_COLUMNS:
                            if val_str and val_str.lower() not in ("nan", "none", "null"):
                                try:
                                    cleaned_record[model_attr] = float(val_str)
                                except ValueError:
                                    cleaned_record[model_attr] = 0.0
                            else:
                                cleaned_record[model_attr] = 0.0 if model_attr in ("avg_monthly_long_distance_charges", "avg_monthly_gb_download") else None

                        else:
                            # String attributes
                            if model_attr == "offer" and not val_str:
                                cleaned_record[model_attr] = "No Offer"
                            elif model_attr == "internet_type" and not val_str:
                                cleaned_record[model_attr] = "No Internet"
                            else:
                                cleaned_record[model_attr] = val_str if val_str else ("Unknown" if model_attr in ("gender", "contract", "payment_method") else None)

                    chunk_records.append(cleaned_record)
                    stats["total_processed"] += 1

                except Exception as exc:
                    logger.warning("Error transforming row for CustomerID '%s': %s", cid, exc)
                    stats["failed"] += 1

            if not dry_run and chunk_records:
                try:
                    with self.session.begin_nested():
                        res = self.customer_repo.upsert_many(chunk_records, batch_size=batch_size)
                        stats["inserted"] += res["inserted"]
                        stats["updated"] += res["updated"]
                except Exception as exc:
                    self.session.rollback()
                    logger.error("Failed to commit batch to customers table: %s", exc)
                    stats["failed"] += len(chunk_records)
                    raise
            elif dry_run:
                stats["inserted"] += len(chunk_records)

        return stats

    def import_predictions_csv(
        self,
        file_path_or_buffer: Union[str, Path, io.StringIO, io.BytesIO],
        batch_size: int = 500,
        dry_run: bool = False,
        idempotent: bool = True,
    ) -> Dict[str, Any]:
        """Stream precomputed predictions CSV and persist into customer_predictions table.

        When idempotent=True, skips records where a prediction for (customer_id, data_split)
        already exists, preserving genuine prediction history without inserting duplicates.
        """
        from sqlalchemy import select

        stats = {
            "total_processed": 0,
            "inserted": 0,
            "skipped": 0,
            "failed": 0,
            "dry_run": dry_run,
        }

        # Check required columns
        header_df = pd.read_csv(file_path_or_buffer, nrows=1, dtype=str, keep_default_na=False)
        required_cols = {
            "CustomerID",
            "DataSplit",
            "Churn_Probability",
            "Predicted_Churn",
            "Risk_Category",
            "Retention_Recommendation",
        }
        missing_cols = required_cols - set(header_df.columns)
        if missing_cols:
            raise CSVImportError(f"Prediction CSV missing required columns: {sorted(missing_cols)}")

        if hasattr(file_path_or_buffer, "seek"):
            file_path_or_buffer.seek(0)

        chunk_iter = pd.read_csv(
            file_path_or_buffer,
            chunksize=batch_size,
            dtype=str,
            keep_default_na=False,
        )

        for chunk_df in chunk_iter:
            chunk_records: List[Dict[str, Any]] = []

            for _, row in chunk_df.iterrows():
                cid = str(row.get("CustomerID", "")).strip()
                if not cid:
                    stats["skipped"] += 1
                    continue

                try:
                    prob = float(row.get("Churn_Probability", 0.0))
                    pred_churn = int(float(row.get("Predicted_Churn", 0)))
                    risk = str(row.get("Risk_Category", "Low Risk")).strip()
                    recs = str(row.get("Retention_Recommendation", "")).strip()
                    split = str(row.get("DataSplit", "inference")).strip()

                    if prob < 0.0 or prob > 1.0 or pred_churn not in (0, 1) or risk not in VALID_RISK_CATEGORIES:
                        stats["failed"] += 1
                        continue

                    chunk_records.append({
                        "customer_id": cid,
                        "data_split": split,
                        "churn_probability": prob,
                        "predicted_churn": pred_churn,
                        "risk_category": risk,
                        "retention_recommendations": recs,
                    })
                    stats["total_processed"] += 1

                except Exception as exc:
                    logger.warning("Invalid prediction row for CustomerID '%s': %s", cid, exc)
                    stats["failed"] += 1

            if not dry_run and chunk_records:
                filtered_records = chunk_records
                if idempotent:
                    cids = [r["customer_id"] for r in chunk_records]
                    existing_stmt = select(
                        CustomerPrediction.customer_id,
                        CustomerPrediction.data_split,
                    ).where(
                        CustomerPrediction.customer_id.in_(cids)
                    )
                    existing_keys = set(self.session.execute(existing_stmt).all())

                    filtered_records = []
                    for r in chunk_records:
                        if (r["customer_id"], r["data_split"]) in existing_keys:
                            stats["skipped"] += 1
                        else:
                            filtered_records.append(r)
                            existing_keys.add((r["customer_id"], r["data_split"]))

                if filtered_records:
                    try:
                        with self.session.begin_nested():
                            res = self.prediction_repo.save_many(filtered_records, batch_size=batch_size)
                            stats["inserted"] += res["inserted"]
                    except Exception as exc:
                        self.session.rollback()
                        logger.error("Failed to commit batch to customer_predictions: %s", exc)
                        stats["failed"] += len(filtered_records)
                        raise
            elif dry_run:
                stats["inserted"] += len(chunk_records)

        return stats

    def run_full_baseline_import(
        self,
        customer_csv_path: Optional[Union[str, Path]] = None,
        predictions_csv_path: Optional[Union[str, Path]] = None,
        batch_size: int = 500,
        dry_run: bool = False,
    ) -> Dict[str, Any]:
        """Execute full baseline import of TelcoCustomerChurn.csv and dataset_predictions.csv."""
        cust_path = Path(customer_csv_path) if customer_csv_path else resolve_dataset_path()
        pred_path = Path(predictions_csv_path) if predictions_csv_path else DATASET_PREDICTIONS_PATH

        if not cust_path.is_file():
            raise FileNotFoundError(f"Customer dataset file not found: {cust_path}")
        if not pred_path.is_file():
            raise FileNotFoundError(f"Predictions dataset file not found: {pred_path}")

        logger.info("Starting baseline customer import from %s (dry_run=%s)", cust_path, dry_run)
        cust_stats = self.import_customers_csv(cust_path, batch_size=batch_size, dry_run=dry_run)

        logger.info("Starting baseline predictions import from %s (dry_run=%s)", pred_path, dry_run)
        pred_stats = self.import_predictions_csv(pred_path, batch_size=batch_size, dry_run=dry_run)

        return {
            "customers": cust_stats,
            "predictions": pred_stats,
            "dry_run": dry_run,
        }
