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

export const ChurnPrediction: React.FC = () => {
  const [watchlist, setWatchlist] = useState<CustomerRecord[]>([]);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [modelPerf, setModelPerf] = useState<ModelPerformanceData | null>(null);
  const [pageLoading, setPageLoading] = useState(true);
  const [pageError, setPageError] = useState<string | null>(null);

  const [isSingleModalOpen, setIsSingleModalOpen] = useState(false);
  const [isBulkModalOpen, setIsBulkModalOpen] = useState(false);

  // Exact Pydantic CustomerFeaturesInput form schema
  const [singleForm, setSingleForm] = useState<CustomerFeaturesInput>({
    CustomerID: 'CUST-DEMO-901',
    Gender: 'Male',
    Age: 45,
    Under30: 'No',
    SeniorCitizen: 'No',
    Married: 'No',
    Dependents: 'No',
    NumberofDependents: 0,
    ReferredaFriend: 'No',
    Number_of_Referrals: 0,
    TenureinMonths: 4,
    Offer: 'No Offer',
    PhoneService: 'Yes',
    AvgMonthlyLongDistanceCharges: 12.5,
    MultipleLines: 'No',
    InternetService: 'Yes',
    InternetType: 'Fiber Optic',
    AvgMonthlyGBDownload: 32.0,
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
    MonthlyCharge: 85.5,
  });

  const [singleResult, setSingleResult] = useState<PredictionResult | null>(null);
  const [singleLoading, setSingleLoading] = useState(false);
  const [singleError, setSingleError] = useState<string | null>(null);

  // Bulk CSV state
  const [bulkFile, setBulkFile] = useState<File | null>(null);
  const [bulkLoading, setBulkLoading] = useState(false);
  const [bulkResult, setBulkResult] = useState<BulkPredictionResponse | null>(null);
  const [bulkError, setBulkError] = useState<string | null>(null);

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

  const handleSinglePredict = async (e: React.FormEvent) => {
    e.preventDefault();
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

  const handleBulkUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!bulkFile) return;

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

  const downloadBulkResultsAsCsv = () => {
    if (!bulkResult) return;
    const headers = ['CustomerID', 'ChurnProbability', 'PredictedChurn', 'ChurnLabel', 'RiskCategory', 'RetentionRecommendations'];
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
            onClick={() => setIsSingleModalOpen(true)}
            className="h-9 px-3.5 rounded-lg bg-surface-container-lowest border border-surface-variant flex items-center gap-2 font-label-md text-label-md text-on-surface hover:bg-surface-container-low transition-colors font-medium text-[13px]"
            type="button"
          >
            <span className="material-symbols-outlined text-[17px] text-primary">person_search</span>
            <span>Single Customer Prediction</span>
          </button>

          <button
            onClick={() => setIsBulkModalOpen(true)}
            className="h-9 px-4 rounded-lg bg-primary hover:bg-[#a00010] text-on-primary flex items-center gap-2 font-label-md text-label-md font-semibold transition-colors text-[13px]"
            type="button"
          >
            <span className="material-symbols-outlined text-[17px]">upload_file</span>
            <span>Bulk CSV Inference</span>
          </button>
        </div>
      </div>

      {/* KPI Row (4 Cards) */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-5">
        {/* KPI 1 */}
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

        {/* KPI 2 */}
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

        {/* KPI 3 */}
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

        {/* KPI 4 */}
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

      {/* Middle Row (Feature Importance & Risk Weights from live backend) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Left: Top Feature Importances */}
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

        {/* Right: Contract Breakdown Distribution */}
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
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {/* MODAL 1: SINGLE CUSTOMER INFERENCE (100% Wired to POST /api/v1/predict) */}
      {isSingleModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-surface-container-lowest border border-surface-variant rounded-xl max-w-3xl w-full max-h-[90vh] overflow-y-auto shadow-2xl flex flex-col">
            <div className="px-6 py-4 border-b border-surface-variant flex items-center justify-between sticky top-0 bg-surface-container-lowest z-10">
              <div className="flex items-center gap-2.5">
                <span className="material-symbols-outlined text-primary text-[22px]">person_search</span>
                <h3 className="font-headline-sm font-bold text-on-surface">
                  Live XGBoost Inference (Single Customer)
                </h3>
              </div>
              <button
                onClick={() => setIsSingleModalOpen(false)}
                className="w-8 h-8 rounded-lg hover:bg-surface-container-low flex items-center justify-center text-secondary"
              >
                <span className="material-symbols-outlined text-[20px]">close</span>
              </button>
            </div>

            <form onSubmit={handleSinglePredict} className="p-6 flex flex-col gap-4">
              <p className="text-[12px] text-secondary">
                Submit raw customer attributes to <code>POST /api/v1/predict</code>. The backend executes feature preprocessing and returns XGBoost probability and risk classification.
              </p>

              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3 text-[12px]">
                <div>
                  <label className="font-semibold text-on-surface block mb-1">Customer ID</label>
                  <input
                    type="text"
                    value={singleForm.CustomerID}
                    onChange={(e) => setSingleForm({ ...singleForm, CustomerID: e.target.value })}
                    className="w-full h-8 px-2.5 rounded border border-surface-variant bg-surface-container-lowest text-on-surface"
                  />
                </div>
                <div>
                  <label className="font-semibold text-on-surface block mb-1">Gender</label>
                  <select
                    value={singleForm.Gender}
                    onChange={(e) => setSingleForm({ ...singleForm, Gender: e.target.value as any })}
                    className="w-full h-8 px-2 rounded border border-surface-variant bg-surface-container-lowest text-on-surface"
                  >
                    <option value="Male">Male</option>
                    <option value="Female">Female</option>
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-on-surface block mb-1">Age</label>
                  <input
                    type="number"
                    min="18"
                    max="100"
                    value={singleForm.Age}
                    onChange={(e) => setSingleForm({ ...singleForm, Age: Number(e.target.value) })}
                    className="w-full h-8 px-2.5 rounded border border-surface-variant bg-surface-container-lowest text-on-surface"
                  />
                </div>
                <div>
                  <label className="font-semibold text-on-surface block mb-1">Tenure (Months)</label>
                  <input
                    type="number"
                    min="0"
                    max="120"
                    value={singleForm.TenureinMonths}
                    onChange={(e) => setSingleForm({ ...singleForm, TenureinMonths: Number(e.target.value) })}
                    className="w-full h-8 px-2.5 rounded border border-surface-variant bg-surface-container-lowest text-on-surface"
                  />
                </div>
                <div>
                  <label className="font-semibold text-on-surface block mb-1">Contract Type</label>
                  <select
                    value={singleForm.Contract}
                    onChange={(e) => setSingleForm({ ...singleForm, Contract: e.target.value as any })}
                    className="w-full h-8 px-2 rounded border border-surface-variant bg-surface-container-lowest text-on-surface"
                  >
                    <option value="Month-to-Month">Month-to-Month</option>
                    <option value="One Year">One Year</option>
                    <option value="Two Year">Two Year</option>
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-on-surface block mb-1">Monthly Charges (₹)</label>
                  <input
                    type="number"
                    step="0.01"
                    min="1"
                    max="500"
                    value={singleForm.MonthlyCharge}
                    onChange={(e) => setSingleForm({ ...singleForm, MonthlyCharge: Number(e.target.value) })}
                    className="w-full h-8 px-2.5 rounded border border-surface-variant bg-surface-container-lowest text-on-surface"
                  />
                </div>
                <div>
                  <label className="font-semibold text-on-surface block mb-1">Internet Type</label>
                  <select
                    value={singleForm.InternetType}
                    onChange={(e) => setSingleForm({ ...singleForm, InternetType: e.target.value })}
                    className="w-full h-8 px-2 rounded border border-surface-variant bg-surface-container-lowest text-on-surface"
                  >
                    <option value="Fiber Optic">Fiber Optic</option>
                    <option value="DSL">DSL</option>
                    <option value="Cable">Cable</option>
                    <option value="No Internet">No Internet</option>
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-on-surface block mb-1">Tech Support</label>
                  <select
                    value={singleForm.PremiumTechSupport}
                    onChange={(e) => setSingleForm({ ...singleForm, PremiumTechSupport: e.target.value as any })}
                    className="w-full h-8 px-2 rounded border border-surface-variant bg-surface-container-lowest text-on-surface"
                  >
                    <option value="No">No</option>
                    <option value="Yes">Yes</option>
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-on-surface block mb-1">Online Security</label>
                  <select
                    value={singleForm.OnlineSecurity}
                    onChange={(e) => setSingleForm({ ...singleForm, OnlineSecurity: e.target.value as any })}
                    className="w-full h-8 px-2 rounded border border-surface-variant bg-surface-container-lowest text-on-surface"
                  >
                    <option value="No">No</option>
                    <option value="Yes">Yes</option>
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-on-surface block mb-1">Payment Method</label>
                  <select
                    value={singleForm.PaymentMethod}
                    onChange={(e) => setSingleForm({ ...singleForm, PaymentMethod: e.target.value as any })}
                    className="w-full h-8 px-2 rounded border border-surface-variant bg-surface-container-lowest text-on-surface"
                  >
                    <option value="Bank Withdrawal">Bank Withdrawal</option>
                    <option value="Credit Card">Credit Card</option>
                    <option value="Mailed Check">Mailed Check</option>
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-on-surface block mb-1">Offer</label>
                  <select
                    value={singleForm.Offer}
                    onChange={(e) => setSingleForm({ ...singleForm, Offer: e.target.value })}
                    className="w-full h-8 px-2 rounded border border-surface-variant bg-surface-container-lowest text-on-surface"
                  >
                    <option value="No Offer">No Offer</option>
                    <option value="Offer A">Offer A</option>
                    <option value="Offer B">Offer B</option>
                    <option value="Offer C">Offer C</option>
                    <option value="Offer D">Offer D</option>
                    <option value="Offer E">Offer E</option>
                  </select>
                </div>
                <div>
                  <label className="font-semibold text-on-surface block mb-1">Paperless Billing</label>
                  <select
                    value={singleForm.PaperlessBilling}
                    onChange={(e) => setSingleForm({ ...singleForm, PaperlessBilling: e.target.value as any })}
                    className="w-full h-8 px-2 rounded border border-surface-variant bg-surface-container-lowest text-on-surface"
                  >
                    <option value="Yes">Yes</option>
                    <option value="No">No</option>
                  </select>
                </div>
              </div>

              {singleError && (
                <div className="p-3 rounded bg-red-50 text-primary border border-red-200 text-[12px]">
                  {singleError}
                </div>
              )}

              {singleResult && (
                <div
                  className={`p-4 rounded-lg border mt-2 flex flex-col gap-2 ${
                    singleResult.risk_category === 'High Risk'
                      ? 'bg-red-50 border-red-200 text-red-900'
                      : singleResult.risk_category === 'Medium Risk'
                      ? 'bg-amber-50 border-amber-200 text-amber-900'
                      : 'bg-emerald-50 border-emerald-200 text-emerald-900'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <div>
                      <span className="text-[11px] font-bold uppercase">Live Model Prediction</span>
                      <div className="text-2xl font-bold">
                        {(singleResult.churn_probability * 100).toFixed(2)}% Churn Probability
                      </div>
                    </div>
                    <span className="px-3 py-1 rounded bg-surface-container-lowest border border-surface-variant text-on-surface text-[13px] font-bold shadow-xs">
                      {singleResult.risk_category}
                    </span>
                  </div>
                  <div className="text-[12px]">
                    <strong>Classification:</strong>{' '}
                    {singleResult.predicted_churn === 1 ? 'Predicted Churn (Flagged)' : 'Predicted Retain'}{' '}
                    (Cutoff: {singleResult.threshold_used})
                  </div>
                  <div className="text-[12px]">
                    <strong>Prescribed Action:</strong>{' '}
                    {singleResult.retention_recommendations?.join(' | ') || 'None'}
                  </div>
                </div>
              )}

              <div className="flex items-center justify-end gap-3 mt-4 pt-4 border-t border-surface-variant">
                <button
                  type="button"
                  onClick={() => setIsSingleModalOpen(false)}
                  className="h-9 px-4 rounded-lg border border-surface-variant text-[12px] font-medium text-on-surface"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={singleLoading}
                  className="h-9 px-4 rounded-lg bg-primary hover:bg-[#a00010] text-on-primary font-semibold text-[12px] flex items-center gap-2"
                >
                  {singleLoading && <span className="material-symbols-outlined text-[16px] animate-spin">progress_activity</span>}
                  <span>Execute Prediction</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL 2: BULK CSV BATCH INFERENCE */}
      {isBulkModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-surface-container-lowest border border-surface-variant rounded-xl max-w-3xl w-full max-h-[90vh] overflow-y-auto shadow-2xl flex flex-col">
            <div className="px-6 py-4 border-b border-surface-variant flex items-center justify-between sticky top-0 bg-surface-container-lowest z-10">
              <div className="flex items-center gap-2.5">
                <span className="material-symbols-outlined text-primary text-[22px]">upload_file</span>
                <h3 className="font-headline-sm font-bold text-on-surface">
                  Batch Inference via CSV Upload
                </h3>
              </div>
              <button
                onClick={() => setIsBulkModalOpen(false)}
                className="w-8 h-8 rounded-lg hover:bg-surface-container-low flex items-center justify-center text-secondary"
              >
                <span className="material-symbols-outlined text-[20px]">close</span>
              </button>
            </div>

            <form onSubmit={handleBulkUpload} className="p-6 flex flex-col gap-4">
              <p className="text-[12px] text-secondary">
                Upload a telecom customer callset (.csv) matching feature headers to generate batch inferences via <code>POST /api/v1/predict/bulk-csv</code>.
              </p>

              <div className="border-2 border-dashed border-surface-variant rounded-lg p-6 flex flex-col items-center justify-center gap-2 text-center bg-surface-container-low">
                <span className="material-symbols-outlined text-[36px] text-secondary">csv</span>
                <div className="text-[13px] font-medium text-on-surface">
                  {bulkFile ? bulkFile.name : 'Select or drop your customer CSV file'}
                </div>
                <input
                  type="file"
                  accept=".csv"
                  onChange={(e) => setBulkFile(e.target.files?.[0] || null)}
                  className="text-[12px] text-secondary mt-2"
                />
              </div>

              {bulkError && (
                <div className="p-3 rounded bg-red-50 text-primary border border-red-200 text-[12px]">
                  {bulkError}
                </div>
              )}

              {bulkResult && (
                <div className="p-4 rounded-lg bg-surface-container-low border border-surface-variant flex flex-col gap-3">
                  <div className="flex items-center justify-between border-b border-surface-variant pb-2">
                    <span className="font-bold text-[13px] text-on-surface">Batch Inference Results</span>
                    <button
                      type="button"
                      onClick={downloadBulkResultsAsCsv}
                      className="h-7 px-3 rounded bg-primary text-on-primary text-[11px] font-semibold flex items-center gap-1"
                    >
                      <span className="material-symbols-outlined text-[14px]">download</span>
                      Download Results CSV
                    </button>
                  </div>
                  <div className="grid grid-cols-3 gap-2 text-[12px]">
                    <div>
                      <span className="text-secondary block">Total Processed:</span>
                      <span className="font-bold text-on-surface">{bulkResult.summary.total_customers}</span>
                    </div>
                    <div>
                      <span className="text-secondary block">Predicted Churn Rate:</span>
                      <span className="font-bold text-primary">
                        {bulkResult.summary.predicted_churn_rate_percent.toFixed(2)}%
                      </span>
                    </div>
                    <div>
                      <span className="text-secondary block">Churn Count:</span>
                      <span className="font-bold text-on-surface">{bulkResult.summary.predicted_churn_count}</span>
                    </div>
                  </div>

                  {/* Sample table of first few predictions */}
                  <div className="max-h-48 overflow-y-auto border border-surface-variant rounded bg-surface-container-lowest mt-2">
                    <table className="w-full text-left border-collapse text-[11px]">
                      <thead>
                        <tr className="bg-surface-container-low border-b border-surface-variant">
                          <th className="p-2">Customer ID</th>
                          <th className="p-2">Probability</th>
                          <th className="p-2">Risk Tier</th>
                          <th className="p-2">Action</th>
                        </tr>
                      </thead>
                      <tbody>
                        {bulkResult.predictions.slice(0, 8).map((p, i) => (
                          <tr key={i} className="border-b border-surface-variant">
                            <td className="p-2 font-medium">{p.customer_id || `Row ${i + 1}`}</td>
                            <td className="p-2 tabular-nums">{(p.churn_probability * 100).toFixed(1)}%</td>
                            <td className="p-2">
                              <span className="px-1.5 py-0.5 rounded text-[10px] font-semibold bg-surface-container">
                                {p.risk_category}
                              </span>
                            </td>
                            <td className="p-2 truncate max-w-xs">{p.retention_recommendations?.[0] || 'N/A'}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              <div className="flex items-center justify-end gap-3 mt-4 pt-4 border-t border-surface-variant">
                <button
                  type="button"
                  onClick={() => setIsBulkModalOpen(false)}
                  className="h-9 px-4 rounded-lg border border-surface-variant text-[12px] font-medium text-on-surface"
                >
                  Close
                </button>
                <button
                  type="submit"
                  disabled={!bulkFile || bulkLoading}
                  className="h-9 px-4 rounded-lg bg-primary hover:bg-[#a00010] text-on-primary font-semibold text-[12px] flex items-center gap-2 disabled:opacity-50"
                >
                  {bulkLoading && <span className="material-symbols-outlined text-[16px] animate-spin">progress_activity</span>}
                  <span>Execute Batch Inference</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
