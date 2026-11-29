// Customer Churn Risk & Prediction Diagnostic Report Generator
// Generates clean, factual audit reports containing full configured customer attributes and model prediction results.

import type {
  CustomerFeaturesInput,
  PredictionResult,
  ChurnReportResponse,
} from './api';

export function normalizeOffer(offer?: string | null): string {
  if (!offer || offer.trim() === '' || offer.trim().toLowerCase() === 'none') {
    return 'No Offer';
  }
  return offer.trim();
}

export function normalizeInternetType(internetType?: string | null): string {
  if (!internetType || internetType.trim() === '' || internetType.trim().toLowerCase() === 'none') {
    return 'No Internet';
  }
  return internetType.trim();
}

export function sanitizeCsvValue(val: any): string {
  if (val === null || val === undefined) return '';
  if (typeof val === 'number') return String(val);
  const s = String(val);

  // If the entire string is a legitimate number (e.g. "-0.4073", "+1234", "85.5"), preserve it
  const trimmed = s.trim();
  if (trimmed !== '' && !isNaN(Number(trimmed)) && !isNaN(parseFloat(trimmed))) {
    return s;
  }

  // Check if stripped string starts with formula triggers (=, +, -, @) or if raw string starts with control characters (\t, \r, \n)
  const lstripped = s.replace(/^[\s\t\r\n]+/, '');
  if (
    /^[=+\-@]/.test(lstripped) ||
    /^[\t\r\n]/.test(s)
  ) {
    return `'${s}`;
  }

  return s;
}

export function buildCsvReport(customer: CustomerFeaturesInput, prediction: PredictionResult, modelName: string = 'XGBoost Classifier'): string {
  const cid = customer.CustomerID || prediction.customer_id || 'ANONYMOUS_SUBSCRIBER';
  const now = new Date().toISOString();
  const normOffer = normalizeOffer(customer.Offer);
  const normInternet = normalizeInternetType(customer.InternetType);

  const headers = [
    'CustomerID',
    'GeneratedAt',
    'Model',
    'ChurnProbability',
    'PredictedChurn',
    'RiskCategory',
    'ThresholdUsed',
    'Gender',
    'Age',
    'Under30',
    'SeniorCitizen',
    'Married',
    'Dependents',
    'NumberofDependents',
    'ReferredaFriend',
    'Number_of_Referrals',
    'TenureinMonths',
    'Offer',
    'PhoneService',
    'AvgMonthlyLongDistanceCharges',
    'MultipleLines',
    'InternetService',
    'InternetType',
    'AvgMonthlyGBDownload',
    'OnlineSecurity',
    'OnlineBackup',
    'DeviceProtectionPlan',
    'PremiumTechSupport',
    'StreamingTV',
    'StreamingMovies',
    'StreamingMusic',
    'UnlimitedData',
    'Contract',
    'PaperlessBilling',
    'PaymentMethod',
    'MonthlyCharge',
    'RecommendedActions',
  ];

  const escapeCsv = (val: any) => {
    const s = sanitizeCsvValue(val);
    if (s.includes(',') || s.includes('"') || s.includes('\n')) {
      return `"${s.replace(/"/g, '""')}"`;
    }
    return s;
  };

  const recsStr = (prediction.retention_recommendations || []).join('; ');

  const row = [
    cid,
    now,
    modelName,
    prediction.churn_probability.toFixed(4),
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
    normOffer,
    customer.PhoneService,
    customer.AvgMonthlyLongDistanceCharges,
    customer.MultipleLines,
    customer.InternetService,
    normInternet,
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
    recsStr,
  ];

  return `${headers.join(',')}\n${row.map(escapeCsv).join(',')}\n`;
}

export const FEATURE_DISPLAY_NAMES: Record<string, string> = {
  Gender: 'Gender',
  Age: 'Age',
  Under30: 'Under 30',
  SeniorCitizen: 'Senior Citizen',
  Married: 'Partner / Married',
  Dependents: 'Dependents',
  NumberofDependents: 'Number of Dependents',
  ReferredaFriend: 'Referred a Friend',
  Number_of_Referrals: 'Number of Referrals',
  TenureinMonths: 'Tenure in Months',
  Offer: 'Promotional Offer',
  PhoneService: 'Phone Service',
  AvgMonthlyLongDistanceCharges: 'Avg Long Distance Charges',
  MultipleLines: 'Multiple Lines',
  InternetService: 'Internet Service',
  InternetType: 'Internet Type',
  AvgMonthlyGBDownload: 'Avg Monthly GB Download',
  OnlineSecurity: 'Online Security',
  OnlineBackup: 'Online Backup',
  DeviceProtectionPlan: 'Device Protection Plan',
  PremiumTechSupport: 'Premium Tech Support',
  StreamingTV: 'Streaming TV',
  StreamingMovies: 'Streaming Movies',
  StreamingMusic: 'Streaming Music',
  UnlimitedData: 'Unlimited Data',
  Contract: 'Contract',
  PaperlessBilling: 'Paperless Billing',
  PaymentMethod: 'Payment Method',
  MonthlyCharge: 'Monthly Charge',
};

