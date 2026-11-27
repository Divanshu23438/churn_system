# Telecom Customer Retention & Churn Prediction Backend

High-performance Python + FastAPI backend for **TeleGuard Enterprise**, predicting telecommunication customer churn with a unified scikit-learn preprocessing pipeline and pre-trained XGBoost classification model.

## Key Capabilities & Production Architecture

- **Pre-trained XGBoost Classification Model**: Serialized inside `artifacts/churn_pipeline.joblib` and `artifacts/xgboost_model.joblib`.
- **Zero Retraining on Startup**: Loads the pre-trained pipeline, one-hot encoders, scalers, metadata, evaluation reports, and dataset predictions once into memory during application lifespan startup.
- **TreeSHAP Individual Feature Explainability**: Evaluates instance-level log-odds contributions (`pred_contribs=True`) using native XGBoost C++ booster prediction on the transformed feature vector without external dependencies. Returns exact top positive (`Increases Churn`) and negative (`Reduces Churn`) drivers for individual customer predictions and customer profiles.
- **29 Model Input Features**: Validates all 29 demographic, billing, contract, and usage features via Pydantic (`CustomerFeaturesInput`) with strict numeric bounds and categorical validation.
- **CustomerID Invariance**: `CustomerID` is never fed to the model feature matrix; it is preserved as an tracking identifier across individual and bulk responses.
- **Risk Segmentation Strategy**:
  - **Low Risk**: `churn_probability < 0.30`
  - **Medium Risk**: `0.30 <= churn_probability < 0.60`
  - **High Risk**: `churn_probability >= 0.60` (classification threshold = `0.60`)

---

## 29 Model Features Specification

### Numeric Features (7)
| Feature | Type | Range / Constraints | Description |
| :--- | :--- | :--- | :--- |
| `Age` | Integer | 18 – 120 | Customer age in years |
| `NumberofDependents` | Integer | 0 – 20 | Number of dependent children/relatives |
| `Number_of_Referrals` | Integer | 0 – 50 | Total referrals made |
| `TenureinMonths` | Integer | 0 – 120 | Account tenure in months |
| `AvgMonthlyLongDistanceCharges` | Float | 0.0 – 500.0 | Average monthly toll / long distance spend |
| `AvgMonthlyGBDownload` | Float | 0.0 – 1000.0 | Data consumed in GB per month |
| `MonthlyCharge` | Float | 0.01 – 500.0 | Total monthly recurring subscription bill |

### Categorical Features (22)
| Feature | Valid Values |
| :--- | :--- |
| `Gender` | `Male`, `Female` |
| `Under30` | `Yes`, `No` |
| `SeniorCitizen` | `Yes`, `No` |
| `Married` | `Yes`, `No` |
| `Dependents` | `Yes`, `No` |
| `ReferredaFriend` | `Yes`, `No` |
| `Offer` | `No Offer`, `Offer A`, `Offer B`, `Offer C`, `Offer D`, `Offer E` |
| `PhoneService` | `Yes`, `No` |
| `MultipleLines` | `Yes`, `No` |
| `InternetService` | `Yes`, `No` |
| `InternetType` | `No Internet`, `DSL`, `Fiber Optic`, `Cable` |
| `OnlineSecurity` | `Yes`, `No` |
| `OnlineBackup` | `Yes`, `No` |
| `DeviceProtectionPlan` | `Yes`, `No` |
| `PremiumTechSupport` | `Yes`, `No` |
| `StreamingTV` | `Yes`, `No` |
| `StreamingMovies` | `Yes`, `No` |
| `StreamingMusic` | `Yes`, `No` |
| `UnlimitedData` | `Yes`, `No` |
| `Contract` | `Month-to-Month`, `One Year`, `Two Year` |
| `PaperlessBilling` | `Yes`, `No` |
| `PaymentMethod` | `Bank Withdrawal`, `Credit Card`, `Mailed Check` |

---

## API Endpoints

### System & Health
- `GET /health` and `GET /api/v1/health` — Returns service readiness, model loading state, threshold, total dataset customers, and timestamp.

### Predictions & Inference
- `POST /api/v1/predict` — Single customer inference. Returns `churn_probability`, `predicted_churn` (0 or 1), `churn_label` ("Yes" or "No"), `risk_category` ("Low Risk", "Medium Risk", "High Risk"), `threshold_used`, `retention_recommendations`, and `feature_contributions` (TreeSHAP).
- `POST /api/v1/predict/bulk` — JSON array batch inference (up to 5,000 customers).
- `POST /api/v1/predict/bulk-csv` — Multipart CSV file batch inference. Validates CSV headers against required 29 features and returns batch summary and row predictions.

### Analytics & Customer Directory
- `GET /api/v1/dashboard/summary` — High-level KPI metrics, revenue exposure, risk distribution, and contract breakdown.
- `GET /api/v1/dashboard/churn-distribution` — Churn rates by contract, internet type, payment method, and tenure cohorts.
- `GET /api/v1/dashboard/risk-distribution` — Risk tier distributions with optional dataset split filtering (`all`, `train`, `test`).
- `GET /api/v1/dashboard/recommendations` — Prescriptive retention strategies and projected churn reduction.
- `GET /api/v1/dashboard/model-performance` — Accuracy, ROC-AUC, precision, recall, confusion matrix, and threshold sweep table.
- `GET /api/v1/customers` — Paginated and filterable customer directory.
- `GET /api/v1/customers/{customer_id}` — Full customer profile with historical attributes, predictions, and TreeSHAP explainability.
- `GET /api/v1/customers/metadata` — Permitted categorical choices and numeric validation ranges.

---

## Starting the Backend

### Windows One-Click Launchers (from project root)
```cmd
run_backend.bat
```
or
```powershell
.\run_backend.ps1
```

### Manual CLI Command (from `backend/` directory)
```powershell
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Interactive OpenAPI Swagger UI is available at:
`http://127.0.0.1:8000/docs`

---

## Running Automated Tests

```powershell
cd backend
..\.venv\Scripts\pytest.exe -v
```
All 9 test suites validate root docs, health endpoints, single prediction invariants, Pydantic validation errors, bulk JSON, bulk CSV uploads, dashboard telemetry, and customer directory endpoints.
