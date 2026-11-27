# TeleGuard Enterprise — Churn Prediction & Retention Frontend

Modern React 19 + TypeScript + Vite + Tailwind CSS enterprise dashboard for telecommunication customer retention, diagnostic telemetry, and live ML-powered churn prediction.

## Highlights & Integrated Capabilities

- **Figma Design & Warm Creamy Beige Styling**: Precision-styled with custom theme tokens (`#fdf1e3` creamy beige background, Material Symbols Outlined, zero-shadow hairline styling, and responsive layout).
- **Persistent Header Health Indicator**: Polls `GET /api/v1/health` with automatic 30s refresh and manual click-to-retry. Renders real-time connection status pill (`Connected`, `Checking`, `Disconnected`).
- **7 Live Enterprise Dashboard Views**:
  1. `/` or `/overview`: **Executive Overview** — 4 core KPIs, Churn vs. Retention trajectory, risk segmentation, and priority retention queue.
  2. `/analytics`: **Churn Analytics** — Segmented attrition rates across contracts, internet technologies, and billing channels, plus cohort retention matrix.
  3. `/risk-analysis`: **Risk Stratification** — Train/Test split analysis, SHAP risk factor correlation, and monthly revenue exposure breakdown.
  4. `/customers`: **Customer Management** — Searchable and filterable directory (contract, risk tier, sort order) with paginated list and interactive profile drawer modal with TreeSHAP explainability.
  5. `/predict`: **XGBoost Inference Engine** —
     - **Single Customer Prediction Form**: 29 input parameters organized into 5 clean tabs (`Account & Contract`, `Demographics & Household`, `Phone & Referrals`, `Internet & Tech Services`, `Media & Marketing Offer`), with instant preset profiles (`High-Risk Profile`, `Low-Risk Profile`), client-side validation, probability gauge, risk classification badge, and TreeSHAP feature explainability chips.
     - **Bulk CSV Batch Inference**: Multipart CSV file drag-and-drop, client-side `.csv` extension validation, file name & size display, **Download Sample CSV Template** button, batch summary metrics cards, preview table, and **Download Predictions CSV** button.
  6. `/recommendations`: **Retention Strategies** — Prescriptive AI retention playbooks, omnichannel conversion metrics, and one-click incentive dispatch actions.
  7. `/model-performance`: **Model Performance** — Test set metrics (ROC-AUC 0.846), discrimination curves, confusion matrix, and interactive threshold sweep simulator (0.20 to 0.80).

---

## 29 Model Features Supported in UI

The single inference form covers all 29 input features:
- **Demographics**: `Gender`, `Age`, `Under30`, `SeniorCitizen`, `Married`, `Dependents`, `NumberofDependents`
- **Referrals & Account**: `CustomerID`, `ReferredaFriend`, `Number_of_Referrals`, `TenureinMonths`, `Contract`, `PaperlessBilling`, `PaymentMethod`, `MonthlyCharge`
- **Phone Services**: `PhoneService`, `MultipleLines`, `AvgMonthlyLongDistanceCharges`
- **Internet & Security**: `InternetService`, `InternetType`, `AvgMonthlyGBDownload`, `UnlimitedData`, `OnlineSecurity`, `OnlineBackup`, `DeviceProtectionPlan`, `PremiumTechSupport`
- **Media & Offers**: `StreamingTV`, `StreamingMovies`, `StreamingMusic`, `Offer`

---

## Local Development & Setup

### Prerequisites
- Node.js 18+ (tested with Node 20+)
- FastAPI backend running on `http://127.0.0.1:8000`

### 1. Install Dependencies
```bash
npm install
```

### 2. Start Vite Development Server
```bash
npm run dev
```
Open `http://localhost:5173` in your browser. Vite automatically proxies `/api/*` requests to `http://127.0.0.1:8000`.

### 3. Production Build & Linting
```bash
npm run build
```
Generates production assets in `dist/`.
