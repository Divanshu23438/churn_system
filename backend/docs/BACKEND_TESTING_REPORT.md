# Backend Testing Report — Telecom Customer Retention & Churn Prediction API

## 1. Test Environment

- **Runtime**: Python `3.13.5` (`.venv`)
- **Framework**: FastAPI `0.165.0`, Uvicorn `0.54.0`, Pydantic `2.14.4`
- **ML Stack**: `scikit-learn 1.9.1`, `xgboost 3.4.1`, `pandas 3.1.1`, `joblib 1.6.0`
- **Server**: `uvicorn app.main:app --host 127.0.0.1 --port 8000`

---

## 2. Automated Pytest Suite (`backend/tests/test_api.py`)

Command executed:

```powershell
..\.venv\Scripts\python.exe -m pytest -v
```

Result: **9 / 9 tests passed in 4.85s**

| Test Case | Coverage | Status |
| :--- | :--- | :---: |
| `test_root_and_swagger_docs` | `GET /`, `GET /docs` (Swagger UI), `GET /openapi.json` | PASS |
| `test_health_endpoint` | `GET /health` model/dataset preload confirmation (`7,043` records, threshold `0.6`) | PASS |
| `test_predict_individual_and_customer_id_invariance` | `POST /api/v1/predict` single inference, `CustomerID` exclusion from ML features, risk tiers | PASS |
| `test_predict_individual_validation_error` | `POST /api/v1/predict` structured `422` error on invalid age/contract | PASS |
| `test_predict_bulk_json` | `POST /api/v1/predict/bulk` JSON batch prediction and summary aggregation | PASS |
| `test_predict_bulk_csv_using_actual_dataset_rows` | `POST /api/v1/predict/bulk-csv` CSV upload using actual dataset rows & `CustomerID` retention | PASS |
| `test_predict_bulk_csv_validation_errors` | `POST /api/v1/predict/bulk-csv` `400` non-CSV rejection & `422` missing columns error | PASS |
| `test_dashboard_endpoints` | `GET /api/v1/dashboard/{summary,churn-distribution,risk-distribution,model-performance}` | PASS |
| `test_customers_and_metadata_endpoints` | `GET /api/v1/customers`, `GET /api/v1/customers/{customer_id}`, `404`, `GET /api/v1/metadata` | PASS |

---

## 3. Live Uvicorn Server & Restart Persistence Verification

### Run 1 — Live Endpoint Verification (`PID 23352`)

Actual Uvicorn server log:

```text
INFO:     Started server process [23352]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     127.0.0.1:65261 - "GET /health HTTP/1.1" 200 OK
INFO:     127.0.0.1:65261 - "POST /api/v1/predict HTTP/1.1" 200 OK
INFO:     127.0.0.1:65261 - "POST /api/v1/predict/bulk HTTP/1.1" 200 OK
INFO:     127.0.0.1:65261 - "POST /api/v1/predict/bulk-csv HTTP/1.1" 200 OK
INFO:     127.0.0.1:65261 - "GET /api/v1/dashboard/summary HTTP/1.1" 200 OK
INFO:     127.0.0.1:65261 - "GET /api/v1/dashboard/churn-distribution HTTP/1.1" 200 OK
INFO:     127.0.0.1:65261 - "GET /api/v1/dashboard/risk-distribution HTTP/1.1" 200 OK
INFO:     127.0.0.1:65261 - "GET /api/v1/dashboard/model-performance HTTP/1.1" 200 OK
INFO:     127.0.0.1:65261 - "GET /api/v1/customers?page=1&page_size=3 HTTP/1.1" 200 OK
INFO:     127.0.0.1:65261 - "GET /api/v1/customers/8779-QRDMV HTTP/1.1" 200 OK
INFO:     127.0.0.1:65261 - "GET /api/v1/metadata HTTP/1.1" 200 OK
INFO:     127.0.0.1:65261 - "GET /docs HTTP/1.1" 200 OK
```

Observed response highlights (Run 1):
- `GET /health`: `status = "healthy"`, `model_loaded = true`, `dataset_loaded = true`, `threshold = 0.6`, `total_dataset_customers = 7043`, `trained_at_utc = "2026-11-26T06:13:21.587795+00:00"`
- `POST /api/v1/predict` (`8779-QRDMV`): `churn_probability = 0.983396`, `predicted_churn = 1`, `risk_category = "High Risk"`
- `POST /api/v1/predict/bulk` (2 customers): `total_customers = 2`, `predicted_churn_count = 1`, `predicted_retained_count = 1`, `average_churn_probability = 0.4938`
- `POST /api/v1/predict/bulk-csv` (5 rows from `TelcoCustomerChurn (1).csv`): `total_customers = 5`, `predicted_churn_count = 5`, `average_churn_probability = 0.9214`
- `GET /api/v1/dashboard/summary`: `total_customers = 7043`, `actual_churn_rate_percent = 26.54`
- `GET /api/v1/dashboard/risk-distribution`: `Low Risk = 3976`, `Medium Risk = 956`, `High Risk = 2111`
- `GET /api/v1/dashboard/model-performance`: `accuracy = 0.8538`, `precision = 0.701`, `recall = 0.7834`, `f1_score = 0.7399`, `roc_auc = 0.9131`, `pr_auc = 0.7951`
- `GET /api/v1/customers?page=1&page_size=3`: `total_items = 7043`
- `GET /api/v1/customers/8779-QRDMV`: `churn_probability = 0.983396`, `risk_category = "High Risk"`, `actual_churn = 1`

### Run 2 — Model Loading Verification After Full Server Restart (`PID 21792`)

Process `23352` was terminated, and a brand-new Uvicorn server (`PID 21792`) was started from disk without running training:

```text
INFO:     Started server process [21792]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     127.0.0.1:65266 - "GET /health HTTP/1.1" 200 OK
INFO:     127.0.0.1:65266 - "POST /api/v1/predict HTTP/1.1" 200 OK
```

- `GET /health` returned the exact same `trained_at_utc = "2026-11-26T06:13:21.587795+00:00"`, confirming the serialized pipeline (`artifacts/churn_pipeline.joblib`) loaded directly from disk without retraining.
- `POST /api/v1/predict` for `8779-QRDMV` returned identical `churn_probability = 0.983396` and `risk_category = "High Risk"`.
