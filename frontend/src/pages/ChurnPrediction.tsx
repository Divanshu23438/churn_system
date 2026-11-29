import React, { useState, useEffect } from 'react';
import {
  api,
  type PredictionResult,
  type BulkPredictionResponse,
  type CustomerRecord,
  type DashboardSummary,
  type ModelPerformanceData,
  type CustomerFeaturesInput,
} from '../services/api';
import { CardSkeleton, LoadingSkeleton, ErrorBanner, EmptyState } from '../components/Feedback';
import { ReportModal } from '../components/ReportModal';
import {
  downloadReportFile,
  buildLocalChurnReport,
  copyReportToClipboard,
  printOrSaveAsPdf,
} from '../services/reportGenerator';

const INITIAL_FORM: CustomerFeaturesInput = {
  CustomerID: 'CUST-INSPECT-782',
  Gender: 'Male',
  Age: 46,
  Under30: 'No',
  SeniorCitizen: 'No',
  Married: 'No',
  Dependents: 'No',
  NumberofDependents: 0,
  ReferredaFriend: 'No',
  Number_of_Referrals: 0,
  TenureinMonths: 3,
  Offer: 'No Offer',
  PhoneService: 'Yes',
  AvgMonthlyLongDistanceCharges: 14.5,
  MultipleLines: 'No',
  InternetService: 'Yes',
  InternetType: 'Fiber Optic',
  AvgMonthlyGBDownload: 42.0,
  OnlineSecurity: 'No',
  OnlineBackup: 'No',
  DeviceProtectionPlan: 'No',
  PremiumTechSupport: 'No',
  StreamingTV: 'Yes',
  StreamingMovies: 'Yes',
  StreamingMusic: 'No',
  UnlimitedData: 'Yes',
  Contract: 'Month-to-Month',
  PaperlessBilling: 'Yes',
  PaymentMethod: 'Bank Withdrawal',
  MonthlyCharge: 88.5,
};

const HIGH_RISK_PRESET: CustomerFeaturesInput = {
  CustomerID: 'CUST-HIGH-RISK-01',
  Gender: 'Female',
  Age: 52,
  Under30: 'No',
  SeniorCitizen: 'No',
  Married: 'No',
  Dependents: 'No',
  NumberofDependents: 0,
  ReferredaFriend: 'No',
  Number_of_Referrals: 0,
  TenureinMonths: 2,
  Offer: 'Offer E',
  PhoneService: 'Yes',
  AvgMonthlyLongDistanceCharges: 32.4,
  MultipleLines: 'Yes',
  InternetService: 'Yes',
  InternetType: 'Fiber Optic',
  AvgMonthlyGBDownload: 68.0,
  OnlineSecurity: 'No',
  OnlineBackup: 'No',
  DeviceProtectionPlan: 'No',
  PremiumTechSupport: 'No',
  StreamingTV: 'Yes',
  StreamingMovies: 'Yes',
  StreamingMusic: 'Yes',
  UnlimitedData: 'Yes',
  Contract: 'Month-to-Month',
  PaperlessBilling: 'Yes',
  PaymentMethod: 'Bank Withdrawal',
  MonthlyCharge: 104.8,
};

const LOW_RISK_PRESET: CustomerFeaturesInput = {
  CustomerID: 'CUST-LOW-RISK-99',
  Gender: 'Male',
  Age: 38,
  Under30: 'No',
  SeniorCitizen: 'No',
  Married: 'Yes',
  Dependents: 'Yes',
  NumberofDependents: 2,
  ReferredaFriend: 'Yes',
  Number_of_Referrals: 4,
  TenureinMonths: 54,
  Offer: 'Offer A',
  PhoneService: 'Yes',
  AvgMonthlyLongDistanceCharges: 21.0,
  MultipleLines: 'Yes',
  InternetService: 'Yes',
  InternetType: 'DSL',
  AvgMonthlyGBDownload: 25.0,
  OnlineSecurity: 'Yes',
  OnlineBackup: 'Yes',
  DeviceProtectionPlan: 'Yes',
  PremiumTechSupport: 'Yes',
  StreamingTV: 'No',
  StreamingMovies: 'No',
  StreamingMusic: 'No',
  UnlimitedData: 'Yes',
  Contract: 'Two Year',
  PaperlessBilling: 'No',
  PaymentMethod: 'Credit Card',
  MonthlyCharge: 58.2,
};