export function formatFeatureLabel(feature: string): string {
  return FEATURE_DISPLAY_NAMES[feature] || feature;
}

export function buildPrintableHtml(report: ChurnReportResponse, customer: CustomerFeaturesInput, prediction: PredictionResult): string {
  const isChurn = prediction.predicted_churn === 1;
  const probPct = (prediction.churn_probability * 100).toFixed(2);
  const normOffer = normalizeOffer(customer.Offer);
  const normInternet = normalizeInternetType(customer.InternetType);
  const badgeColor =
    prediction.risk_category === 'High Risk'
      ? '#dc2626'
      : prediction.risk_category === 'Medium Risk'
      ? '#d97706'
      : '#059669';

  const shapRows =
    prediction.feature_contributions && prediction.feature_contributions.length > 0
      ? prediction.feature_contributions
          .map((fc) => {
            const sign = fc.contribution > 0 ? '+' : '';
            const impactColor =
              fc.impact === 'Increases Churn'
                ? '#dc2626'
                : fc.impact === 'Reduces Churn'
                ? '#059669'
                : '#6b7280';
            const readableName = formatFeatureLabel(fc.feature);
            const valDisplay =
              fc.feature_value !== undefined && fc.feature_value !== null
                ? String(fc.feature_value)
                : '-';
            return `<tr>
              <td style="padding: 6px 10px; border-bottom: 1px solid #e5e7eb; font-weight: 500;">${readableName}</td>
              <td style="padding: 6px 10px; border-bottom: 1px solid #e5e7eb; font-weight: 600; color: #111827;">${valDisplay}</td>
              <td style="padding: 6px 10px; border-bottom: 1px solid #e5e7eb; font-family: monospace;">${sign}${fc.contribution.toFixed(4)}</td>
              <td style="padding: 6px 10px; border-bottom: 1px solid #e5e7eb; font-weight: 600; color: ${impactColor};">${fc.impact}</td>
            </tr>`;
          })
          .join('')
      : `<tr><td colspan="4" style="padding: 10px; color: #6b7280;">No individual SHAP contributions recorded.</td></tr>`;

  const recList =
    prediction.retention_recommendations && prediction.retention_recommendations.length > 0
      ? prediction.retention_recommendations.map((r) => `<li style="margin-bottom: 4px;">${r}</li>`).join('')
      : `<li>Standard customer retention workflow.</li>`;

  return `<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>Churn Assessment Report - ${report.customer_id}</title>
  <style>
    body {
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      margin: 40px;
      color: #1f2937;
      background: #ffffff;
      line-height: 1.5;
    }
    .header {
      border-bottom: 2px solid #e5e7eb;
      padding-bottom: 16px;
      margin-bottom: 24px;
    }
    .header h1 {
      margin: 0 0 6px 0;
      font-size: 24px;
      color: #111827;
    }
    .meta-line {
      font-size: 13px;
      color: #6b7280;
    }
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 12px;
      margin-bottom: 24px;
    }
    .kpi-card {
      background: #f9fafb;
      border: 1px solid #e5e7eb;
      border-radius: 8px;
      padding: 12px;
    }
    .kpi-label {
      font-size: 11px;
      text-transform: uppercase;
      font-weight: 600;
      color: #6b7280;
      margin-bottom: 4px;
    }
    .kpi-val {
      font-size: 20px;
      font-weight: 700;
      color: #111827;
    }
    h2 {
      font-size: 16px;
      font-weight: 700;
      margin: 24px 0 10px 0;
      padding-bottom: 6px;
      border-bottom: 1px solid #e5e7eb;
      color: #111827;
    }
    h3 {
      font-size: 13px;
      font-weight: 600;
      margin: 16px 0 8px 0;
      color: #4b5563;
      text-transform: uppercase;
      letter-spacing: 0.5px;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 13px;
      margin-bottom: 16px;
    }
    th {
      background: #f3f4f6;
      text-align: left;
      padding: 8px 10px;
      font-size: 12px;
      color: #4b5563;
      border-bottom: 1px solid #e5e7eb;
    }
    td {
      padding: 6px 10px;
      border-bottom: 1px solid #f3f4f6;
    }
    .footer {
      margin-top: 40px;
      padding-top: 16px;
      border-top: 1px solid #e5e7eb;
      font-size: 11px;
      color: #9ca3af;
      text-align: center;
    }
    @media print {
      body { margin: 20px; }
      @page { margin: 15mm; }
    }
  </style>
</head>
<body>
  <div class="header">
    <h1>Customer Churn Risk &amp; Prediction Audit Report</h1>
    <div class="meta-line">
      <strong>Customer ID:</strong> ${report.customer_id} &bull; 
      <strong>Generated:</strong> ${report.generated_at_utc} &bull; 
      <strong>Model:</strong> ${report.model_name}
    </div>
  </div>

  <div class="kpi-grid">
    <div class="kpi-card">
      <div class="kpi-label">Predicted Outcome</div>
      <div class="kpi-val" style="color: ${isChurn ? '#dc2626' : '#059669'};">
        ${isChurn ? 'Will Churn' : 'Retained'}
      </div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Churn Probability</div>
      <div class="kpi-val">${probPct}%</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Risk Category</div>
      <div class="kpi-val" style="color: ${badgeColor};">${prediction.risk_category}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Decision Threshold</div>
      <div class="kpi-val">${prediction.threshold_used}</div>
    </div>
  </div>

  <h2>1. Full Configured Customer Attributes (Pre-Prediction Input)</h2>
  
  <h3>Demographics &amp; Household</h3>
  <table>
    <tr><th>Attribute</th><th>Value</th><th>Attribute</th><th>Value</th></tr>
    <tr><td><strong>Gender</strong></td><td>${customer.Gender}</td><td><strong>Age</strong></td><td>${customer.Age} years</td></tr>
    <tr><td><strong>Senior Citizen</strong></td><td>${customer.SeniorCitizen}</td><td><strong>Under 30</strong></td><td>${customer.Under30}</td></tr>
    <tr><td><strong>Partner / Married</strong></td><td>${customer.Married}</td><td><strong>Dependents</strong></td><td>${customer.Dependents} (${customer.NumberofDependents} dependents)</td></tr>
    <tr><td><strong>Referred a Friend</strong></td><td>${customer.ReferredaFriend}</td><td><strong>Number of Referrals</strong></td><td>${customer.Number_of_Referrals}</td></tr>
  </table>

  <h3>Contract, Billing &amp; Charges</h3>
  <table>
    <tr><th>Attribute</th><th>Value</th><th>Attribute</th><th>Value</th></tr>
    <tr><td><strong>Contract Type</strong></td><td><strong>${customer.Contract}</strong></td><td><strong>Tenure</strong></td><td><strong>${customer.TenureinMonths} Months</strong></td></tr>
    <tr><td><strong>Monthly Charge</strong></td><td><strong>₹${customer.MonthlyCharge.toFixed(2)}</strong></td><td><strong>Promotional Offer</strong></td><td>${normOffer}</td></tr>
    <tr><td><strong>Paperless Billing</strong></td><td>${customer.PaperlessBilling}</td><td><strong>Payment Method</strong></td><td>${customer.PaymentMethod}</td></tr>
  </table>

  <h3>Phone &amp; Internet Services</h3>
  <table>
    <tr><th>Attribute</th><th>Value</th><th>Attribute</th><th>Value</th></tr>
    <tr><td><strong>Phone Service</strong></td><td>${customer.PhoneService}</td><td><strong>Multiple Lines</strong></td><td>${customer.MultipleLines}</td></tr>
    <tr><td><strong>Long Distance Charges</strong></td><td>₹${customer.AvgMonthlyLongDistanceCharges.toFixed(2)}/mo</td><td><strong>Internet Service</strong></td><td>${customer.InternetService} (${normInternet})</td></tr>
    <tr><td><strong>Monthly Data Download</strong></td><td>${customer.AvgMonthlyGBDownload} GB</td><td><strong>Online Security</strong></td><td>${customer.OnlineSecurity}</td></tr>
    <tr><td><strong>Online Backup</strong></td><td>${customer.OnlineBackup}</td><td><strong>Device Protection</strong></td><td>${customer.DeviceProtectionPlan}</td></tr>
    <tr><td><strong>Premium Tech Support</strong></td><td>${customer.PremiumTechSupport}</td><td><strong>Unlimited Data</strong></td><td>${customer.UnlimitedData}</td></tr>
  </table>

  <h3>Entertainment &amp; Streaming</h3>
  <table>
    <tr><th>Streaming TV</th><td>${customer.StreamingTV}</td><th>Streaming Movies</th><td>${customer.StreamingMovies}</td></tr>
    <tr><th>Streaming Music</th><td>${customer.StreamingMusic}</td><th>Unlimited Data</th><td>${customer.UnlimitedData}</td></tr>
  </table>

  <h2>2. Key Feature Drivers (TreeSHAP Explainability &bull; Log-Odds Scale)</h2>
  <p style="font-size: 12px; color: #6b7280; margin-top: -4px; margin-bottom: 8px;">
    SHAP contributions quantify additive impact in model log-odds space. Categorical attributes are aggregated at the original feature level.
  </p>
  <table>
    <thead>
      <tr>
        <th>Feature Name</th>
        <th>Actual Customer Value</th>
        <th>SHAP Contribution (Log-Odds)</th>
        <th>Impact on Churn</th>
      </tr>
    </thead>
    <tbody>
      ${shapRows}
    </tbody>
  </table>

  <h2>3. Recommended Retention Actions</h2>
  <ul style="font-size: 13px; color: #374151; padding-left: 20px;">
    ${recList}
  </ul>

  <div class="footer">
    Report produced by TeleGuard Unified Prediction Engine &bull; Confidential Account Audit
  </div>
</body>
</html>`;
}

