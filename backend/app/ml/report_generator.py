"""Customer Churn Risk & Prediction Diagnostic Report Generator.

Packages complete customer features (from manual form entry or presets),
ML inference scores, TreeSHAP explainability drivers, and retention recommendations.
Zero prompt/LLM boilerplate — pure factual audit report.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.schemas import (
    ChurnReportResponse,
    CustomerFeaturesInput,
    PredictionResult,
)


def sanitize_csv_value(val: Any) -> Any:
    """Protect CSV cells against spreadsheet formula injection (=, +, -, @, \\t, \\r, \\n).
    
    Neutralizes formula triggers even when prefixed with leading spaces, tabs,
    carriage returns, or newlines, while strictly preserving legitimate numeric
    values (e.g. -0.4073, +1234, 85.5).
    """
    if val is None:
        return ""
    if isinstance(val, (int, float)):
        return val
    s = str(val)

    # If the string represents a valid number (e.g. -0.4073, +1234, 85.5), preserve it as-is
    try:
        float(s)
        return s
    except ValueError:
        pass

    # Check if stripped string starts with formula trigger (=, +, -, @)
    # or if raw string starts with control characters (\\t, \\r, \\n)
    lstripped = s.lstrip(" \t\r\n")
    if (lstripped and lstripped[0] in ("=", "+", "-", "@")) or (s and s[0] in ("\t", "\r", "\n")):
        return f"'{s}"

    return s


def generate_churn_report_data(
    customer: CustomerFeaturesInput,
    prediction: PredictionResult,
    model_name: str = "XGBoost Classifier",
) -> ChurnReportResponse:
    """Generate structured markdown, JSON, and CSV representations of customer details and prediction results."""
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    cid = customer.CustomerID or prediction.customer_id or "ANONYMOUS_SUBSCRIBER"
    prob_pct = prediction.churn_probability * 100.0
    is_churn = prediction.predicted_churn == 1

    # Canonical normalization matching the training and inference pipeline
    raw_offer = customer.Offer
    if raw_offer is None or str(raw_offer).strip() == "" or str(raw_offer).strip().lower() == "none":
        norm_offer = "No Offer"
    else:
        norm_offer = str(raw_offer).strip()

    raw_internet = customer.InternetType
    if raw_internet is None or str(raw_internet).strip() == "" or str(raw_internet).strip().lower() == "none":
        norm_internet = "No Internet"
    else:
        norm_internet = str(raw_internet).strip()

    raw_inputs = customer.model_dump()
    raw_inputs["Offer"] = norm_offer
    raw_inputs["InternetType"] = norm_internet

    # Build TreeSHAP section
    contrib_lines: List[str] = []
    if prediction.feature_contributions:
        for fc in prediction.feature_contributions:
            sign = "+" if fc.contribution > 0 else ""
            val_str = str(fc.feature_value) if fc.feature_value is not None else "-"
            contrib_lines.append(f"| {fc.feature} | {val_str} | `{sign}{fc.contribution:.4f}` | **{fc.impact}** |")
        shap_table = (
            "| Feature Attribute | Actual Customer Value | Contribution (Log-Odds) | Impact on Churn |\n"
            "| :--- | :--- | :--- | :--- |\n"
            + "\n".join(contrib_lines)
        )
    else:
        shap_table = "*No individual TreeSHAP contributions available.*"

    # Build Recommendations section
    rec_lines = [f"- {r}" for r in prediction.retention_recommendations] or ["- Standard retention review."]
    rec_section = "\n".join(rec_lines)

    markdown_report = f"""# 📊 CUSTOMER CHURN RISK & PREDICTION AUDIT REPORT

- **Customer Identifier:** `{cid}`
- **Report Generated:** `{now_utc}`
- **Prediction Model:** `{model_name}`
- **Decision Cutoff Threshold:** `{prediction.threshold_used}`

---

## 🎯 1. PREDICTION OUTCOME & RISK SUMMARY
| Assessment Metric | Result | Evaluation Details |
| :--- | :--- | :--- |
| **Predicted Churn Status** | **{'YES (Likely to Churn)' if is_churn else 'NO (Likely to Retain)'}** | Model decision based on cutoff p ≥ {prediction.threshold_used} |
| **Churn Probability** | **{prob_pct:.2f}%** | Continuous model confidence score |
| **Risk Classification** | **{prediction.risk_category.upper()}** | Tiered account vulnerability status |
| **Decision Cutoff** | **{prediction.threshold_used}** | Cutoff used for positive classification |

---

## 📋 2. FULL CUSTOMER DETAILS & PROFILE (PRE-PREDICTION)

### A. Demographics & Household
| Attribute | Configured Value |
| :--- | :--- |
| **Gender** | {customer.Gender} |
| **Age** | {customer.Age} years |
| **Senior Citizen** | {customer.SeniorCitizen} |
| **Under 30** | {customer.Under30} |
| **Married / Partner** | {customer.Married} |
| **Dependents** | {customer.Dependents} (Total: {customer.NumberofDependents}) |
| **Referred a Friend** | {customer.ReferredaFriend} (Total Referrals: {customer.Number_of_Referrals}) |

