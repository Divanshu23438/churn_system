# TeleGuard Enterprise — Production Deployment Guide

Production deployment guide for the **Customer Retention & Churn Prediction System** (**React + Vite** on **Vercel**, **FastAPI + XGBoost** on **Render**, source code on **GitHub**).

---

## 1. Project Architecture

- **Frontend (`frontend/`)**: React 19, TypeScript, Vite 8, Tailwind CSS, React Router (`BrowserRouter`).
  - Centralized API client in [api.ts](frontend/src/services/api.ts) using `VITE_API_BASE_URL` (normalized by `resolveApiBaseUrl()`).
  - JWT-authenticated session flow with [LoginModal.tsx](frontend/src/components/LoginModal.tsx) and automatic `401` session expiration handling.
- **Backend (`backend/`)**: Python 3.13, FastAPI, Uvicorn, Pydantic v2, Scikit-learn, XGBoost.
  - Entrypoint: `app.main:app` in [main.py](backend/app/main.py).
  - Loads pre-trained ML artifacts and dataset analytics once during startup `lifespan()` — **no model retraining at startup**.
  - **Stateless Production Auth Mode (`ALLOW_ENV_AUTH_FALLBACK=true`)**: Validates login credentials against `ADMIN_USERNAME` and `ADMIN_PASSWORD` using constant-time comparison, issues signed HS256 JWTs, and uses thread-safe in-memory TTL stores for login rate limiting and token revocation (zero PostgreSQL or Redis cost required).
  - **Optional Database/Cache**: PostgreSQL (`DATABASE_URL`) and Redis (`REDIS_URL`) remain fully supported via `get_optional_db` and Redis-backed stores if added later.
- **Machine Learning Artifacts (`backend/artifacts/` & `TelcoCustomerChurn.csv`)**:
  - `churn_pipeline.joblib` — Unified scikit-learn `Pipeline` (`ColumnTransformer` + `XGBClassifier`)
  - `preprocessor.joblib` — Fitted numeric (`SimpleImputer` + `StandardScaler`) and categorical (`SimpleImputer` + `OneHotEncoder`) preprocessor
  - `xgboost_model.joblib` — Fitted `XGBClassifier`
  - `model_metadata.json` — Feature schema (29 features), decision threshold (`0.60`), risk tiers, and library versions (`scikit-learn 1.9.1`, `xgboost 3.4.1`, `pandas 3.1.1`)
  - `evaluation_report.json` — Held-out test metrics and threshold sweep
  - `dataset_predictions.csv` — Precomputed predictions for 7,043 telecom customers
  - `TelcoCustomerChurn.csv` (repo root) — Raw customer profile dataset used for customer detail lookups

---

## 2. Deployment Architecture

```text
Browser (User)
   │
   ├──► Vercel (Static SPA + CDN + SPA Rewrites via frontend/vercel.json)
   │       └── VITE_API_BASE_URL=https://<your-render-service>.onrender.com
   │
   └──► Render Web Service (Python 3.13 + Uvicorn single worker)
           ├── rootDir: backend
           ├── uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1 --proxy-headers --forwarded-allow-ips="*"
           └── Loads backend/artifacts/* + ../TelcoCustomerChurn.csv
```

> **Important (`--workers 1`)**: Keep `--workers 1` when running without Redis so in-memory login rate limiting and JWT revocation state stay consistent within the single worker process.

---

## 3. Prerequisites