export function buildLocalChurnReport(
  customer: CustomerFeaturesInput,
  prediction: PredictionResult,
  modelName: string = 'XGBoost Classifier'
): ChurnReportResponse {
  const nowUtc = new Date().toISOString().replace('T', ' ').substring(0, 19) + ' UTC';
  const cid = customer.CustomerID || prediction.customer_id || 'ANONYMOUS_SUBSCRIBER';
  const probPct = prediction.churn_probability * 100;
  const isChurn = prediction.predicted_churn === 1;
  const normOffer = normalizeOffer(customer.Offer);
  const normInternet = normalizeInternetType(customer.InternetType);

  // Build TreeSHAP section
  const shapLines =
    prediction.feature_contributions && prediction.feature_contributions.length > 0
      ? prediction.feature_contributions.map((fc) => {
          const sign = fc.contribution > 0 ? '+' : '';
          return `| ${fc.feature} | \`${sign}${fc.contribution.toFixed(4)}\` | **${fc.impact}** |`;
        })
      : ['| *N/A* | *N/A* | *No individual SHAP contributions available* |'];

  // Build Recommendations section
  const recLines =
    prediction.retention_recommendations && prediction.retention_recommendations.length > 0
      ? prediction.retention_recommendations.map((r) => `- ${r}`)
      : ['- Standard customer retention workflow.'];

  const markdownReport = `# 📊 CUSTOMER CHURN RISK & PREDICTION AUDIT REPORT

- **Customer Identifier:** \`${cid}\`
- **Report Generated:** \`${nowUtc}\`
- **Prediction Model:** \`${modelName}\`
- **Decision Cutoff Threshold:** \`${prediction.threshold_used}\`

---

## 🎯 1. PREDICTION OUTCOME & RISK SUMMARY
| Assessment Metric | Result | Evaluation Details |
| :--- | :--- | :--- |
| **Predicted Churn Status** | **${isChurn ? 'YES (Likely to Churn)' : 'NO (Likely to Retain)'}** | Model decision based on cutoff p ≥ ${prediction.threshold_used} |
| **Churn Probability** | **${probPct.toFixed(2)}%** | Continuous model confidence score |
| **Risk Classification** | **${prediction.risk_category.toUpperCase()}** | Tiered account vulnerability status |
| **Decision Cutoff** | **${prediction.threshold_used}** | Cutoff used for positive classification |

---

## 📋 2. FULL CUSTOMER DETAILS & PROFILE (PRE-PREDICTION)

### A. Demographics & Household Profile
| Attribute | Configured Value |
| :--- | :--- |
| **Gender** | ${customer.Gender} |
| **Age** | ${customer.Age} years |
| **Senior Citizen** | ${customer.SeniorCitizen} |
| **Under 30** | ${customer.Under30} |
| **Married / Partner** | ${customer.Married} |
| **Dependents** | ${customer.Dependents} (Total: ${customer.NumberofDependents}) |
| **Referred a Friend** | ${customer.ReferredaFriend} (Total Referrals: ${customer.Number_of_Referrals}) |

### B. Account, Contract & Billing
| Attribute | Configured Value |
| :--- | :--- |
| **Contract Type** | **${customer.Contract}** |
| **Tenure** | **${customer.TenureinMonths} Months** |
| **Monthly Charge** | **₹${customer.MonthlyCharge.toFixed(2)}** |
| **Active Offer** | ${normOffer} |
| **Paperless Billing** | ${customer.PaperlessBilling} |
| **Payment Method** | ${customer.PaymentMethod} |

### C. Phone & Voice Services
| Attribute | Configured Value |
| :--- | :--- |
| **Phone Service** | ${customer.PhoneService} |
| **Multiple Lines** | ${customer.MultipleLines} |
| **Avg Monthly Long Distance Charges** | ₹${customer.AvgMonthlyLongDistanceCharges.toFixed(2)} |

### D. Internet & Digital Security Services
| Attribute | Configured Value |
| :--- | :--- |
| **Internet Service** | ${customer.InternetService} |
| **Internet Connection Type** | **${normInternet}** |
| **Monthly Data Download** | ${customer.AvgMonthlyGBDownload} GB |
| **Online Security** | ${customer.OnlineSecurity} |
| **Online Backup** | ${customer.OnlineBackup} |
| **Device Protection Plan** | ${customer.DeviceProtectionPlan} |
| **Premium Tech Support** | ${customer.PremiumTechSupport} |

### E. Media & Entertainment Services
| Attribute | Configured Value |
| :--- | :--- |
| **Streaming TV** | ${customer.StreamingTV} |
| **Streaming Movies** | ${customer.StreamingMovies} |
| **Streaming Music** | ${customer.StreamingMusic} |
| **Unlimited Data** | ${customer.UnlimitedData} |

---

## 🔍 3. KEY RISK DRIVERS & FEATURE IMPACT (TreeSHAP)
| Feature Attribute | Contribution (Log-Odds) | Impact on Churn |
| :--- | :--- | :--- |
${shapLines.join('\n')}

---

## 💡 4. RECOMMENDED RETENTION ACTIONS
${recLines.join('\n')}
`;

  const csvContent = buildCsvReport(customer, prediction, modelName);

  const jsonPayload = {
    report_metadata: {
      title: 'Customer Churn Risk & Prediction Audit Report',
      customer_id: cid,
      generated_at: nowUtc,
      model_name: modelName,
    },
    customer_profile_inputs: customer,
    prediction_results: {
      churn_probability: prediction.churn_probability,
      predicted_churn: prediction.predicted_churn,
      churn_label: prediction.churn_label,
      risk_category: prediction.risk_category,
      threshold_used: prediction.threshold_used,
      retention_recommendations: prediction.retention_recommendations,
      feature_contributions: prediction.feature_contributions || [],
    },
  };

  return {
    customer_id: cid,
    generated_at_utc: nowUtc,
    model_name: modelName,
    risk_category: prediction.risk_category,
    churn_probability: prediction.churn_probability,
    predicted_churn: prediction.predicted_churn,
    customer_input_details: customer as any,
    prediction_result: prediction,
    report_markdown: markdownReport,
    report_json: jsonPayload,
    report_csv: csvContent,
  };
}

