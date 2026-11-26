# API Documentation — Telecom Customer Retention & Churn Prediction System

Base URL (local development): `http://127.0.0.1:8000`  
Interactive Swagger UI: `http://127.0.0.1:8000/docs`  
Interactive ReDoc: `http://127.0.0.1:8000/redoc`

---

## Endpoints Overview

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/` | API overview and documentation links |
| `GET` | `/health` | Readiness check confirming model pipeline and dataset are loaded |
| `POST` | `/api/v1/predict` | Individual customer churn prediction + risk tier + recommendations |
| `POST` | `/api/v1/predict/bulk` | Batch churn prediction from JSON array of customers |
| `POST` | `/api/v1/predict/bulk-csv` | Batch churn prediction from uploaded `.csv` file |
| `GET` | `/api/v1/dashboard/summary` | Executive dashboard KPIs, revenue exposure, top churn reasons |
| `GET` | `/api/v1/dashboard/churn-distribution` | Actual vs predicted churn across segments |
| `GET` | `/api/v1/dashboard/risk-distribution` | Customer count, churn rate, and revenue per risk tier |
| `GET` | `/api/v1/dashboard/model-performance` | Held-out test metrics, confusion matrix, threshold sweep, feature importances |
| `GET` | `/api/v1/customers` | Paginated, filterable, sortable customer predictions directory |
| `GET` | `/api/v1/customers/{customer_id}` | Full profile, prediction, and recommendations for a customer |
| `GET` | `/api/v1/metadata` | Feature schema, valid categorical options, numeric ranges, threshold |

---

## Validation & Error Format

All endpoints validate inputs using Pydantic schemas and FastAPI query/file validators.

- `400 Bad Request`: Invalid file type, empty CSV, malformed CSV, or invalid sort option.
- `404 Not Found`: Unknown `CustomerID` or unknown data split.
- `413 Content Too Large`: CSV upload exceeding 10,000 rows per request.
- `422 Unprocessable Entity`: Missing required fields, out-of-range numeric values, or invalid categorical values.
- `500 Internal Server Error`: Unexpected server errors.

Standard error payload:

```json
{
  "error": "Validation Error",
  "detail": [ ... ]
}
```

---

## Key Endpoint Details

### 1. `POST /api/v1/predict`
Predicts churn probability (`0.0` to `1.0`), binary prediction (`0` / `1` using threshold `0.60`), risk tier (`Low Risk`, `Medium Risk`, `High Risk`), and targeted retention recommendations for one customer.

- Optional `CustomerID` is excluded from ML model features and echoed back in `customer_id`.
- Required 29 features: `Gender`, `Age`, `Under30`, `SeniorCitizen`, `Married`, `Dependents`, `NumberofDependents`, `ReferredaFriend`, `Number_of_Referrals`, `TenureinMonths`, `Offer`, `PhoneService`, `AvgMonthlyLongDistanceCharges`, `MultipleLines`, `InternetService`, `InternetType`, `AvgMonthlyGBDownload`, `OnlineSecurity`, `OnlineBackup`, `DeviceProtectionPlan`, `PremiumTechSupport`, `StreamingTV`, `StreamingMovies`, `StreamingMusic`, `UnlimitedData`, `Contract`, `PaperlessBilling`, `PaymentMethod`, `MonthlyCharge`.

### 2. `POST /api/v1/predict/bulk`
Accepts `{ "customers": [ ... ] }` (1 to 5,000 customer objects) and returns:
- `summary`: `total_customers`, `predicted_churn_count`, `predicted_retained_count`, `predicted_churn_rate_percent`, `average_churn_probability`, `risk_distribution`
- `predictions`: list of per-customer `PredictionResult` objects

### 3. `POST /api/v1/predict/bulk-csv`
Multipart form-data upload (`file`: `.csv`). Automatically strips whitespace, normalizes `Offer` (`No Offer`) and `InternetType` (`No Internet`), retains `CustomerID` if present, drops any extra columns (such as target/leakage columns), and applies the exact fitted preprocessing + XGBoost pipeline.

### 4. `GET /api/v1/dashboard/summary`
Returns dataset and model-derived metrics including total customers, actual vs predicted churn rate, average monthly charge, average tenure, total monthly revenue, high-risk monthly revenue at risk, risk distribution, top 5 churn reasons, and contract breakdown.

### 5. `GET /api/v1/dashboard/churn-distribution`
Returns overall actual vs predicted churn counts plus segmented breakdowns by `Contract`, `InternetType`, `PaymentMethod`, `Offer`, and `TenureCohort`.

### 6. `GET /api/v1/dashboard/risk-distribution`
Optional query parameter `data_split` (`train` or `test`). Returns counts, percentages, actual churners, actual churn rate, average churn probability, and monthly revenue for `Low Risk`, `Medium Risk`, and `High Risk`.

### 7. `GET /api/v1/dashboard/model-performance`
Returns evaluation metrics (`accuracy`, `precision`, `recall`, `f1_score`, `roc_auc`, `pr_auc`), `confusion_matrix`, `classification_report`, `validation_threshold_sweep`, and `top_feature_importances`.

### 8. `GET /api/v1/customers`
Query parameters:
- `page` (default `1`), `page_size` (default `20`, max `200`)
- `risk_category` (`Low Risk` | `Medium Risk` | `High Risk`)
- `predicted_churn` (`0` | `1`), `actual_churn` (`0` | `1`)
- `contract` (`Month-to-Month` | `One Year` | `Two Year`)
- `search` (case-insensitive substring match on `CustomerID`)
- `sort_by` (`Churn_Probability` | `MonthlyCharge` | `TenureinMonths` | `Age` | `CustomerID` | `CLTV`), `sort_order` (`asc` | `desc`)
