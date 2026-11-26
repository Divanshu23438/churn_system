# Model Evaluation Report — XGBoost Customer Churn Classifier

## 1. Dataset & Feature Engineering Summary

- **Source Dataset**: `TelcoCustomerChurn (1).csv` (7,043 unique customer records, 50 raw columns)
- **Target Variable**: `ChurnLabel` (`Yes` -> `1`, `No` -> `0`)
  - Retained (`0`): `5,174` (`73.46%`)
  - Churned (`1`): `1,869` (`26.54%`)
  - Imbalance Weight (`scale_pos_weight`): `2.7683`
- **ID & Leakage Prevention**:
  - `CustomerID` is **excluded from model training and inference features**, and preserved separately for customer identification.
  - Post-churn leakage columns (`CustomerStatus`, `ChurnScore`, `ChurnCategory`, `ChurnReason`) are excluded.
- **Selected Model Features (29 total)**:
  - **Numeric (7)**: `Age`, `NumberofDependents`, `Number_of_Referrals`, `TenureinMonths`, `AvgMonthlyLongDistanceCharges`, `AvgMonthlyGBDownload`, `MonthlyCharge`
  - **Categorical (22)**: `Gender`, `Under30`, `SeniorCitizen`, `Married`, `Dependents`, `ReferredaFriend`, `Offer`, `PhoneService`, `MultipleLines`, `InternetService`, `InternetType`, `OnlineSecurity`, `OnlineBackup`, `DeviceProtectionPlan`, `PremiumTechSupport`, `StreamingTV`, `StreamingMovies`, `StreamingMusic`, `UnlimitedData`, `Contract`, `PaperlessBilling`, `PaymentMethod`
- **Data Cleaning**:
  - Trimmed column names and text values.
  - Missing `Offer` values imputed to `"No Offer"`.
  - Missing `InternetType` values (customers without internet service) imputed to `"No Internet"`.
- **Unified Preprocessing & Model Pipeline**:
  - Numeric pipeline: `SimpleImputer(strategy="median")` -> `StandardScaler()`
  - Categorical pipeline: `SimpleImputer(strategy="most_frequent")` -> `OneHotEncoder(handle_unknown="ignore")`
  - Classifier: `XGBClassifier(n_estimators=400, max_depth=4, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8, scale_pos_weight=2.7683, eval_metric="logloss", random_state=42)`
  - Serialized together as a single `sklearn.pipeline.Pipeline` in `backend/artifacts/churn_pipeline.joblib` (with standalone `preprocessor.joblib` and `xgboost_model.joblib` also exported).

---

## 2. Train / Test Split

- **Training Set**: `5,634` customers (`80%`, stratified)
- **Held-Out Test Set**: `1,409` customers (`20%`, stratified; `1,035` Not Churned, `374` Churned)
- **Random Seed**: `42`

---

## 3. Held-Out Test Set Performance (Threshold = `0.60`)

| Metric | Score (`0.60` Selected Threshold) | Score (`0.50` Default Threshold) |
| :--- | :---: | :---: |
| **Accuracy** | **0.8538** (`85.38%`) | 0.8282 (`82.82%`) |
| **Precision** | **0.7010** (`70.10%`) | 0.6369 (`63.69%`) |
| **Recall** | **0.7834** (`78.34%`) | 0.8209 (`82.09%`) |
| **F1 Score** | **0.7399** (`73.99%`) | 0.7173 (`71.73%`) |
| **ROC-AUC** | **0.9131** | 0.9131 |
| **PR-AUC** | **0.7951** | 0.7951 |

### Confusion Matrix (Test Set, Threshold = `0.60`)

| Actual \ Predicted | Predicted Not Churned (`0`) | Predicted Churned (`1`) |
| :--- | :---: | :---: |
| **Not Churned (`0`)** | `910` (TN) | `125` (FP) |
| **Churned (`1`)** | `81` (FN) | `293` (TP) |

### Classification Report (Test Set, Threshold = `0.60`)

| Class | Precision | Recall | F1-Score | Support |
| :--- | :---: | :---: | :---: | :---: |
| **Not Churned** | 0.9183 | 0.8792 | 0.8983 | 1,035 |
| **Churned** | 0.7010 | 0.7834 | 0.7399 | 374 |
| **Macro Avg** | 0.8096 | 0.8313 | 0.8191 | 1,409 |
| **Weighted Avg** | 0.8606 | 0.8538 | 0.8563 | 1,409 |

---

## 4. Risk Segmentation Policy

- **Low Risk**: `churn_probability < 0.30`
- **Medium Risk**: `0.30 <= churn_probability < 0.60`
- **High Risk**: `churn_probability >= 0.60` (matches binary churn classification threshold)

---

## 5. Top 10 Feature Importances

| Rank | Feature | Importance |
| :---: | :--- | :---: |
| 1 | `Contract_Month-to-Month` | `0.183524` |
| 2 | `InternetType_No Internet` | `0.160941` |
| 3 | `Dependents_Yes` | `0.067731` |
| 4 | `Contract_Two Year` | `0.045869` |
| 5 | `InternetService_No` | `0.030105` |
| 6 | `InternetType_Fiber Optic` | `0.029145` |
| 7 | `Number_of_Referrals` | `0.027016` |
| 8 | `Dependents_No` | `0.026252` |
| 9 | `SeniorCitizen_No` | `0.024876` |
| 10 | `SeniorCitizen_Yes` | `0.022706` |