export function downloadReportFile(
  content: string,
  filename: string,
  mimeType: 'text/markdown' | 'application/json' | 'text/csv' | 'text/plain' = 'text/markdown'
): void {
  const blob = new Blob([content], { type: `${mimeType};charset=utf-8` });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.setAttribute('download', filename);
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  URL.revokeObjectURL(url);
}

export function printOrSaveAsPdf(report: ChurnReportResponse, customer: CustomerFeaturesInput, prediction: PredictionResult): void {
  const html = buildPrintableHtml(report, customer, prediction);
  const printWindow = window.open('', '_blank');
  if (printWindow) {
    printWindow.document.open();
    printWindow.document.write(html);
    printWindow.document.close();
    // Wait for styles to settle before triggering print
    setTimeout(() => {
      printWindow.focus();
      printWindow.print();
    }, 250);
  }
}

export async function copyReportToClipboard(text: string): Promise<boolean> {
  if (navigator?.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // Fallback below
    }
  }

  try {
    const textArea = document.createElement('textarea');
    textArea.value = text;
    textArea.style.position = 'fixed';
    textArea.style.left = '-9999px';
    document.body.appendChild(textArea);
    textArea.focus();
    textArea.select();
    const successful = document.execCommand('copy');
    document.body.removeChild(textArea);
    return successful;
  } catch {
    return false;
  }
}