### B. Account, Contract & Billing
| Attribute | Configured Value |
| :--- | :--- |
| **Contract Type** | **{customer.Contract}** |
| **Tenure** | **{customer.TenureinMonths} Months** |
| **Monthly Charge** | **₹{customer.MonthlyCharge:.2f}** |
| **Active Offer** | {norm_offer} |
| **Paperless Billing** | {customer.PaperlessBilling} |
| **Payment Method** | {customer.PaymentMethod} |

### C. Phone & Voice Services
| Attribute | Configured Value |
| :--- | :--- |
| **Phone Service** | {customer.PhoneService} |
| **Multiple Lines** | {customer.MultipleLines} |
| **Avg Monthly Long Distance Charges** | ₹{customer.AvgMonthlyLongDistanceCharges:.2f} |

### D. Internet & Digital Security Services
| Attribute | Configured Value |
| :--- | :--- |
| **Internet Service** | {customer.InternetService} |
| **Internet Connection Type** | **{norm_internet}** |
| **Monthly Data Download** | {customer.AvgMonthlyGBDownload} GB |
| **Online Security** | {customer.OnlineSecurity} |
| **Online Backup** | {customer.OnlineBackup} |
| **Device Protection Plan** | {customer.DeviceProtectionPlan} |
| **Premium Tech Support** | {customer.PremiumTechSupport} |

### E. Media & Entertainment Services
| Attribute | Configured Value |
| :--- | :--- |
| **Streaming TV** | {customer.StreamingTV} |
| **Streaming Movies** | {customer.StreamingMovies} |
| **Streaming Music** | {customer.StreamingMusic} |
| **Unlimited Data** | {customer.UnlimitedData} |

---

## 🔍 3. KEY RISK DRIVERS & FEATURE IMPACT (TreeSHAP)
{shap_table}

---

## 💡 4. RECOMMENDED RETENTION ACTIONS
{rec_section}
"""

    # Build CSV export
    csv_buffer = io.StringIO()
    writer = csv.writer(csv_buffer)

    csv_headers = [
        "CustomerID",
        "GeneratedAt",
        "Model",
        "ChurnProbability",
        "PredictedChurn",
        "RiskCategory",
        "ThresholdUsed",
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
        "RecommendedActions",
    ]
    writer.writerow(csv_headers)

    recs_str = "; ".join(prediction.retention_recommendations)
    csv_row = [
        cid,
        now_utc,
        model_name,
        round(prediction.churn_probability, 4),
        prediction.predicted_churn,
        prediction.risk_category,
        prediction.threshold_used,
        customer.Gender,
        customer.Age,
        customer.Under30,
        customer.SeniorCitizen,
        customer.Married,
        customer.Dependents,
        customer.NumberofDependents,
        customer.ReferredaFriend,
        customer.Number_of_Referrals,
        customer.TenureinMonths,
        norm_offer,
        customer.PhoneService,
        customer.AvgMonthlyLongDistanceCharges,
        customer.MultipleLines,
        customer.InternetService,
        norm_internet,
        customer.AvgMonthlyGBDownload,
        customer.OnlineSecurity,
        customer.OnlineBackup,
        customer.DeviceProtectionPlan,
        customer.PremiumTechSupport,
        customer.StreamingTV,
        customer.StreamingMovies,
        customer.StreamingMusic,
        customer.UnlimitedData,
        customer.Contract,
        customer.PaperlessBilling,
        customer.PaymentMethod,
        customer.MonthlyCharge,
        recs_str,
    ]
    sanitized_row = [sanitize_csv_value(v) for v in csv_row]
    writer.writerow(sanitized_row)
    csv_content = csv_buffer.getvalue()

    # Build JSON export
    json_payload = {
        "report_metadata": {
            "title": "Customer Churn Risk & Prediction Audit Report",
            "customer_id": cid,
            "generated_at": now_utc,
            "model_name": model_name,
        },
        "customer_profile_inputs": raw_inputs,
        "prediction_results": {
            "churn_probability": prediction.churn_probability,
            "predicted_churn": prediction.predicted_churn,
            "churn_label": prediction.churn_label,
            "risk_category": prediction.risk_category,
            "threshold_used": prediction.threshold_used,
            "retention_recommendations": prediction.retention_recommendations,
            "feature_contributions": [
                fc.model_dump() for fc in (prediction.feature_contributions or [])
            ],
        },
    }

    return ChurnReportResponse(
        customer_id=cid,
        generated_at_utc=now_utc,
        model_name=model_name,
        risk_category=prediction.risk_category,
        churn_probability=prediction.churn_probability,
        predicted_churn=prediction.predicted_churn,
        customer_input_details=raw_inputs,
        prediction_result=prediction,
        report_markdown=markdown_report,
        report_json=json_payload,
        report_csv=csv_content,
    )
