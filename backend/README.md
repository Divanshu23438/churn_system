# Telecom Customer Retention & Churn Prediction Backend

Python + FastAPI backend for predicting telecommunication customer churn with a unified scikit-learn preprocessing and XGBoost classification pipeline.

## Architecture Overview

- **Unified ML Pipeline**: `scikit-learn` `ColumnTransformer` (`SimpleImputer` + `StandardScaler` for numeric features; `SimpleImputer` + `OneHotEncoder(handle_unknown="ignore")` for categorical features) combined with `XGBClassifier` inside a single `Pipeline` (`artifacts/churn_pipeline.joblib`).
- **Zero Retraining on Startup**: FastAPI loads the pre-trained serialized pipeline, metadata, evaluation report, and dataset predictions once during application lifespan startup.
- **CustomerID Handling**: `CustomerID` is excluded from model features during both training and inference, and retained for customer identification in individual predictions, bulk predictions, and customer directory endpoints.
- **Risk Segmentation**:
  - `Low Risk`: `churn_probability < 0.30`
  - `Medium Risk`: `0.30 <= churn_probability < 0.60`
  - `High Risk`: `churn_probability >= 0.60` (classification threshold = `0.60`)

## Folder Structure

```text
backend/
├── app/
│   ├── __init__.py
│   ├── config.py
│   ├── dependencies.py
│   ├── main.py
│   ├── schemas.py
│   ├── ml/
│   │   ├── __init__.py
│   │   ├── preprocessing.py
│   │   ├── train.py
│   │   └── predictor.py
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── customers.py
│   │   ├── dashboard.py
│   │   ├── health.py
│   │   └── predictions.py
│   └── services/
│       ├── __init__.py
│       └── analytics.py
├── artifacts/
│   ├── churn_pipeline.joblib
│   ├── preprocessor.joblib
│   ├── xgboost_model.joblib
│   ├── model_metadata.json
│   ├── evaluation_report.json
│   └── dataset_predictions.csv
├── docs/
│   ├── API_DOCUMENTATION.md
│   ├── MODEL_EVALUATION_REPORT.md
│   ├── BACKEND_TESTING_REPORT.md
│   └── sample_requests_responses.json
├── tests/
│   ├── __init__.py
│   └── test_api.py
├── requirements.txt
└── README.md
```

## Setup & Installation

From the project root (`churn prediction/`):

```powershell
# 1. Create and activate virtual environment (if not already created)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r backend\requirements.txt
```

## Train & Generate Artifacts (Optional Re-run)

Pre-trained artifacts are already stored in `backend/artifacts/`. To re-train from `TelcoCustomerChurn (1).csv` and regenerate all serialized models and reports:

```powershell
cd backend
..\.venv\Scripts\python.exe -m app.ml.train
```

## Start the FastAPI Backend

From the `backend/` directory:

```powershell
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Or from the project root (`churn prediction/`):

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

## Interactive API Docs

- **Swagger UI**: `http://127.0.0.1:8000/docs`
- **ReDoc**: `http://127.0.0.1:8000/redoc`
- **OpenAPI JSON**: `http://127.0.0.1:8000/openapi.json`

## Run Automated Tests

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest -v
```