export const ChurnPrediction: React.FC = () => {
  const [watchlist, setWatchlist] = useState<CustomerRecord[]>([]);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [modelPerf, setModelPerf] = useState<ModelPerformanceData | null>(null);
  const [pageLoading, setPageLoading] = useState(true);
  const [pageError, setPageError] = useState<string | null>(null);

  // Modals
  const [isSingleModalOpen, setIsSingleModalOpen] = useState(false);
  const [isBulkModalOpen, setIsBulkModalOpen] = useState(false);

  // Single Form State (all 29 model features + CustomerID)
  const [singleForm, setSingleForm] = useState<CustomerFeaturesInput>(INITIAL_FORM);
  const [formTab, setFormTab] = useState<'contract' | 'demographics' | 'phone' | 'internet' | 'media'>('contract');
  const [validationErrors, setValidationErrors] = useState<Record<string, string>>({});
  const [singleResult, setSingleResult] = useState<PredictionResult | null>(null);
  const [singleLoading, setSingleLoading] = useState(false);
  const [singleError, setSingleError] = useState<string | null>(null);

  // Bulk CSV State
  const [bulkFile, setBulkFile] = useState<File | null>(null);
  const [bulkFileError, setBulkFileError] = useState<string | null>(null);
  const [bulkLoading, setBulkLoading] = useState(false);
  const [bulkResult, setBulkResult] = useState<BulkPredictionResponse | null>(null);
  const [bulkError, setBulkError] = useState<string | null>(null);

  // LLM Report Generator Modal State
  const [isReportModalOpen, setIsReportModalOpen] = useState(false);
  const [reportCustomer, setReportCustomer] = useState<CustomerFeaturesInput | null>(null);
  const [reportPrediction, setReportPrediction] = useState<PredictionResult | null>(null);
  const [watchlistLoadingId, setWatchlistLoadingId] = useState<string | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  const showToast = (msg: string) => {
    setToastMessage(msg);
    setTimeout(() => setToastMessage(null), 3000);
  };

  const handleOpenReportModal = (
    cust: CustomerFeaturesInput,
    pred: PredictionResult
  ) => {
    setReportCustomer(cust);
    setReportPrediction(pred);
    setIsReportModalOpen(true);
  };

  const handleQuickDownload = (
    cust: CustomerFeaturesInput,
    pred: PredictionResult,
    format: 'md' | 'json' | 'csv'
  ) => {
    const report = buildLocalChurnReport(cust, pred, modelPerf?.model);
    const cid = (cust.CustomerID || pred.customer_id || 'subscriber').replace(/[^a-zA-Z0-9_-]/g, '_');
    if (format === 'md') {
      downloadReportFile(report.report_markdown, `churn_report_${cid}.md`, 'text/markdown');
      showToast(`Downloaded Markdown report for ${cid}`);
    } else if (format === 'json') {
      downloadReportFile(JSON.stringify(report.report_json, null, 2), `churn_data_${cid}.json`, 'application/json');
      showToast(`Downloaded JSON data report for ${cid}`);
    } else {
      downloadReportFile(report.report_csv || '', `churn_record_${cid}.csv`, 'text/csv');
      showToast(`Downloaded CSV record for ${cid}`);
    }
  };

  const handlePrintPdfDirect = (
    cust: CustomerFeaturesInput,
    pred: PredictionResult
  ) => {
    const report = buildLocalChurnReport(cust, pred, modelPerf?.model);
    printOrSaveAsPdf(report, cust, pred);
  };

  const handleQuickCopy = async (
    cust: CustomerFeaturesInput,
    pred: PredictionResult
  ) => {
    const report = buildLocalChurnReport(cust, pred, modelPerf?.model);
    const ok = await copyReportToClipboard(report.report_markdown);
    if (ok) {
      showToast('Copied report summary to clipboard!');
    } else {
      showToast('Failed to copy to clipboard.');
    }
  };

  const handleOpenWatchlistReport = async (customerId: string) => {
    setWatchlistLoadingId(customerId);
    try {
      const detail = await api.getCustomerDetail(customerId);
      const profile = detail.profile || {};
      const pred = detail.prediction;

      const custFeatures: CustomerFeaturesInput = {
        CustomerID: detail.customer_id,
        Gender: (profile.Gender as any) || 'Male',
        Age: Number(profile.Age) || 45,
        Under30: (profile.Under30 as any) || 'No',
        SeniorCitizen: (profile.SeniorCitizen as any) || 'No',
        Married: (profile.Married as any) || 'No',
        Dependents: (profile.Dependents as any) || 'No',
        NumberofDependents: Number(profile.NumberofDependents) || 0,
        ReferredaFriend: (profile.ReferredaFriend as any) || 'No',
        Number_of_Referrals: Number(profile.Number_of_Referrals) || 0,
        TenureinMonths: Number(profile.TenureinMonths) || 12,
        Offer: profile.Offer || 'No Offer',
        PhoneService: (profile.PhoneService as any) || 'Yes',
        AvgMonthlyLongDistanceCharges: Number(profile.AvgMonthlyLongDistanceCharges) || 0,
        MultipleLines: (profile.MultipleLines as any) || 'No',
        InternetService: (profile.InternetService as any) || 'Yes',
        InternetType: profile.InternetType || 'No Internet',
        AvgMonthlyGBDownload: Number(profile.AvgMonthlyGBDownload) || 20,
        OnlineSecurity: (profile.OnlineSecurity as any) || 'No',
        OnlineBackup: (profile.OnlineBackup as any) || 'No',
        DeviceProtectionPlan: (profile.DeviceProtectionPlan as any) || 'No',
        PremiumTechSupport: (profile.PremiumTechSupport as any) || 'No',
        StreamingTV: (profile.StreamingTV as any) || 'No',
        StreamingMovies: (profile.StreamingMovies as any) || 'No',
        StreamingMusic: (profile.StreamingMusic as any) || 'No',
        UnlimitedData: (profile.UnlimitedData as any) || 'Yes',
        Contract: (profile.Contract as any) || 'Month-to-Month',
        PaperlessBilling: (profile.PaperlessBilling as any) || 'Yes',
        PaymentMethod: (profile.PaymentMethod as any) || 'Bank Withdrawal',
        MonthlyCharge: Number(profile.MonthlyCharge) || 50,
      };

      const predResult: PredictionResult = {
        customer_id: detail.customer_id,
        churn_probability: pred.churn_probability,
        predicted_churn: pred.predicted_churn,
        churn_label: (pred.churn_label as any) || (pred.predicted_churn === 1 ? 'Yes' : 'No'),
        risk_category: (pred.risk_category as any) || 'High Risk',
        threshold_used: modelPerf?.selected_threshold_metrics.threshold || 0.60,
        retention_recommendations: pred.retention_recommendations || [],
        feature_contributions: pred.feature_contributions || [],
      };

      handleOpenReportModal(custFeatures, predResult);
    } catch (err: any) {
      alert(`Could not fetch details for ${customerId}: ${err.message}`);
    } finally {
      setWatchlistLoadingId(null);
    }
  };

  const handleDownloadBatchSummaryReport = () => {
    if (!bulkResult) return;
    const nowUtc = new Date().toISOString().replace('T', ' ').substring(0, 19) + ' UTC';
    const highRiskList = bulkResult.predictions.filter((p) => p.risk_category === 'High Risk');

    const rosterRows = highRiskList.slice(0, 30).map((p, idx) => {
      const cid = p.customer_id || `Account #${idx + 1}`;
      const prob = (p.churn_probability * 100).toFixed(1);
      const action = p.retention_recommendations[0] || 'Standard Retention';
      return `| ${idx + 1} | ${cid} | ${prob}% | **${p.risk_category}** | ${action} |`;
    }).join('\n');

    const md = [
      '# 📊 BATCH CHURN RISK & PREDICTION AUDIT SUMMARY',
      '',
      `- **Report Generated:** ${nowUtc}`,
      `- **Total Processed Records:** ${bulkResult.summary.total_customers}`,
      `- **Predicted Churn Accounts:** ${bulkResult.summary.predicted_churn_count} (${bulkResult.summary.predicted_churn_rate_percent.toFixed(1)}%)`,
      `- **Average Churn Probability:** ${(bulkResult.summary.average_churn_probability * 100).toFixed(1)}%`,
      `- **High Risk Accounts:** ${bulkResult.summary.risk_distribution['High Risk'] || 0}`,
      `- **Medium Risk Accounts:** ${bulkResult.summary.risk_distribution['Medium Risk'] || 0}`,
      `- **Low Risk Accounts:** ${bulkResult.summary.risk_distribution['Low Risk'] || 0}`,
      '',
      '---',
      '',
      '## 🎯 HIGH-RISK SUBSCRIBER ROSTER (Top Scored Accounts)',
      '| # | Subscriber ID | Probability | Risk Tier | Primary Recommended Action |',
      '| :--- | :--- | :--- | :--- | :--- |',
      rosterRows,
    ].join('\n');

    downloadReportFile(md, `batch_churn_summary_${Date.now()}.md`, 'text/markdown');
    showToast('Downloaded Batch Churn Summary Report (.md)');  };

  const loadData = async () => {
    setPageLoading(true);
    setPageError(null);
    try {
      const [sumRes, perfRes, custRes] = await Promise.all([
        api.getSummary(),
        api.getModelPerformance(),
        api.listCustomers({
          risk_category: 'High Risk',
          page_size: 8,
          sort_by: 'Churn_Probability',
          sort_order: 'desc',
        }),
      ]);
      setSummary(sumRes);
      setModelPerf(perfRes);
      setWatchlist(custRes.items || []);
    } catch (err: any) {
      setPageError(err.message || 'Failed to load predictive telemetry from backend.');
    } finally {
      setPageLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  // Client-side validation matching backend Pydantic schema
  const validateForm = (): boolean => {
    const errors: Record<string, string> = {};

    if (singleForm.Age < 18 || singleForm.Age > 120 || isNaN(singleForm.Age)) {
      errors.Age = 'Age must be between 18 and 120 years.';
    }
    if (singleForm.NumberofDependents < 0 || singleForm.NumberofDependents > 20 || isNaN(singleForm.NumberofDependents)) {
      errors.NumberofDependents = 'Number of Dependents must be between 0 and 20.';
    }
    if (singleForm.Number_of_Referrals < 0 || singleForm.Number_of_Referrals > 50 || isNaN(singleForm.Number_of_Referrals)) {
      errors.Number_of_Referrals = 'Number of Referrals must be between 0 and 50.';
    }
    if (singleForm.TenureinMonths < 0 || singleForm.TenureinMonths > 120 || isNaN(singleForm.TenureinMonths)) {
      errors.TenureinMonths = 'Tenure must be between 0 and 120 months.';
    }
    if (
      singleForm.AvgMonthlyLongDistanceCharges < 0 ||
      singleForm.AvgMonthlyLongDistanceCharges > 500 ||
      isNaN(singleForm.AvgMonthlyLongDistanceCharges)
    ) {
      errors.AvgMonthlyLongDistanceCharges = 'Long Distance Charges must be between 0 and 500.';
    }
    if (
      singleForm.AvgMonthlyGBDownload < 0 ||
      singleForm.AvgMonthlyGBDownload > 1000 ||
      isNaN(singleForm.AvgMonthlyGBDownload)
    ) {
      errors.AvgMonthlyGBDownload = 'Download GB must be between 0 and 1000 GB.';
    }
    if (
      singleForm.MonthlyCharge <= 0 ||
      singleForm.MonthlyCharge > 500 ||
      isNaN(singleForm.MonthlyCharge)
    ) {
      errors.MonthlyCharge = 'Monthly Charge must be greater than 0 and up to 500.';
    }

    setValidationErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSinglePredict = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!validateForm()) {
      return;
    }

    setSingleLoading(true);
    setSingleError(null);
    setSingleResult(null);

    try {
      const res = await api.predictSingle(singleForm);
      setSingleResult(res);
    } catch (err: any) {
      setSingleError(err.message || 'Single prediction request failed.');
    } finally {
      setSingleLoading(false);
    }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0] || null;
    setBulkFileError(null);
    setBulkError(null);
    setBulkResult(null);

    if (!file) {
      setBulkFile(null);
      return;
    }

    if (!file.name.toLowerCase().endsWith('.csv')) {
      setBulkFileError('Invalid file type: Please select a valid .csv file.');
      setBulkFile(null);
      return;
    }

    setBulkFile(file);
  };

  const handleBulkUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!bulkFile) {
      setBulkFileError('Please select a CSV file first.');
      return;
    }

    setBulkLoading(true);
    setBulkError(null);
    setBulkResult(null);

    try {
      const res = await api.predictBulkCsv(bulkFile);
      setBulkResult(res);
    } catch (err: any) {
      setBulkError(err.message || 'Bulk CSV batch prediction failed.');
    } finally {
      setBulkLoading(false);
    }
  };

  const downloadSampleCsvTemplate = () => {
    const headers = [
      'CustomerID',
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
    ];

    const row1 = [
      'CUST-BATCH-001',
      'Male',
      '48',
      'No',
      'No',
      'No',
      'No',
      '0',
      'No',
      '0',
      '2',
      'Offer E',
      'Yes',
      '18.5',
      'No',
      'Yes',
      'Fiber Optic',
      '45.0',
      'No',
      'No',
      'No',
      'No',
      'Yes',
      'Yes',
      'No',
      'Yes',
      'Month-to-Month',
      'Yes',
      'Bank Withdrawal',
      '89.95',
    ];

    const row2 = [
      'CUST-BATCH-002',
      'Female',
      '35',
      'No',
      'No',
      'Yes',
      'Yes',
      '2',
      'Yes',
      '3',
      '48',
      'Offer A',
      'Yes',
      '22.0',
      'Yes',
      'Yes',
      'DSL',
      '28.0',
      'Yes',
      'Yes',
      'Yes',
      'Yes',
      'No',
      'No',
      'No',
      'Yes',
      'Two Year',
      'No',
      'Credit Card',
      '62.40',
    ];

    const csvContent = [headers.join(','), row1.join(','), row2.join(',')].join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', 'teleguard_batch_inference_template.csv');
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  const downloadBulkResultsAsCsv = () => {
    if (!bulkResult) return;
    const headers = [
      'CustomerID',
      'ChurnProbability',
      'PredictedChurn',
      'ChurnLabel',
      'RiskCategory',
      'RetentionRecommendations',
    ];
    const rows = bulkResult.predictions.map((p) => [
      p.customer_id || '',
      p.churn_probability,
      p.predicted_churn,
      p.churn_label,
      p.risk_category,
      `"${p.retention_recommendations.join(' | ')}"`,
    ]);
    const csvContent = [headers.join(','), ...rows.map((r) => r.join(','))].join('\n');
    const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', `teleguard_predictions_${Date.now()}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  const formatFileSize = (bytes: number): string => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  if (pageLoading) {
    return (
      <div className="flex flex-col gap-6 w-full">
        <div className="w-64 h-8 bg-surface-container-high rounded animate-pulse" />
        <CardSkeleton count={4} />
        <div className="bg-surface-container-lowest border border-surface-variant rounded-lg p-5">
          <LoadingSkeleton rows={6} height="h-8" />
        </div>
      </div>
    );
  }

  if (pageError || !summary || !modelPerf) {
    return (
      <div className="flex flex-col gap-6 w-full">
        <ErrorBanner
          title="Inference Engine Telemetry Unavailable"
          message={pageError || 'Failed to connect to backend prediction endpoints.'}
          onRetry={loadData}
        />
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-6 w-full">
      {/* Page Header Toolbar */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h1 className="font-headline-lg text-headline-lg font-bold text-on-surface tracking-tight">
            XGBoost Churn Prediction &amp; Inference Engine
          </h1>
          <p className="font-body-md text-secondary mt-0.5">
            Model: <strong className="text-on-surface">{modelPerf.model}</strong> • Threshold:{' '}
            <strong className="text-primary">{modelPerf.selected_threshold_metrics.threshold}</strong> • ROC-AUC:{' '}
            <strong className="text-emerald-700">{modelPerf.selected_threshold_metrics.roc_auc.toFixed(3)}</strong>
          </p>
        </div>

        {/* Action CTAs */}
        <div className="flex flex-wrap items-center gap-3">
          <button
            onClick={() => {
              setSingleResult(null);
              setSingleError(null);
              setIsSingleModalOpen(true);
            }}
            className="h-9 px-3.5 rounded-lg bg-surface-container-lowest border border-surface-variant flex items-center gap-2 font-label-md text-label-md text-on-surface hover:bg-surface-container-low transition-colors font-medium text-[13px] shadow-xs"
            type="button"
          >
            <span className="material-symbols-outlined text-[17px] text-primary">person_search</span>
            <span>Single Customer Prediction</span>
          </button>

          <button
            onClick={() => {
              setBulkFile(null);
              setBulkFileError(null);
              setBulkError(null);
              setBulkResult(null);
              setIsBulkModalOpen(true);
            }}
            className="h-9 px-4 rounded-lg bg-primary hover:bg-[#a00010] text-on-primary flex items-center gap-2 font-label-md text-label-md font-semibold transition-colors text-[13px] shadow-xs"
            type="button"
          >
            <span className="material-symbols-outlined text-[17px]">upload_file</span>
            <span>Bulk CSV Inference</span>
          </button>
        </div>
      </div>

      {/* KPI Row (4 Cards) */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-5">
        <div className="bg-surface-container-lowest border border-surface-variant rounded-lg p-space-lg flex flex-col justify-between">
          <div className="flex items-center justify-between mb-2">
            <span className="font-label-sm text-label-sm uppercase tracking-wider text-secondary">
              Predicted Churn Pool
            </span>
            <span className="material-symbols-outlined text-[18px] text-secondary">group_remove</span>
          </div>
          <div className="mb-2">
            <div className="font-metric-xl text-metric-xl text-on-surface tabular-nums font-bold leading-tight">
              {summary.predicted_churned_customers.toLocaleString('en-IN')}
            </div>
            <div className="flex items-center gap-1.5 mt-1 font-body-sm text-body-sm text-secondary">
              <span className="inline-flex items-center text-primary font-semibold">
                {summary.predicted_churn_rate_percent.toFixed(1)}%
              </span>
              <span>of total managed directory</span>
            </div>
          </div>
          <div className="pt-2 border-t border-surface-variant flex items-center justify-between text-secondary font-label-sm text-label-sm">
            <span>Decision Cutoff:</span>
            <span className="font-semibold text-on-surface tabular-nums">p ≥ {modelPerf.selected_threshold_metrics.threshold}</span>
          </div>
        </div>

        <div className="bg-surface-container-lowest border border-surface-variant rounded-lg p-space-lg flex flex-col justify-between">
          <div className="flex items-center justify-between mb-2">
            <span className="font-label-sm text-label-sm uppercase tracking-wider text-secondary">
              High Risk Revenue Exposure
            </span>
            <span className="material-symbols-outlined text-[18px] text-primary">currency_rupee</span>
          </div>
          <div className="mb-2">
            <div className="font-metric-xl text-metric-xl text-primary tabular-nums font-bold leading-tight">
              ₹{(summary.high_risk_monthly_revenue_at_risk / 1000).toFixed(1)}K /mo
            </div>
            <div className="flex items-center gap-1.5 mt-1 font-body-sm text-body-sm text-secondary">
              <span>{summary.risk_distribution['High Risk'].toLocaleString('en-IN')} accounts in high risk tier</span>
            </div>
          </div>
          <div className="pt-2 border-t border-surface-variant flex items-center justify-between text-secondary font-label-sm text-label-sm">
            <span>Overall Monthly Rev:</span>
            <span className="font-semibold text-on-surface tabular-nums">₹{(summary.total_monthly_revenue / 1000).toFixed(1)}K</span>
          </div>
        </div>

        <div className="bg-surface-container-lowest border border-surface-variant rounded-lg p-space-lg flex flex-col justify-between">
          <div className="flex items-center justify-between mb-2">
            <span className="font-label-sm text-label-sm uppercase tracking-wider text-secondary">
              Held-Out Test Precision
            </span>
            <span className="material-symbols-outlined text-[18px] text-secondary">speed</span>
          </div>
          <div className="mb-2">
            <div className="font-metric-xl text-metric-xl text-on-surface tabular-nums font-bold leading-tight">
              {(modelPerf.selected_threshold_metrics.precision * 100).toFixed(1)}%
            </div>
            <div className="flex items-center gap-1.5 mt-1 font-body-sm text-body-sm text-secondary">
              <span className="inline-flex items-center text-emerald-700 font-semibold">
                Recall: {(modelPerf.selected_threshold_metrics.recall * 100).toFixed(1)}%
              </span>
            </div>
          </div>
          <div className="pt-2 border-t border-surface-variant flex items-center justify-between text-secondary font-label-sm text-label-sm">
            <span>F1-Score:</span>
            <span className="font-semibold text-on-surface tabular-nums">
              {(modelPerf.selected_threshold_metrics.f1_score * 100).toFixed(1)}%
            </span>
          </div>
        </div>

        <div className="bg-surface-container-lowest border border-surface-variant rounded-lg p-space-lg flex flex-col justify-between">
          <div className="flex items-center justify-between mb-2">
            <span className="font-label-sm text-label-sm uppercase tracking-wider text-secondary">
              Test Set Evaluation
            </span>
            <span className="material-symbols-outlined text-[18px] text-secondary">verified</span>
          </div>
          <div className="mb-2">
            <div className="font-metric-xl text-metric-xl text-on-surface tabular-nums font-bold leading-tight">
              {modelPerf.dataset_split.test_samples.toLocaleString('en-IN')} Rows
            </div>
            <div className="flex items-center gap-1.5 mt-1 font-body-sm text-body-sm text-secondary">
              <span>Stratified 20% validation split</span>
            </div>
          </div>
          <div className="pt-2 border-t border-surface-variant flex items-center justify-between text-secondary font-label-sm text-label-sm">
            <span>Overall Accuracy:</span>
            <span className="font-semibold text-emerald-700 tabular-nums">
              {(modelPerf.selected_threshold_metrics.accuracy * 100).toFixed(1)}%
            </span>
          </div>
        </div>
      </div>

      {/* Feature Importance & Contract Breakdown */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 bg-surface-container-lowest border border-surface-variant rounded-lg flex flex-col justify-between">
          <div className="px-4 py-3.5 border-b border-surface-variant flex items-center justify-between">
            <div>
              <h2 className="font-headline-sm text-headline-sm text-on-surface font-semibold">
                XGBoost Feature Split Importance
              </h2>
              <p className="font-body-sm text-body-sm text-secondary">
                Top predictive attributes influencing classification decision
              </p>
            </div>
            <span className="text-[11px] font-semibold text-secondary">Model Gain</span>
          </div>

          <div className="p-4 space-y-3 flex-1 flex flex-col justify-around">
            {modelPerf.top_feature_importances.slice(0, 6).map((feat, idx) => (
              <div key={feat.feature}>
                <div className="flex items-center justify-between text-body-sm font-body-sm mb-1">
                  <span className="text-on-surface font-medium truncate pr-2">
                    {idx + 1}. {feat.feature}
                  </span>
                  <span className="font-bold text-on-surface tabular-nums">
                    {(feat.importance * 100).toFixed(1)}%
                  </span>
                </div>
                <div className="w-full h-2 rounded-full bg-surface-container overflow-hidden">
                  <div
                    className={`h-full rounded-full ${idx < 2 ? 'bg-primary' : 'bg-slate-500'}`}
                    style={{ width: `${Math.min(100, feat.importance * 100 * 3.5)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>

          <div className="px-4 py-2.5 bg-surface-container-low border-t border-surface-variant flex items-center justify-between text-[11px] text-secondary">
            <span>Evaluated at: {new Date(modelPerf.evaluated_at_utc).toLocaleString()}</span>
            <span className="font-semibold text-primary">Trained Pipeline Active</span>
          </div>
        </div>

        <div className="lg:col-span-5 bg-surface-container-lowest border border-surface-variant rounded-lg flex flex-col justify-between">
          <div className="px-4 py-3.5 border-b border-surface-variant flex items-center justify-between">
            <h2 className="font-headline-sm text-headline-sm text-on-surface font-semibold">
              Contract Risk Concentration
            </h2>
            <span className="text-[11px] text-secondary uppercase font-semibold">Distribution</span>
          </div>

          <div className="p-4 flex flex-col gap-3 flex-1 justify-around">
            {summary.contract_breakdown.map((cb) => (
              <div key={cb.contract} className="p-3 rounded-lg bg-surface-container-low border border-surface-variant flex flex-col gap-1.5">
                <div className="flex items-center justify-between text-[13px]">
                  <span className="font-bold text-on-surface">{cb.contract}</span>
                  <span className="font-bold text-primary tabular-nums">
                    {cb.actual_churn_rate_percent}% Churn Rate
                  </span>
                </div>
                <div className="flex items-center justify-between text-[11px] text-secondary">
                  <span>Accounts: {cb.total_customers.toLocaleString('en-IN')}</span>
                  <span>Avg Risk Score: {(cb.average_churn_probability * 100).toFixed(1)}%</span>
                </div>
              </div>
            ))}
          </div>

          <div className="px-4 py-2.5 bg-surface-container-low border-t border-surface-variant text-[11px] text-secondary flex items-center justify-between">
            <span>Month-to-Month accounts hold highest risk concentration</span>
          </div>
        </div>
      </div>

      {/* Watchlist Table */}
      <div className="bg-surface-container-lowest border border-surface-variant rounded-lg overflow-hidden flex flex-col">
        <div className="p-4 border-b border-surface-variant flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <h2 className="font-headline-sm text-headline-sm text-on-surface font-semibold">
              Live Predicted High-Risk Churn Watchlist
            </h2>
            <span className="px-2 py-0.5 rounded bg-red-50 text-primary border border-red-200 font-label-sm text-[11px] font-bold">
              Probability ≥ 60%
            </span>
          </div>
          <span className="text-[12px] text-secondary">Direct feed from /api/v1/customers</span>
        </div>

        <div className="overflow-x-auto">
          {watchlist.length === 0 ? (
            <EmptyState
              title="No Watchlist Customers"
              description="No subscribers in high risk tier returned from database."
            />
          ) : (
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-surface-container-low border-b border-surface-variant text-[11px] uppercase text-secondary">
                  <th className="py-2.5 px-4 font-semibold">Subscriber ID</th>
                  <th className="py-2.5 px-4 font-semibold">Contract</th>
                  <th className="py-2.5 px-4 font-semibold">Internet Tech</th>
                  <th className="py-2.5 px-4 font-semibold">Tenure</th>
                  <th className="py-2.5 px-4 font-semibold">Monthly Charge</th>
                  <th className="py-2.5 px-4 font-semibold text-center">Predicted Probability</th>
                  <th className="py-2.5 px-4 font-semibold">Primary Retention Action</th>
                  <th className="py-2.5 px-4 font-semibold text-right">Report</th>
                </tr>
              </thead>
              <tbody>
                {watchlist.map((cust) => {
                  const prob = (cust.churn_probability * 100).toFixed(1);
                  return (
                    <tr key={cust.customer_id} className="h-12 border-b border-surface-variant hover:bg-surface-container-low">
                      <td className="px-4 font-semibold text-on-surface tabular-nums">{cust.customer_id}</td>
                      <td className="px-4 text-secondary text-[13px]">{cust.contract}</td>
                      <td className="px-4 text-secondary text-[13px]">{cust.internet_type}</td>
                      <td className="px-4 text-on-surface tabular-nums">{cust.tenure_months} mos</td>
                      <td className="px-4 text-on-surface font-semibold tabular-nums">₹{cust.monthly_charge.toFixed(2)}</td>
                      <td className="px-4 text-center">
                        <span className="inline-flex items-center px-2 py-0.5 rounded bg-primary-fixed text-primary font-bold text-[11px]">
                          {prob}%
                        </span>
                      </td>
                      <td className="px-4 text-[12px] text-secondary truncate max-w-xs">
                        {cust.retention_recommendations?.[0] || 'Offer annual contract incentive'}
                      </td>
                      <td className="px-4 text-right">
                        <button
                          type="button"
                          onClick={() => handleOpenWatchlistReport(cust.customer_id)}
                          disabled={watchlistLoadingId === cust.customer_id}
                          className="h-7 px-2.5 rounded-md bg-surface-container-lowest border border-surface-variant hover:border-primary text-primary hover:bg-primary-fixed/20 text-[11px] font-semibold inline-flex items-center gap-1.5 transition-colors disabled:opacity-50"
                          title="Generate LLM Churn Remediation Report with pre-prediction details & results"
                        >
                          {watchlistLoadingId === cust.customer_id ? (
                            <span className="material-symbols-outlined text-[14px] animate-spin">progress_activity</span>
                          ) : (
                            <span className="material-symbols-outlined text-[14px]">smart_toy</span>
                          )}
                          <span>View Report</span>
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {/* =========================================================================
          MODAL 1: SINGLE CUSTOMER INFERENCE (ALL 29 MODEL FEATURES + TreeSHAP)
         ========================================================================= */}
      {isSingleModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-surface-container-lowest border border-surface-variant rounded-xl max-w-4xl w-full max-h-[92vh] overflow-y-auto shadow-2xl flex flex-col">
            {/* Header */}
            <div className="px-6 py-4 border-b border-surface-variant flex items-center justify-between sticky top-0 bg-surface-container-lowest z-10">
              <div className="flex items-center gap-2.5">
                <span className="material-symbols-outlined text-primary text-[24px]">person_search</span>
                <div>
                  <h3 className="font-headline-sm font-bold text-on-surface">
                    Live XGBoost Inference — Single Customer Prediction
                  </h3>
                  <p className="text-[12px] text-secondary">
                    Submits all 29 model features to <code className="text-primary">POST /api/v1/predict</code> for real-time scoring &amp; TreeSHAP explainability.
                  </p>
                </div>
              </div>
              <button
                onClick={() => setIsSingleModalOpen(false)}
                className="w-8 h-8 rounded-lg hover:bg-surface-container-low flex items-center justify-center text-secondary"
              >
                <span className="material-symbols-outlined text-[20px]">close</span>
              </button>
            </div>

            <form onSubmit={handleSinglePredict} className="p-6 flex flex-col gap-5">
              {/* Preset Selector Banner */}
              <div className="flex flex-wrap items-center justify-between gap-3 p-3 bg-surface-container-low rounded-lg border border-surface-variant text-[12px]">
                <span className="font-semibold text-secondary">Quick Load Presets:</span>
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setSingleForm(HIGH_RISK_PRESET);
                      setValidationErrors({});
                      setSingleResult(null);
                    }}
                    className="px-2.5 py-1 rounded bg-red-100 text-red-800 font-semibold border border-red-200 hover:bg-red-200 transition-colors"
                  >
                    Load High-Risk Profile
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setSingleForm(LOW_RISK_PRESET);
                      setValidationErrors({});
                      setSingleResult(null);
                    }}
                    className="px-2.5 py-1 rounded bg-emerald-100 text-emerald-800 font-semibold border border-emerald-200 hover:bg-emerald-200 transition-colors"
                  >
                    Load Low-Risk Profile
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setSingleForm(INITIAL_FORM);
                      setValidationErrors({});
                      setSingleResult(null);
                    }}
                    className="px-2.5 py-1 rounded bg-surface-container-lowest text-on-surface font-medium border border-surface-variant hover:bg-surface-container-low transition-colors"
                  >
                    Reset Form
                  </button>
                </div>
              </div>

              {/* Form Section Navigation Tabs */}
              <div className="flex border-b border-surface-variant gap-1 overflow-x-auto text-[13px]">
                {[
                  { id: 'contract', label: '1. Account & Contract' },
                  { id: 'demographics', label: '2. Demographics & Household' },
                  { id: 'phone', label: '3. Phone & Referrals' },
                  { id: 'internet', label: '4. Internet & Tech Services' },
                  { id: 'media', label: '5. Media & Marketing Offer' },
                ].map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setFormTab(tab.id as any)}
                    className={`py-2 px-3 font-semibold whitespace-nowrap transition-colors border-b-2 ${
                      formTab === tab.id
                        ? 'border-primary text-primary'
                        : 'border-transparent text-secondary hover:text-on-surface'
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>

              {/* TAB 1: Account & Contract */}
              {formTab === 'contract' && (
                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4 text-[12px]">
                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Customer ID (Tracking)</label>
                    <input
                      type="text"
                      value={singleForm.CustomerID || ''}
                      onChange={(e) => setSingleForm({ ...singleForm, CustomerID: e.target.value })}
                      placeholder="e.g. CUST-9021"
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    />
                    <span className="text-[11px] text-secondary mt-0.5 block">Excluded from ML feature vector</span>
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">
                      Tenure in Months <span className="text-primary">*</span>
                    </label>
                    <input
                      type="number"
                      min="0"
                      max="120"
                      value={singleForm.TenureinMonths}
                      onChange={(e) => setSingleForm({ ...singleForm, TenureinMonths: parseInt(e.target.value) || 0 })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    />
                    {validationErrors.TenureinMonths && (
                      <span className="text-[11px] text-primary mt-0.5 block">{validationErrors.TenureinMonths}</span>
                    )}
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">
                      Contract Term <span className="text-primary">*</span>
                    </label>
                    <select
                      value={singleForm.Contract}
                      onChange={(e) => setSingleForm({ ...singleForm, Contract: e.target.value as any })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="Month-to-Month">Month-to-Month</option>
                      <option value="One Year">One Year</option>
                      <option value="Two Year">Two Year</option>
                    </select>
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">
                      Monthly Charge (₹) <span className="text-primary">*</span>
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      min="0.01"
                      max="500"
                      value={singleForm.MonthlyCharge}
                      onChange={(e) => setSingleForm({ ...singleForm, MonthlyCharge: parseFloat(e.target.value) || 0 })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    />
                    {validationErrors.MonthlyCharge && (
                      <span className="text-[11px] text-primary mt-0.5 block">{validationErrors.MonthlyCharge}</span>
                    )}
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">
                      Paperless Billing <span className="text-primary">*</span>
                    </label>
                    <select
                      value={singleForm.PaperlessBilling}
                      onChange={(e) => setSingleForm({ ...singleForm, PaperlessBilling: e.target.value as any })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="Yes">Yes</option>
                      <option value="No">No</option>
                    </select>
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">
                      Payment Method <span className="text-primary">*</span>
                    </label>
                    <select
                      value={singleForm.PaymentMethod}
                      onChange={(e) => setSingleForm({ ...singleForm, PaymentMethod: e.target.value as any })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="Bank Withdrawal">Bank Withdrawal</option>
                      <option value="Credit Card">Credit Card</option>
                      <option value="Mailed Check">Mailed Check</option>
                    </select>
                  </div>
                </div>
              )}

              {/* TAB 2: Demographics & Household */}
              {formTab === 'demographics' && (
                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4 text-[12px]">
                  <div>
                    <label className="font-semibold text-on-surface block mb-1">
                      Gender <span className="text-primary">*</span>
                    </label>
                    <select
                      value={singleForm.Gender}
                      onChange={(e) => setSingleForm({ ...singleForm, Gender: e.target.value as any })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="Male">Male</option>
                      <option value="Female">Female</option>
                    </select>
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">
                      Age <span className="text-primary">*</span>
                    </label>
                    <input
                      type="number"
                      min="18"
                      max="120"
                      value={singleForm.Age}
                      onChange={(e) => {
                        const age = parseInt(e.target.value) || 0;
                        setSingleForm({
                          ...singleForm,
                          Age: age,
                          Under30: age < 30 ? 'Yes' : 'No',
                          SeniorCitizen: age >= 65 ? 'Yes' : 'No',
                        });
                      }}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    />
                    {validationErrors.Age && (
                      <span className="text-[11px] text-primary mt-0.5 block">{validationErrors.Age}</span>
                    )}
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Under 30</label>
                    <select
                      value={singleForm.Under30}
                      onChange={(e) => setSingleForm({ ...singleForm, Under30: e.target.value as any })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="No">No</option>
                      <option value="Yes">Yes</option>
                    </select>
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Senior Citizen</label>
                    <select
                      value={singleForm.SeniorCitizen}
                      onChange={(e) => setSingleForm({ ...singleForm, SeniorCitizen: e.target.value as any })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="No">No</option>
                      <option value="Yes">Yes</option>
                    </select>
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Married</label>
                    <select
                      value={singleForm.Married}
                      onChange={(e) => setSingleForm({ ...singleForm, Married: e.target.value as any })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="No">No</option>
                      <option value="Yes">Yes</option>
                    </select>
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Dependents</label>
                    <select
                      value={singleForm.Dependents}
                      onChange={(e) => setSingleForm({ ...singleForm, Dependents: e.target.value as any })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="No">No</option>
                      <option value="Yes">Yes</option>
                    </select>
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Number of Dependents</label>
                    <input
                      type="number"
                      min="0"
                      max="20"
                      value={singleForm.NumberofDependents}
                      onChange={(e) =>
                        setSingleForm({
                          ...singleForm,
                          NumberofDependents: parseInt(e.target.value) || 0,
                          Dependents: (parseInt(e.target.value) || 0) > 0 ? 'Yes' : 'No',
                        })
                      }
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    />
                    {validationErrors.NumberofDependents && (
                      <span className="text-[11px] text-primary mt-0.5 block">{validationErrors.NumberofDependents}</span>
                    )}
                  </div>
                </div>
              )}

              {/* TAB 3: Phone & Referrals */}
              {formTab === 'phone' && (
                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4 text-[12px]">
                  <div>
                    <label className="font-semibold text-on-surface block mb-1">
                      Phone Service <span className="text-primary">*</span>
                    </label>
                    <select
                      value={singleForm.PhoneService}
                      onChange={(e) => setSingleForm({ ...singleForm, PhoneService: e.target.value as any })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="Yes">Yes</option>
                      <option value="No">No</option>
                    </select>
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Multiple Lines</label>
                    <select
                      value={singleForm.MultipleLines}
                      onChange={(e) => setSingleForm({ ...singleForm, MultipleLines: e.target.value as any })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="No">No</option>
                      <option value="Yes">Yes</option>
                    </select>
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Avg Long Distance Charges (₹)</label>
                    <input
                      type="number"
                      step="0.1"
                      min="0"
                      max="500"
                      value={singleForm.AvgMonthlyLongDistanceCharges}
                      onChange={(e) =>
                        setSingleForm({
                          ...singleForm,
                          AvgMonthlyLongDistanceCharges: parseFloat(e.target.value) || 0,
                        })
                      }
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    />
                    {validationErrors.AvgMonthlyLongDistanceCharges && (
                      <span className="text-[11px] text-primary mt-0.5 block">{validationErrors.AvgMonthlyLongDistanceCharges}</span>
                    )}
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Referred a Friend</label>
                    <select
                      value={singleForm.ReferredaFriend}
                      onChange={(e) => setSingleForm({ ...singleForm, ReferredaFriend: e.target.value as any })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="No">No</option>
                      <option value="Yes">Yes</option>
                    </select>
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Number of Referrals</label>
                    <input
                      type="number"
                      min="0"
                      max="50"
                      value={singleForm.Number_of_Referrals}
                      onChange={(e) =>
                        setSingleForm({
                          ...singleForm,
                          Number_of_Referrals: parseInt(e.target.value) || 0,
                          ReferredaFriend: (parseInt(e.target.value) || 0) > 0 ? 'Yes' : 'No',
                        })
                      }
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    />
                    {validationErrors.Number_of_Referrals && (
                      <span className="text-[11px] text-primary mt-0.5 block">{validationErrors.Number_of_Referrals}</span>
                    )}
                  </div>
                </div>
              )}

              {/* TAB 4: Internet & Value Added Tech Services */}
              {formTab === 'internet' && (
                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4 text-[12px]">
                  <div>
                    <label className="font-semibold text-on-surface block mb-1">
                      Internet Service <span className="text-primary">*</span>
                    </label>
                    <select
                      value={singleForm.InternetService}
                      onChange={(e) => setSingleForm({ ...singleForm, InternetService: e.target.value as any })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="Yes">Yes</option>
                      <option value="No">No</option>
                    </select>
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Internet Type</label>
                    <select
                      value={singleForm.InternetType}
                      onChange={(e) => setSingleForm({ ...singleForm, InternetType: e.target.value })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="Fiber Optic">Fiber Optic</option>
                      <option value="DSL">DSL</option>
                      <option value="Cable">Cable</option>
                      <option value="No Internet">No Internet</option>
                    </select>
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Monthly GB Download</label>
                    <input
                      type="number"
                      step="1"
                      min="0"
                      max="1000"
                      value={singleForm.AvgMonthlyGBDownload}
                      onChange={(e) =>
                        setSingleForm({
                          ...singleForm,
                          AvgMonthlyGBDownload: parseFloat(e.target.value) || 0,
                        })
                      }
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    />
                    {validationErrors.AvgMonthlyGBDownload && (
                      <span className="text-[11px] text-primary mt-0.5 block">{validationErrors.AvgMonthlyGBDownload}</span>
                    )}
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Unlimited Data</label>
                    <select
                      value={singleForm.UnlimitedData}
                      onChange={(e) => setSingleForm({ ...singleForm, UnlimitedData: e.target.value as any })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="Yes">Yes</option>
                      <option value="No">No</option>
                    </select>
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Online Security</label>
                    <select
                      value={singleForm.OnlineSecurity}
                      onChange={(e) => setSingleForm({ ...singleForm, OnlineSecurity: e.target.value as any })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="No">No</option>
                      <option value="Yes">Yes</option>
                    </select>
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Online Backup</label>
                    <select
                      value={singleForm.OnlineBackup}
                      onChange={(e) => setSingleForm({ ...singleForm, OnlineBackup: e.target.value as any })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="No">No</option>
                      <option value="Yes">Yes</option>
                    </select>
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Device Protection Plan</label>
                    <select
                      value={singleForm.DeviceProtectionPlan}
                      onChange={(e) => setSingleForm({ ...singleForm, DeviceProtectionPlan: e.target.value as any })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="No">No</option>
                      <option value="Yes">Yes</option>
                    </select>
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Premium Tech Support</label>
                    <select
                      value={singleForm.PremiumTechSupport}
                      onChange={(e) => setSingleForm({ ...singleForm, PremiumTechSupport: e.target.value as any })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="No">No</option>
                      <option value="Yes">Yes</option>
                    </select>
                  </div>
                </div>
              )}

              {/* TAB 5: Media & Marketing Offer */}
              {formTab === 'media' && (
                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4 text-[12px]">
                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Streaming TV</label>
                    <select
                      value={singleForm.StreamingTV}
                      onChange={(e) => setSingleForm({ ...singleForm, StreamingTV: e.target.value as any })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="No">No</option>
                      <option value="Yes">Yes</option>
                    </select>
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Streaming Movies</label>
                    <select
                      value={singleForm.StreamingMovies}
                      onChange={(e) => setSingleForm({ ...singleForm, StreamingMovies: e.target.value as any })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="No">No</option>
                      <option value="Yes">Yes</option>
                    </select>
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Streaming Music</label>
                    <select
                      value={singleForm.StreamingMusic}
                      onChange={(e) => setSingleForm({ ...singleForm, StreamingMusic: e.target.value as any })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="No">No</option>
                      <option value="Yes">Yes</option>
                    </select>
                  </div>

                  <div>
                    <label className="font-semibold text-on-surface block mb-1">Marketing Offer Applied</label>
                    <select
                      value={singleForm.Offer}
                      onChange={(e) => setSingleForm({ ...singleForm, Offer: e.target.value })}
                      className="w-full h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-on-surface"
                    >
                      <option value="No Offer">No Offer</option>
                      <option value="Offer A">Offer A</option>
                      <option value="Offer B">Offer B</option>
                      <option value="Offer C">Offer C</option>
                      <option value="Offer D">Offer D</option>
                      <option value="Offer E">Offer E</option>
                    </select>
                  </div>
                </div>
              )}

              {/* Error messages */}
              {singleError && (
                <div className="p-3.5 rounded-lg bg-red-50 text-primary border border-red-200 text-[12px] flex items-center gap-2">
                  <span className="material-symbols-outlined text-[18px]">error</span>
                  <span>{singleError}</span>
                </div>
              )}

              {/* LIVE XGBOOST PREDICTION RESULT CARD */}
              {singleResult && (
                <div
                  className={`p-5 rounded-xl border flex flex-col gap-4 shadow-sm ${
                    singleResult.risk_category === 'High Risk'
                      ? 'bg-red-50/70 border-red-200'
                      : singleResult.risk_category === 'Medium Risk'
                      ? 'bg-amber-50/70 border-amber-200'
                      : 'bg-emerald-50/70 border-emerald-200'
                  }`}
                >
                  {/* Top Result Banner */}
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-black/10">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-[11px] font-bold uppercase tracking-wider text-secondary">
                          Live Model Classification Output
                        </span>
                        {singleResult.customer_id && (
                          <span className="px-2 py-0.5 rounded bg-surface-container-lowest border border-surface-variant font-mono text-[11px] font-bold text-on-surface">
                            {singleResult.customer_id}
                          </span>
                        )}
                      </div>
                      <div className="text-3xl font-extrabold text-on-surface tracking-tight mt-1 flex items-baseline gap-2">
                        <span>{(singleResult.churn_probability * 100).toFixed(2)}%</span>
                        <span className="text-[14px] font-medium text-secondary">Churn Probability</span>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`px-3 py-1 rounded-full text-[12px] font-bold shadow-xs ${
                          singleResult.risk_category === 'High Risk'
                            ? 'bg-red-600 text-white'
                            : singleResult.risk_category === 'Medium Risk'
                            ? 'bg-amber-600 text-white'
                            : 'bg-emerald-600 text-white'
                        }`}
                      >
                        {singleResult.risk_category}
                      </span>
                      <span
                        className={`px-3 py-1 rounded-full text-[12px] font-semibold border ${
                          singleResult.predicted_churn === 1
                            ? 'bg-red-100 text-red-900 border-red-300'
                            : 'bg-emerald-100 text-emerald-900 border-emerald-300'
                        }`}
                      >
                        {singleResult.predicted_churn === 1 ? 'Predicted Churn: Yes' : 'Predicted Churn: No'}
                      </span>
                    </div>
                  </div>

                  {/* Probability Bar */}
                  <div>
                    <div className="flex items-center justify-between text-[11px] text-secondary font-medium mb-1">
                      <span>Low Risk (0.00)</span>
                      <span>Cutoff Threshold: {singleResult.threshold_used}</span>
                      <span>High Risk (1.00)</span>
                    </div>
                    <div className="w-full h-3 rounded-full bg-black/10 overflow-hidden relative">
                      <div
                        className={`h-full rounded-full transition-all duration-500 ${
                          singleResult.risk_category === 'High Risk'
                            ? 'bg-red-600'
                            : singleResult.risk_category === 'Medium Risk'
                            ? 'bg-amber-500'
                            : 'bg-emerald-600'
                        }`}
                        style={{ width: `${Math.min(100, singleResult.churn_probability * 100)}%` }}
                      />
                    </div>
                  </div>

                  {/* Prescribed Retention Recommendations */}
                  <div className="bg-surface-container-lowest/80 p-3.5 rounded-lg border border-black/5">
                    <span className="text-[11px] font-bold uppercase tracking-wider text-secondary block mb-2">
                      AI Prescribed Retention Interventions
                    </span>
                    <ul className="flex flex-col gap-1.5 text-[12px]">
                      {singleResult.retention_recommendations?.map((rec, i) => (
                        <li key={i} className="flex items-start gap-2">
                          <span className="material-symbols-outlined text-primary text-[16px] shrink-0 mt-0.5">
                            check_circle
                          </span>
                          <span className="text-on-surface font-medium">{rec}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  {/* TreeSHAP Feature Explainability */}
                  {singleResult.feature_contributions && singleResult.feature_contributions.length > 0 && (
                    <div className="bg-surface-container-lowest/80 p-3.5 rounded-lg border border-black/5">
                      <div className="flex items-center justify-between mb-2">
                        <div>
                          <span className="text-[11px] font-bold uppercase tracking-wider text-secondary block">
                            Key Risk Drivers &amp; Feature Explainability (TreeSHAP)
                          </span>
                          <span className="text-[10px] text-secondary">
                            Aggregated feature contributions in model log-odds space
                          </span>
                        </div>
                        <span className="text-[10px] px-2 py-0.5 rounded font-semibold text-secondary bg-surface-container-highest/60">
                          Log-Odds Scale
                        </span>
                      </div>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px]">
                        {singleResult.feature_contributions.map((fc, idx) => (
                          <div
                            key={idx}
                            className="p-2.5 rounded-lg bg-surface-container-low border border-surface-variant flex items-center justify-between gap-2"
                          >
                            <div className="flex flex-col min-w-0 pr-1">
                              <span className="font-semibold text-on-surface truncate text-[12px]">{fc.feature}</span>
                              <span className="text-[11px] text-secondary truncate">
                                Value: <strong className="text-on-surface font-semibold">{fc.feature_value !== undefined && fc.feature_value !== null ? String(fc.feature_value) : '—'}</strong>
                              </span>
                            </div>
                            <div className="flex flex-col items-end shrink-0 gap-1">
                              <span className="font-mono font-bold text-[12px] text-on-surface">
                                {fc.contribution > 0 ? `+${fc.contribution.toFixed(3)}` : fc.contribution.toFixed(3)}
                              </span>
                              <span
                                className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${
                                  fc.impact === 'Increases Churn'
                                    ? 'bg-red-100 text-red-800'
                                    : fc.impact === 'Reduces Churn'
                                    ? 'bg-emerald-100 text-emerald-800'
                                    : 'bg-slate-100 text-slate-800'
                                }`}
                              >
                                {fc.impact}
                              </span>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Prediction & Customer Profile Audit Report */}
                  <div className="bg-gradient-to-r from-primary/5 via-surface-container-lowest to-surface-container-low p-4 rounded-xl border border-primary/25 shadow-xs flex flex-col gap-3">
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                      <div className="flex items-center gap-2.5">
                        <div className="w-8 h-8 rounded-lg bg-primary text-white flex items-center justify-center shrink-0 shadow-xs">
                          <span className="material-symbols-outlined text-[18px]">description</span>
                        </div>
                        <div>
                          <h4 className="font-headline-sm font-bold text-on-surface text-[13px] flex items-center gap-2">
                            <span>Customer Prediction &amp; Profile Audit Report</span>
                            <span className="px-2 py-0.5 rounded-full bg-surface-container-highest text-on-surface text-[10px] font-bold">
                              Full Configured Details Included
                            </span>
                          </h4>
                          <p className="text-[11px] text-secondary mt-0.5">
                            Download or print the complete audit report containing all configured pre-prediction attributes ({(singleResult.churn_probability * 100).toFixed(1)}% churn probability), decision threshold, TreeSHAP drivers, and recommendations.
                          </p>
                        </div>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-black/5">
                      <button
                        type="button"
                        onClick={() => handleOpenReportModal(singleForm, singleResult)}
                        className="h-8 px-3.5 rounded-lg bg-primary hover:bg-[#a00010] text-on-primary font-semibold text-[11px] flex items-center gap-1.5 shadow-xs transition-colors"
                      >
                        <span className="material-symbols-outlined text-[15px]">visibility</span>
                        <span>View Full Report</span>
                      </button>

                      <button
                        type="button"
                        onClick={() => handlePrintPdfDirect(singleForm, singleResult)}
                        className="h-8 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest hover:bg-surface-container-high text-on-surface text-[11px] font-semibold flex items-center gap-1.5 transition-colors"
                        title="Print or Save as PDF"
                      >
                        <span className="material-symbols-outlined text-[15px]">print</span>
                        <span>Print / Save as PDF</span>
                      </button>

                      <button
                        type="button"
                        onClick={() => handleQuickDownload(singleForm, singleResult, 'md')}
                        className="h-8 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest hover:bg-surface-container-high text-on-surface text-[11px] font-medium flex items-center gap-1.5 transition-colors"
                        title="Download Markdown report file"
                      >
                        <span className="material-symbols-outlined text-[15px]">download</span>
                        <span>Download .MD</span>
                      </button>

                      <button
                        type="button"
                        onClick={() => handleQuickDownload(singleForm, singleResult, 'json')}
                        className="h-8 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest hover:bg-surface-container-high text-on-surface text-[11px] font-medium flex items-center gap-1.5 transition-colors"
                        title="Download structured JSON report data"
                      >
                        <span className="material-symbols-outlined text-[15px]">data_object</span>
                        <span>Download .JSON</span>
                      </button>

                      <button
                        type="button"
                        onClick={() => handleQuickDownload(singleForm, singleResult, 'csv')}
                        className="h-8 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest hover:bg-surface-container-high text-on-surface text-[11px] font-medium flex items-center gap-1.5 transition-colors"
                        title="Download CSV record"
                      >
                        <span className="material-symbols-outlined text-[15px]">grid_on</span>
                        <span>Download .CSV</span>
                      </button>

                      <button
                        type="button"
                        onClick={() => handleQuickCopy(singleForm, singleResult)}
                        className="h-8 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest hover:bg-surface-container-high text-on-surface text-[11px] font-medium flex items-center gap-1.5 transition-colors"
                        title="Copy report summary to clipboard"
                      >
                        <span className="material-symbols-outlined text-[15px]">content_copy</span>
                        <span>Copy Summary</span>
                      </button>
                    </div>
                  </div>
                </div>
              )}

              {/* Form Action Buttons */}
              <div className="flex items-center justify-between gap-3 mt-2 pt-4 border-t border-surface-variant">
                <span className="text-[11px] text-secondary">
                  * All 29 parameters are normalized and mapped through pre-trained pipeline encoders.
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setIsSingleModalOpen(false)}
                    className="h-9 px-4 rounded-lg border border-surface-variant text-[12px] font-medium text-on-surface hover:bg-surface-container-low transition-colors"
                  >
                    Close
                  </button>
                  <button
                    type="button"
                    disabled={singleLoading}
                    onClick={async (e) => {
                      e.preventDefault();
                      if (!validateForm()) return;
                      setSingleLoading(true);
                      setSingleError(null);
                      try {
                        const res = await api.predictSingle(singleForm);
                        setSingleResult(res);
                        handleOpenReportModal(singleForm, res);
                      } catch (err: any) {
                        setSingleError(err.message || 'Single prediction request failed.');
                      } finally {
                        setSingleLoading(false);
                      }
                    }}
                    className="h-9 px-3.5 rounded-lg border border-primary/40 bg-primary/5 hover:bg-primary/10 text-primary font-semibold text-[12px] flex items-center gap-1.5 transition-colors disabled:opacity-50"
                    title="Predict churn and immediately open the LLM Remediation Report"
                  >
                    {singleLoading ? (
                      <span className="material-symbols-outlined text-[16px] animate-spin">progress_activity</span>
                    ) : (
                      <span className="material-symbols-outlined text-[16px]">smart_toy</span>
                    )}
                    <span>Predict &amp; Generate Report</span>
                  </button>
                  <button
                    type="submit"
                    disabled={singleLoading}
                    className="h-9 px-5 rounded-lg bg-primary hover:bg-[#a00010] text-on-primary font-semibold text-[12px] flex items-center gap-2 shadow-sm disabled:opacity-50 transition-colors"
                  >
                    {singleLoading && <span className="material-symbols-outlined text-[16px] animate-spin">progress_activity</span>}
                    <span>Predict Customer Churn</span>
                  </button>
                </div>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* =========================================================================
          MODAL 2: BULK CSV BATCH INFERENCE
         ========================================================================= */}
      {isBulkModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-surface-container-lowest border border-surface-variant rounded-xl max-w-3xl w-full max-h-[92vh] overflow-y-auto shadow-2xl flex flex-col">
            <div className="px-6 py-4 border-b border-surface-variant flex items-center justify-between sticky top-0 bg-surface-container-lowest z-10">
              <div className="flex items-center gap-2.5">
                <span className="material-symbols-outlined text-primary text-[24px]">upload_file</span>
                <div>
                  <h3 className="font-headline-sm font-bold text-on-surface">
                    Batch Inference via CSV Upload
                  </h3>
                  <p className="text-[12px] text-secondary">
                    Submits multipart CSV to <code className="text-primary">POST /api/v1/predict/bulk-csv</code> for scalable batch scoring.
                  </p>
                </div>
              </div>
              <button
                onClick={() => setIsBulkModalOpen(false)}
                className="w-8 h-8 rounded-lg hover:bg-surface-container-low flex items-center justify-center text-secondary"
              >
                <span className="material-symbols-outlined text-[20px]">close</span>
              </button>
            </div>

            <form onSubmit={handleBulkUpload} className="p-6 flex flex-col gap-4">
              {/* Sample Template CTA */}
              <div className="p-3 bg-surface-container-low border border-surface-variant rounded-lg flex items-center justify-between text-[12px]">
                <div className="flex items-center gap-2">
                  <span className="material-symbols-outlined text-primary text-[18px]">description</span>
                  <span>Need the standard CSV format with all 29 feature columns?</span>
                </div>
                <button
                  type="button"
                  onClick={downloadSampleCsvTemplate}
                  className="px-2.5 py-1 rounded bg-surface-container-lowest text-primary font-semibold border border-primary/20 hover:bg-primary-fixed transition-colors flex items-center gap-1"
                >
                  <span className="material-symbols-outlined text-[14px]">download</span>
                  Download Sample Template
                </button>
              </div>

              {/* Upload Dropzone */}
              <div className="border-2 border-dashed border-surface-variant rounded-xl p-6 flex flex-col items-center justify-center gap-2 text-center bg-surface-container-low/60 hover:bg-surface-container-low transition-colors cursor-pointer relative">
                <span className="material-symbols-outlined text-[42px] text-primary">cloud_upload</span>
                <div className="text-[13px] font-semibold text-on-surface">
                  {bulkFile ? bulkFile.name : 'Choose a .csv customer dataset or drop it here'}
                </div>
                {bulkFile ? (
                  <div className="flex items-center gap-2 text-[11px] text-secondary">
                    <span>Size: {formatFileSize(bulkFile.size)}</span>
                    <span>•</span>
                    <span className="text-emerald-700 font-semibold">Valid .csv format</span>
                  </div>
                ) : (
                  <p className="text-[11px] text-secondary">
                    Supports up to 5,000 customer rows per batch request
                  </p>
                )}
                <input
                  type="file"
                  accept=".csv"
                  onChange={handleFileChange}
                  className="text-[12px] text-secondary mt-2"
                />
              </div>

              {bulkFileError && (
                <div className="p-3 rounded-lg bg-red-50 text-primary border border-red-200 text-[12px] flex items-center gap-2">
                  <span className="material-symbols-outlined text-[18px]">error</span>
                  <span>{bulkFileError}</span>
                </div>
              )}

              {bulkError && (
                <div className="p-3 rounded-lg bg-red-50 text-primary border border-red-200 text-[12px] flex items-center gap-2">
                  <span className="material-symbols-outlined text-[18px]">error</span>
                  <span>{bulkError}</span>
                </div>
              )}

              {/* BATCH INFERENCE RESULTS SECTION */}
              {bulkResult && (
                <div className="p-4 rounded-xl bg-surface-container-low border border-surface-variant flex flex-col gap-3">
                  <div className="flex items-center justify-between border-b border-surface-variant pb-2">
                    <div className="flex items-center gap-2">
                      <span className="material-symbols-outlined text-emerald-700 text-[20px]">check_circle</span>
                      <span className="font-bold text-[13px] text-on-surface">Batch Processing Completed</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={handleDownloadBatchSummaryReport}
                        className="h-7 px-3 rounded-md bg-surface-container-lowest border border-surface-variant hover:bg-surface-container-high text-on-surface text-[11px] font-semibold flex items-center gap-1 shadow-xs transition-colors"
                        title="Download Markdown summary of batch inference formatted for LLM portfolio strategy"
                      >
                        <span className="material-symbols-outlined text-[14px] text-primary">smart_toy</span>
                        <span>Download Batch Summary (.md)</span>
                      </button>
                      <button
                        type="button"
                        onClick={downloadBulkResultsAsCsv}
                        className="h-7 px-3 rounded-md bg-primary hover:bg-[#a00010] text-on-primary text-[11px] font-semibold flex items-center gap-1 shadow-xs"
                      >
                        <span className="material-symbols-outlined text-[14px]">download</span>
                        <span>Download Predictions CSV</span>
                      </button>
                    </div>
                  </div>

                  {/* Summary Metric Cards */}
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[12px]">
                    <div className="p-2.5 bg-surface-container-lowest rounded-lg border border-surface-variant">
                      <span className="text-secondary text-[11px] block">Total Processed</span>
                      <span className="font-bold text-on-surface text-[15px]">{bulkResult.summary.total_customers}</span>
                    </div>
                    <div className="p-2.5 bg-surface-container-lowest rounded-lg border border-surface-variant">
                      <span className="text-secondary text-[11px] block">Predicted Churn</span>
                      <span className="font-bold text-primary text-[15px]">{bulkResult.summary.predicted_churn_count}</span>
                    </div>
                    <div className="p-2.5 bg-surface-container-lowest rounded-lg border border-surface-variant">
                      <span className="text-secondary text-[11px] block">Predicted Churn Rate</span>
                      <span className="font-bold text-primary text-[15px]">
                        {bulkResult.summary.predicted_churn_rate_percent.toFixed(1)}%
                      </span>
                    </div>
                    <div className="p-2.5 bg-surface-container-lowest rounded-lg border border-surface-variant">
                      <span className="text-secondary text-[11px] block">Avg Churn Probability</span>
                      <span className="font-bold text-on-surface text-[15px]">
                        {(bulkResult.summary.average_churn_probability * 100).toFixed(1)}%
                      </span>
                    </div>
                  </div>

                  {/* Risk Tier Distribution */}
                  <div className="flex flex-wrap items-center gap-2 text-[11px] pt-1">
                    <span className="text-secondary font-medium">Risk Distribution:</span>
                    <span className="px-2 py-0.5 rounded bg-red-100 text-red-800 font-bold">
                      High: {bulkResult.summary.risk_distribution['High Risk'] || 0}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-amber-100 text-amber-800 font-bold">
                      Medium: {bulkResult.summary.risk_distribution['Medium Risk'] || 0}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-800 font-bold">
                      Low: {bulkResult.summary.risk_distribution['Low Risk'] || 0}
                    </span>
                  </div>

                  {/* Predictions Preview Table */}
                  <div className="max-h-52 overflow-y-auto border border-surface-variant rounded-lg bg-surface-container-lowest mt-1">
                    <table className="w-full text-left border-collapse text-[11px]">
                      <thead>
                        <tr className="bg-surface-container-low border-b border-surface-variant text-secondary">
                          <th className="p-2.5">Row / ID</th>
                          <th className="p-2.5">Probability</th>
                          <th className="p-2.5">Predicted Churn</th>
                          <th className="p-2.5">Risk Tier</th>
                          <th className="p-2.5">Recommended Intervention</th>
                        </tr>
                      </thead>
                      <tbody>
                        {bulkResult.predictions.slice(0, 10).map((p, i) => (
                          <tr key={i} className="border-b border-surface-variant hover:bg-surface-container-low/50">
                            <td className="p-2.5 font-medium">{p.customer_id || `Row ${i + 1}`}</td>
                            <td className="p-2.5 font-bold tabular-nums">{(p.churn_probability * 100).toFixed(1)}%</td>
                            <td className="p-2.5">
                              <span
                                className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${
                                  p.predicted_churn === 1 ? 'bg-red-100 text-red-800' : 'bg-emerald-100 text-emerald-800'
                                }`}
                              >
                                {p.predicted_churn === 1 ? 'Yes' : 'No'}
                              </span>
                            </td>
                            <td className="p-2.5">
                              <span
                                className={`px-1.5 py-0.5 rounded text-[10px] font-semibold ${
                                  p.risk_category === 'High Risk'
                                    ? 'bg-red-50 text-red-700 border border-red-200'
                                    : p.risk_category === 'Medium Risk'
                                    ? 'bg-amber-50 text-amber-700 border border-amber-200'
                                    : 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                                }`}
                              >
                                {p.risk_category}
                              </span>
                            </td>
                            <td className="p-2.5 truncate max-w-xs text-secondary">
                              {p.retention_recommendations?.[0] || 'Standard Retention'}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  {bulkResult.predictions.length > 10 && (
                    <span className="text-[11px] text-secondary text-right">
                      Showing 10 of {bulkResult.predictions.length} scored records. Download CSV for full callset.
                    </span>
                  )}
                </div>
              )}

              {/* Action Buttons */}
              <div className="flex items-center justify-end gap-3 mt-3 pt-4 border-t border-surface-variant">
                <button
                  type="button"
                  onClick={() => setIsBulkModalOpen(false)}
                  className="h-9 px-4 rounded-lg border border-surface-variant text-[12px] font-medium text-on-surface hover:bg-surface-container-low transition-colors"
                >
                  Close
                </button>
                <button
                  type="submit"
                  disabled={!bulkFile || bulkLoading}
                  className="h-9 px-5 rounded-lg bg-primary hover:bg-[#a00010] text-on-primary font-semibold text-[12px] flex items-center gap-2 shadow-xs disabled:opacity-50 transition-colors"
                >
                  {bulkLoading && <span className="material-symbols-outlined text-[16px] animate-spin">progress_activity</span>}
                  <span>Execute Batch Inference</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
      {/* Toast Notification Banner */}
      {toastMessage && (
        <div className="fixed bottom-6 right-6 z-50 bg-neutral-900 text-white px-4 py-2.5 rounded-xl shadow-xl flex items-center gap-2 border border-white/10 text-[13px] font-medium">
          <span className="material-symbols-outlined text-[18px] text-emerald-400">check_circle</span>
          <span>{toastMessage}</span>
        </div>
      )}

      {/* LLM Remediation & Churn Diagnostic Report Modal */}
      {reportCustomer && reportPrediction && (
        <ReportModal
          isOpen={isReportModalOpen}
          onClose={() => setIsReportModalOpen(false)}
          customer={reportCustomer}
          prediction={reportPrediction}
          modelName="XGBoost Classifier"
        />
      )}
    </div>
  );
};
