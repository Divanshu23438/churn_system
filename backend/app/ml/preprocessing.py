"""Data cleaning, feature selection, and scikit-learn preprocessing pipeline."""

from __future__ import annotations

from typing import Tuple

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ID_COLUMN = "CustomerID"
TARGET_COLUMN = "ChurnLabel"

# Columns that directly leak or describe post-churn outcome
LEAKAGE_COLUMNS = [
    "CustomerStatus",
    "ChurnScore",
    "ChurnCategory",
    "ChurnReason",
]

NUMERIC_FEATURES = [
    "Age",
    "NumberofDependents",
    "Number_of_Referrals",
    "TenureinMonths",
    "AvgMonthlyLongDistanceCharges",
    "AvgMonthlyGBDownload",
    "MonthlyCharge",
]

CATEGORICAL_FEATURES = [
    "Gender",
    "Under30",
    "SeniorCitizen",
    "Married",
    "Dependents",
    "ReferredaFriend",
    "Offer",
    "PhoneService",
    "MultipleLines",
    "InternetService",
    "InternetType",
    "OnlineSecurity",
    "OnlineBackup",
    "DeviceProtectionPlan",
    "PremiumTechSupport",
    "StreamingTV",
    "StreamingMovies",
    "StreamingMusic",
    "UnlimitedData",
    "Contract",
    "PaperlessBilling",
    "PaymentMethod",
]

# Ordered 29 features matching the modeling specification
SELECTED_FEATURES = [
    "Gender",
    "Age",
    "Under30",
    "SeniorCitizen",
    "Married",
    "Dependents",
    "NumberofDependents",
    "ReferredaFriend",
    "Number_of_Referrals",
    "TenureinMonths",
    "Offer",
    "PhoneService",
    "AvgMonthlyLongDistanceCharges",
    "MultipleLines",
    "InternetService",
    "InternetType",
    "AvgMonthlyGBDownload",
    "OnlineSecurity",
    "OnlineBackup",
    "DeviceProtectionPlan",
    "PremiumTechSupport",
    "StreamingTV",
    "StreamingMovies",
    "StreamingMusic",
    "UnlimitedData",
    "Contract",
    "PaperlessBilling",
    "PaymentMethod",
    "MonthlyCharge",
]


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize column names, trim strings, and impute domain-specific missing labels."""
    cleaned = df.copy()
    cleaned.columns = cleaned.columns.str.strip()

    for col in cleaned.select_dtypes(include=["object", "string"]).columns:
        cleaned[col] = cleaned[col].apply(
            lambda val: val.strip() if isinstance(val, str) else val
        )

    if "Offer" in cleaned.columns:
        cleaned["Offer"] = cleaned["Offer"].fillna("No Offer").replace("", "No Offer")

    if "InternetType" in cleaned.columns:
        cleaned["InternetType"] = (
            cleaned["InternetType"].fillna("No Internet").replace("", "No Internet")
        )

    for col in NUMERIC_FEATURES:
        if col in cleaned.columns:
            cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce")

    return cleaned


def prepare_training_data(
    df: pd.DataFrame,
) -> Tuple[pd.DataFrame, pd.Series, pd.Series, pd.DataFrame]:
    """Clean raw dataset, retain CustomerID separately, drop leakage columns, and extract X/y."""
    cleaned = clean_dataframe(df)

    missing_required = [
        col for col in [ID_COLUMN, TARGET_COLUMN, *SELECTED_FEATURES] if col not in cleaned.columns
    ]
    if missing_required:
        raise ValueError(f"Dataset is missing required columns: {missing_required}")

    cleaned = cleaned.drop_duplicates(subset=[ID_COLUMN]).reset_index(drop=True)
    customer_ids = cleaned[ID_COLUMN].astype(str)

    y = cleaned[TARGET_COLUMN].map({"No": 0, "Yes": 1})
    if y.isna().any():
        bad_vals = cleaned.loc[y.isna(), TARGET_COLUMN].unique().tolist()
        raise ValueError(f"Unexpected target values in {TARGET_COLUMN}: {bad_vals}")
    y = y.astype(int)

    drop_cols = [col for col in [ID_COLUMN, TARGET_COLUMN, *LEAKAGE_COLUMNS] if col in cleaned.columns]
    feature_pool = cleaned.drop(columns=drop_cols)
    X = feature_pool[SELECTED_FEATURES].copy()

    return X, y, customer_ids, cleaned


def prepare_inference_features(df: pd.DataFrame) -> pd.DataFrame:
    """Clean and align an inference DataFrame to SELECTED_FEATURES without CustomerID."""
    cleaned = clean_dataframe(df)
    missing_features = [col for col in SELECTED_FEATURES if col not in cleaned.columns]
    if missing_features:
        raise ValueError(f"Missing required feature columns for prediction: {missing_features}")
    return cleaned[SELECTED_FEATURES].copy()


def build_preprocessor() -> ColumnTransformer:
    """Construct the ColumnTransformer for numeric and categorical preprocessing."""
    numeric_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )

    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )

    return ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, NUMERIC_FEATURES),
            ("cat", categorical_transformer, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )
