# TeleGuard - Enterprise Churn Prediction & Retention Frontend

Modern React + TypeScript + Tailwind CSS enterprise dashboard for telecom customer retention, diagnostics, and ML-powered churn prediction.

## Features

- **Design System Fidelity**: Implements tokens from `enterprise_telephony_analytics/DESIGN.md` (Plus Jakarta Sans, Inter, Material Symbols Outlined, zero-shadow hairline styling, and dark mode theme persistence).
- **Persistent Shell Layout**: 240px fixed navigation sidebar with route indicator, global Customer ID search bar, region selector, notifications, and dark/light theme toggle.
- **7 Comprehensive Dashboard Routes**:
  1. `/` or `/overview`: **Overview Dashboard** — Executive KPIs, Churn vs. Retention trajectory SVG curves, Risk segmentation, and live priority retention queue.
  2. `/analytics`: **Churn Analytics** — Segmented attrition rates across contracts, internet technologies, and billing channels, plus cohort retention matrix.
  3. `/risk-analysis`: **Risk Stratification** — Train/Test split analysis, SHAP risk factor correlation, and revenue exposure breakdown.
  4. `/customers`: **Customer Management** — Searchable and filterable directory (contract, risk tier, sort order) with paginated list and interactive profile drawer modal.
  5. `/predict`: **Churn Prediction** — Interactive Single Customer Inference modal form (`POST /api/v1/predict`), Bulk CSV Batch Inference upload (`POST /api/v1/predict/bulk-csv`), and live high-risk watchlist.
  6. `/recommendations`: **Retention Recommendations** — Prescriptive AI retention playbooks, omnichannel conversion metrics, and one-click incentive dispatch actions.
  7. `/model-performance`: **Model Performance** — Test set metrics (ROC-AUC 0.846), discrimination curves, confusion matrix, and interactive threshold sweep simulator (0.20 to 0.80).

## Running the Application

### 1. Start the FastAPI Backend
```powershell
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
API Documentation will be available at: `http://127.0.0.1:8000/docs`

### 2. Start the Frontend Dev Server
```powershell
cd frontend
npm run dev
```
Open `http://localhost:5173` in your browser. API requests to `/api/*` are automatically proxied to `http://127.0.0.1:8000`.

### 3. Build for Production
```powershell
cd frontend
npm run build
```
Generates production assets in `frontend/dist/`.