- GitHub repository: `https://github.com/hs7438577-bit/customer-churn.git`
- A [Render](https://render.com) account (connected to your GitHub account)
- A [Vercel](https://vercel.com) account (connected to your GitHub account)
- Local development tools (for local runs/testing): Python 3.13+, Node.js 20+, npm 10+

---

## 4. Local Setup Instructions

### 4.1 Backend (Windows PowerShell)

```powershell
# From repository root
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

# Start FastAPI backend locally
.\run_backend.ps1
# Or manually:
cd backend
..\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload
```

Backend URLs:
- API Root: `http://127.0.0.1:8000/`
- Health Check: `http://127.0.0.1:8000/health`
- Swagger Docs: `http://127.0.0.1:8000/docs`

### 4.2 Frontend

```powershell
cd frontend
npm install
npm run dev
```

Frontend runs at `http://localhost:5173`. Vite proxies `/api/*` and `/health` to `http://127.0.0.1:8000`.

---

## 5. Backend Deployment on Render

The repository includes a Render Blueprint at [render.yaml](render.yaml).

### Option A: Deploy via Render Blueprint (`render.yaml`) — Recommended

1. Push your latest commits to GitHub (`main` branch).
2. In the Render Dashboard, click **New + → Blueprint**.
3. Select the `hs7438577-bit/customer-churn` repository.
4. Render detects `render.yaml` (`teleguard-churn-api`, Python runtime, `rootDir: backend`).
5. When prompted for `sync: false` environment variables:
   - `ADMIN_PASSWORD`: Enter a strong password (minimum 12 characters; do **not** use defaults like `admin123` or `change-admin-password-in-production`).
   - `FRONTEND_URL`: Enter your Vercel production URL (e.g. `https://customer-churn.vercel.app`, no trailing slash). You can leave this blank initially and update it immediately after deploying Vercel.
   - `CORS_ORIGINS` (optional): Comma-separated allowed origins if you have multiple domains.
   - `CORS_ORIGIN_REGEX` (optional): e.g. `https://.*\.vercel\.app` if you want Vercel preview deployments to work.
6. Click **Apply** to build and start the service.
7. Verify `https://<your-render-service>.onrender.com/health` returns `200 OK` with `"model_loaded": true`.

### Option B: Manual Render Web Service Configuration

If creating a Web Service manually in Render:
- **Repository**: `https://github.com/hs7438577-bit/customer-churn`
- **Branch**: `main`
- **Root Directory**: `backend`
- **Runtime**: `Python 3`
- **Build Command**: `pip install --upgrade pip && pip install -r requirements.txt`
- **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1 --proxy-headers --forwarded-allow-ips="*"`
- **Health Check Path**: `/health`

---

## 6. Frontend Deployment on Vercel

1. In the Vercel Dashboard, click **Add New… → Project**.
2. Import `hs7438577-bit/customer-churn`.
3. Configure **Project Settings**:
   - **Framework Preset**: `Vite`
   - **Root Directory**: `frontend`
   - **Build Command**: `npm run build`
   - **Output Directory**: `dist`
   - **Install Command**: `npm install` (or `npm ci`)
4. Under **Environment Variables**, add:
   - `VITE_API_BASE_URL` = `https://<your-render-service>.onrender.com`
5. Deploy. Vercel uses [frontend/vercel.json](frontend/vercel.json) for SPA client-side route rewrites (`/(.*) -> /index.html`).
6. Copy your live Vercel URL (e.g. `https://your-app.vercel.app`), set it as `FRONTEND_URL` in Render's Environment settings, and redeploy/restart the Render service so CORS permits the Vercel origin.

---

## 7. Environment Variables

### Backend (Render)

| Variable | Required | Example / Default | Description |
| :--- | :--- | :--- | :--- |
| `PYTHON_VERSION` | Yes | `3.13.2` | Ensures ABI & pickle compatibility with `churn_pipeline.joblib` |
| `ENVIRONMENT` | Yes | `production` | Enables strict production secret & CORS rules |
| `APP_ENV` | Yes | `production` | Alias for `ENVIRONMENT` |
| `AUTH_ENABLED` | Yes | `true` | Enforces JWT authentication on API routes |
| `ALLOW_ENV_AUTH_FALLBACK` | Yes (without DB) | `true` | Authenticates `ADMIN_USERNAME`/`ADMIN_PASSWORD` from env when `DATABASE_URL` is unset |
| `AUTH_SECRET_KEY` | Yes | *(auto-generated ≥32 chars)* | HS256 JWT signing secret (must not contain `default`) |
| `ADMIN_USERNAME` | Yes | `admin` | Administrator login username |
| `ADMIN_PASSWORD` | Yes | *(strong password)* | Administrator login password (rejects weak/default strings in prod) |
| `FRONTEND_URL` | Yes | `https://your-app.vercel.app` | Deployed Vercel origin automatically added to `CORS_ORIGINS` |
| `CORS_ORIGINS` | Optional | `https://your-app.vercel.app` | Comma-separated list of permitted origins |
| `CORS_ORIGIN_REGEX` | Optional | `https://.*\.vercel\.app` | Regex for dynamic preview origins |
| `DATASET_PATH` | Yes | `../TelcoCustomerChurn.csv` | Path to raw customer dataset CSV |
| `DEFAULT_THRESHOLD` | No | `0.60` | Churn classification probability threshold |

### Frontend (Vercel)

| Variable | Required | Example | Description |
| :--- | :--- | :--- | :--- |
| `VITE_API_BASE_URL` | Yes | `https://teleguard-churn-api.onrender.com` | Base URL of the deployed Render FastAPI service |

---

## 8. API Endpoints

| Method | Path | Auth Required | Purpose |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | No | Service metadata & Swagger/ReDoc links |
| `GET` | `/health` | No | Readiness probe (`model_loaded`, `dataset_loaded`, `threshold`) |
| `GET` | `/api/v1/health` | No | Versioned health check used by frontend header |
| `POST` | `/api/v1/auth/login` | No | Authenticate username/password (JSON) and issue JWT |
| `POST` | `/api/v1/auth/token` | No | OAuth2 password form login (Swagger UI) |
| `GET` | `/api/v1/auth/me` | Bearer JWT | Return current authenticated user & role |
| `POST` | `/api/v1/auth/logout` | Bearer JWT | Revoke active JWT token |
| `POST` | `/api/v1/predict` | Admin / Analyst | Single customer prediction + TreeSHAP contributions |
| `POST` | `/api/v1/predict/report` | Admin / Analyst | Prediction + full markdown/JSON/CSV audit report |
| `POST` | `/api/v1/predict/bulk` | Admin / Analyst | JSON batch prediction (up to 5,000 rows) |
| `POST` | `/api/v1/predict/bulk-csv` | Admin / Analyst | Multipart CSV upload batch prediction (max 10 MB / 10,000 rows) |
| `GET` | `/api/v1/dashboard/summary` | Bearer JWT | Executive KPIs, risk counts, revenue at risk |
| `GET` | `/api/v1/dashboard/churn-distribution` | Bearer JWT | Churn rates by contract, internet, payment, offer, tenure |
| `GET` | `/api/v1/dashboard/risk-distribution` | Bearer JWT | Risk tier breakdown (`train`, `test`, or full dataset) |
| `GET` | `/api/v1/dashboard/model-performance` | Bearer JWT | Held-out test metrics, confusion matrix, feature importances |
| `GET` | `/api/v1/dashboard/recommendations` | Bearer JWT | Retention playbooks summary |
| `GET` | `/api/v1/customers` | Bearer JWT | Paginated, filterable, sortable customer list |
| `GET` | `/api/v1/customers/metadata` | Bearer JWT | Model schema, feature options, numeric bounds |
| `GET` | `/api/v1/customers/{customer_id}` | Bearer JWT | Full customer profile + TreeSHAP feature explanation |

---

## 9. Model File Requirements

All of the following files **must remain committed in Git** for Render startup:
- `backend/artifacts/churn_pipeline.joblib`
- `backend/artifacts/preprocessor.joblib`
- `backend/artifacts/xgboost_model.joblib`
- `backend/artifacts/model_metadata.json`
- `backend/artifacts/evaluation_report.json`
- `backend/artifacts/dataset_predictions.csv`
- `TelcoCustomerChurn.csv`

Library version compatibility is enforced in `backend/requirements.txt` (`scikit-learn==1.9.1`, `xgboost>=3.4.1,<4.0`, `pandas>=3.1.1,<4.0`, `numpy>=2.5.0,<3.0`, `joblib>=1.6.0,<2.0`).

---

## 10. Testing Instructions

### Local Pre-Deployment Checks

```powershell
# Backend full test suite
.\.venv\Scripts\python.exe -m pytest backend\tests -v

# Frontend lint & production build
cd frontend
npm run lint
npm run build
```

### Live Post-Deployment Verification (PowerShell / curl)

1. **Health Check**:
   ```bash
   curl -i https://<render-url>/health
   ```
   Expect `200 OK`, `"model_loaded": true`, `"dataset_loaded": true`, `"threshold": 0.6`.
2. **Swagger UI**: Open `https://<render-url>/docs`.
3. **Login**:
   ```bash
   curl -X POST https://<render-url>/api/v1/auth/login \
     -H "Content-Type: application/json" \
     -d '{"username":"admin","password":"<YOUR_ADMIN_PASSWORD>"}'
   ```
4. **Single Prediction** (using `access_token` from login):
   ```bash
   curl -X POST https://<render-url>/api/v1/predict \
     -H "Authorization: Bearer <TOKEN>" \
     -H "Content-Type: application/json" \
     -d '{"Gender":"Female","Age":52,"Under30":"No","SeniorCitizen":"No","Married":"No","Dependents":"No","NumberofDependents":0,"ReferredaFriend":"No","Number_of_Referrals":0,"TenureinMonths":2,"Offer":"No Offer","PhoneService":"Yes","AvgMonthlyLongDistanceCharges":32.4,"MultipleLines":"Yes","InternetService":"Yes","InternetType":"Fiber Optic","AvgMonthlyGBDownload":68.0,"OnlineSecurity":"No","OnlineBackup":"No","DeviceProtectionPlan":"No","PremiumTechSupport":"No","StreamingTV":"Yes","StreamingMovies":"Yes","StreamingMusic":"Yes","UnlimitedData":"Yes","Contract":"Month-to-Month","PaperlessBilling":"Yes","PaymentMethod":"Bank Withdrawal","MonthlyCharge":104.8}'
   ```
5. **Frontend**: Visit `https://<vercel-url>/`, verify header badge shows **Connected**, sign in via the Login modal, test Overview, Analytics, Risk Analysis, Customers, Predict (Single + CSV upload), Recommendations, and Model Performance, and refresh a sub-route like `/predict` to verify `vercel.json` SPA rewrites.

---

## 11. Common Deployment Errors & Solutions

| Symptom | Cause | Fix |
| :--- | :--- | :--- |
| Backend crashes on startup with `AUTH_SECRET_KEY` or `ADMIN_PASSWORD` `ValueError` | Production security validator rejects placeholder or `<32` char secrets | Set a strong `ADMIN_PASSWORD` and ensure `AUTH_SECRET_KEY` is ≥32 chars without `"default"` |
| `POST /api/v1/auth/login` returns `503 database error` | `DATABASE_URL` is unset and `ALLOW_ENV_AUTH_FALLBACK` is `false` | Set `ALLOW_ENV_AUTH_FALLBACK=true` on Render |
| Browser shows CORS error calling Render from Vercel | `FRONTEND_URL` / `CORS_ORIGINS` missing exact Vercel origin or has trailing `/` | Set `FRONTEND_URL=https://your-app.vercel.app` (exact origin, no trailing slash) in Render |
| Refreshing `/predict` or `/customers` on Vercel returns `404` | Missing SPA rewrite rules | Ensure [frontend/vercel.json](frontend/vercel.json) is committed inside `frontend/` and Vercel Root Directory is `frontend` |
| Render fails to find `TelcoCustomerChurn.csv` | `DATASET_PATH` not pointing to repo root | Ensure `DATASET_PATH=../TelcoCustomerChurn.csv` when `rootDir` is `backend` |
| `scikit-learn` pickle mismatch error | Installed `scikit-learn` differs from `1.9.1` | Keep `scikit-learn==1.9.1` in `backend/requirements.txt` and `PYTHON_VERSION=3.13.2` |
| Render cold start takes 30–60s on first request | Free Render tier spins down after 15 min idle | Expected on free tier; frontend health check will transition from `Checking`/`Disconnected` to `Connected` once awake |
