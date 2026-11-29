import React, { useState, useMemo } from 'react';
import type {
  CustomerFeaturesInput,
  PredictionResult,
  ChurnReportResponse,
} from '../services/api';
import {
  buildLocalChurnReport,
  downloadReportFile,
  printOrSaveAsPdf,
  copyReportToClipboard,
} from '../services/reportGenerator';

interface ReportModalProps {
  isOpen: boolean;
  onClose: () => void;
  customer: CustomerFeaturesInput;
  prediction: PredictionResult;
  modelName?: string;
}

export const ReportModal: React.FC<ReportModalProps> = ({
  isOpen,
  onClose,
  customer,
  prediction,
  modelName = 'XGBoost Classifier',
}) => {
  const [viewFormat, setViewFormat] = useState<'formatted' | 'markdown' | 'json' | 'csv'>('formatted');
  const [copySuccess, setCopySuccess] = useState<boolean>(false);

  const reportData: ChurnReportResponse = useMemo(() => {
    return buildLocalChurnReport(customer, prediction, modelName);
  }, [customer, prediction, modelName]);

  if (!isOpen) return null;

  const handleCopy = async () => {
    let textToCopy = reportData.report_markdown;
    if (viewFormat === 'json') {
      textToCopy = JSON.stringify(reportData.report_json, null, 2);
    } else if (viewFormat === 'csv') {
      textToCopy = reportData.report_csv || '';
    }
    const ok = await copyReportToClipboard(textToCopy);
    if (ok) {
      setCopySuccess(true);
      setTimeout(() => setCopySuccess(false), 2500);
    }
  };

  const handlePrintPdf = () => {
    printOrSaveAsPdf(reportData, customer, prediction);
  };

  const handleDownloadMd = () => {
    const cid = reportData.customer_id.replace(/[^a-zA-Z0-9_-]/g, '_');
    downloadReportFile(
      reportData.report_markdown,
      `churn_report_${cid}.md`,
      'text/markdown'
    );
  };

  const handleDownloadJson = () => {
    const cid = reportData.customer_id.replace(/[^a-zA-Z0-9_-]/g, '_');
    downloadReportFile(
      JSON.stringify(reportData.report_json, null, 2),
      `churn_data_${cid}.json`,
      'application/json'
    );
  };

  const handleDownloadCsv = () => {
    const cid = reportData.customer_id.replace(/[^a-zA-Z0-9_-]/g, '_');
    downloadReportFile(
      reportData.report_csv || '',
      `churn_record_${cid}.csv`,
      'text/csv'
    );
  };

  const isHighRisk = prediction.risk_category === 'High Risk';
  const isMedRisk = prediction.risk_category === 'Medium Risk';
  const isChurn = prediction.predicted_churn === 1;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-xs p-4 sm:p-6 overflow-y-auto">
      <div className="bg-surface-container-lowest border border-surface-variant rounded-2xl max-w-5xl w-full max-h-[94vh] flex flex-col shadow-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-150">
        
        {/* Modal Header */}
        <div className="px-6 py-4 border-b border-surface-variant bg-surface-container-low flex items-center justify-between sticky top-0 z-10">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-primary/10 text-primary flex items-center justify-center">
              <span className="material-symbols-outlined text-[24px]">description</span>
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="font-headline-sm font-bold text-on-surface text-[17px]">
                  Customer Churn Risk &amp; Assessment Report
                </h3>
                <span className="px-2.5 py-0.5 rounded-full bg-surface-container-lowest border border-surface-variant font-mono text-[11px] font-bold text-on-surface">
                  {reportData.customer_id}
                </span>
                <span
                  className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold ${
                    isHighRisk
                      ? 'bg-red-600 text-white'
                      : isMedRisk
                      ? 'bg-amber-600 text-white'
                      : 'bg-emerald-600 text-white'
                  }`}
                >
                  {prediction.risk_category} ({(prediction.churn_probability * 100).toFixed(1)}%)
                </span>
              </div>
              <p className="text-[12px] text-secondary mt-0.5">
                Complete record of configured customer profile parameters, prediction metrics, and TreeSHAP risk factors.
              </p>
            </div>
          </div>

          <button
            onClick={onClose}
            type="button"
            className="w-8 h-8 rounded-lg hover:bg-surface-container-high flex items-center justify-center text-secondary transition-colors"
            title="Close Report Inspector"
          >
            <span className="material-symbols-outlined text-[20px]">close</span>
          </button>
        </div>

        {/* View Switcher Bar */}
        <div className="px-6 py-3 border-b border-surface-variant bg-surface-container-lowest flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-1.5 text-[12px]">
            <span className="font-medium text-secondary mr-2">Report Format:</span>
            <button
              type="button"
              onClick={() => setViewFormat('formatted')}
              className={`px-3 py-1.5 rounded-lg font-semibold transition-all flex items-center gap-1.5 ${
                viewFormat === 'formatted'
                  ? 'bg-primary text-on-primary shadow-xs'
                  : 'bg-surface-container-low text-on-surface hover:bg-surface-container-high'
              }`}
            >
              <span className="material-symbols-outlined text-[15px]">table_chart</span>
              <span>Audit Document</span>
            </button>
            <button
              type="button"
              onClick={() => setViewFormat('markdown')}
              className={`px-3 py-1.5 rounded-lg font-semibold transition-all flex items-center gap-1.5 ${
                viewFormat === 'markdown'
                  ? 'bg-primary text-on-primary shadow-xs'
                  : 'bg-surface-container-low text-on-surface hover:bg-surface-container-high'
              }`}
            >
              <span className="material-symbols-outlined text-[15px]">article</span>
              <span>Markdown (.md)</span>
            </button>
            <button
              type="button"
              onClick={() => setViewFormat('json')}
              className={`px-3 py-1.5 rounded-lg font-semibold transition-all flex items-center gap-1.5 ${
                viewFormat === 'json'
                  ? 'bg-primary text-on-primary shadow-xs'
                  : 'bg-surface-container-low text-on-surface hover:bg-surface-container-high'
              }`}
            >
              <span className="material-symbols-outlined text-[15px]">data_object</span>
              <span>JSON (.json)</span>
            </button>
            <button
              type="button"
              onClick={() => setViewFormat('csv')}
              className={`px-3 py-1.5 rounded-lg font-semibold transition-all flex items-center gap-1.5 ${
                viewFormat === 'csv'
                  ? 'bg-primary text-on-primary shadow-xs'
                  : 'bg-surface-container-low text-on-surface hover:bg-surface-container-high'
              }`}
            >
              <span className="material-symbols-outlined text-[15px]">grid_on</span>
              <span>CSV (.csv)</span>
            </button>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handlePrintPdf}
              className="h-8 px-3 rounded-lg border border-surface-variant bg-surface-container-low hover:bg-surface-container-high text-on-surface text-[12px] font-semibold flex items-center gap-1.5 shadow-xs transition-colors"
              title="Open browser print dialog to print or save as PDF"
            >
              <span className="material-symbols-outlined text-[16px]">print</span>
              <span>Print / Save as PDF</span>
            </button>
          </div>
        </div>

        {/* Content Area */}
        <div className="p-6 overflow-y-auto flex-1 bg-surface-container-lowest text-[13px] leading-relaxed">
          {viewFormat === 'formatted' ? (
            <div className="flex flex-col gap-6">
              {/* Outcome Banner */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="p-3.5 bg-surface-container-low rounded-xl border border-surface-variant">
                  <span className="text-[11px] font-bold uppercase tracking-wider text-secondary block mb-1">
                    Prediction Outcome
                  </span>
                  <span className={`text-[17px] font-extrabold ${isChurn ? 'text-red-600' : 'text-emerald-700'}`}>
                    {isChurn ? 'Will Churn' : 'Retained'}
                  </span>
                </div>
                <div className="p-3.5 bg-surface-container-low rounded-xl border border-surface-variant">
                  <span className="text-[11px] font-bold uppercase tracking-wider text-secondary block mb-1">
                    Churn Probability
                  </span>
                  <span className="text-[17px] font-extrabold text-on-surface">
                    {(prediction.churn_probability * 100).toFixed(2)}%
                  </span>
                </div>
                <div className="p-3.5 bg-surface-container-low rounded-xl border border-surface-variant">
                  <span className="text-[11px] font-bold uppercase tracking-wider text-secondary block mb-1">
                    Risk Category
                  </span>
                  <span className={`text-[17px] font-extrabold ${isHighRisk ? 'text-red-600' : isMedRisk ? 'text-amber-600' : 'text-emerald-700'}`}>
                    {prediction.risk_category}
                  </span>
                </div>
                <div className="p-3.5 bg-surface-container-low rounded-xl border border-surface-variant">
                  <span className="text-[11px] font-bold uppercase tracking-wider text-secondary block mb-1">
                    Decision Threshold
                  </span>
                  <span className="text-[17px] font-extrabold text-on-surface">
                    {prediction.threshold_used}
                  </span>
                </div>
              </div>

              {/* Full Pre-Prediction Configured Customer Details */}
              <div className="bg-surface-container-low/50 rounded-xl border border-surface-variant overflow-hidden">
                <div className="px-4 py-3 bg-surface-container-low border-b border-surface-variant flex items-center justify-between">
                  <h4 className="font-bold text-on-surface text-[14px]">
                    1. Configured Customer Profile (All Parameters Filled)
                  </h4>
                  <span className="text-[11px] text-secondary">Pre-Prediction Input Features</span>
                </div>

                <div className="p-4 grid grid-cols-1 md:grid-cols-2 gap-4 text-[12px]">
                  {/* Demographics */}
                  <div className="p-3 rounded-lg bg-surface-container-lowest border border-surface-variant space-y-1.5">
                    <span className="font-bold text-[11px] uppercase tracking-wider text-secondary block mb-2 border-b border-surface-variant pb-1">
                      Demographics &amp; Household
                    </span>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Gender:</span><span className="font-semibold text-on-surface">{customer.Gender}</span></div>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Age:</span><span className="font-semibold text-on-surface">{customer.Age} years</span></div>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Senior Citizen:</span><span className="font-semibold text-on-surface">{customer.SeniorCitizen}</span></div>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Young Adult (&lt; 30):</span><span className="font-semibold text-on-surface">{customer.Under30}</span></div>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Married / Partner:</span><span className="font-semibold text-on-surface">{customer.Married}</span></div>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Dependents:</span><span className="font-semibold text-on-surface">{customer.Dependents} ({customer.NumberofDependents})</span></div>
                    <div className="flex justify-between py-0.5"><span className="text-secondary">Referrals:</span><span className="font-semibold text-on-surface">{customer.ReferredaFriend} ({customer.Number_of_Referrals} referrals)</span></div>
                  </div>

                  {/* Contract & Billing */}
                  <div className="p-3 rounded-lg bg-surface-container-lowest border border-surface-variant space-y-1.5">
                    <span className="font-bold text-[11px] uppercase tracking-wider text-secondary block mb-2 border-b border-surface-variant pb-1">
                      Contract, Billing &amp; Financials
                    </span>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Contract Type:</span><span className="font-bold text-primary">{customer.Contract}</span></div>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Tenure:</span><span className="font-semibold text-on-surface">{customer.TenureinMonths} Months</span></div>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Monthly Charge:</span><span className="font-bold text-on-surface">₹{customer.MonthlyCharge.toFixed(2)}</span></div>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Active Offer:</span><span className="font-semibold text-on-surface">{!customer.Offer || customer.Offer.trim().toLowerCase() === 'none' ? 'No Offer' : customer.Offer}</span></div>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Paperless Billing:</span><span className="font-semibold text-on-surface">{customer.PaperlessBilling}</span></div>
                    <div className="flex justify-between py-0.5"><span className="text-secondary">Payment Method:</span><span className="font-semibold text-on-surface">{customer.PaymentMethod}</span></div>
                  </div>

                  {/* Phone & Internet */}
                  <div className="p-3 rounded-lg bg-surface-container-lowest border border-surface-variant space-y-1.5">
                    <span className="font-bold text-[11px] uppercase tracking-wider text-secondary block mb-2 border-b border-surface-variant pb-1">
                      Phone &amp; Internet Services
                    </span>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Phone Service:</span><span className="font-semibold text-on-surface">{customer.PhoneService}</span></div>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Multiple Lines:</span><span className="font-semibold text-on-surface">{customer.MultipleLines}</span></div>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Long Distance Charges:</span><span className="font-semibold text-on-surface">₹{customer.AvgMonthlyLongDistanceCharges.toFixed(2)}</span></div>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Internet Service:</span><span className="font-semibold text-on-surface">{customer.InternetService}</span></div>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Internet Type:</span><span className="font-bold text-on-surface">{!customer.InternetType || customer.InternetType.trim().toLowerCase() === 'none' ? 'No Internet' : customer.InternetType}</span></div>
                    <div className="flex justify-between py-0.5"><span className="text-secondary">Monthly GB Download:</span><span className="font-semibold text-on-surface">{customer.AvgMonthlyGBDownload} GB</span></div>
                  </div>

                  {/* Security & Streaming Add-ons */}
                  <div className="p-3 rounded-lg bg-surface-container-lowest border border-surface-variant space-y-1.5">
                    <span className="font-bold text-[11px] uppercase tracking-wider text-secondary block mb-2 border-b border-surface-variant pb-1">
                      Digital Security &amp; Entertainment Add-ons
                    </span>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Online Security:</span><span className="font-semibold text-on-surface">{customer.OnlineSecurity}</span></div>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Online Backup:</span><span className="font-semibold text-on-surface">{customer.OnlineBackup}</span></div>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Device Protection:</span><span className="font-semibold text-on-surface">{customer.DeviceProtectionPlan}</span></div>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Premium Tech Support:</span><span className="font-semibold text-on-surface">{customer.PremiumTechSupport}</span></div>
                    <div className="flex justify-between py-0.5 border-b border-surface-variant/40"><span className="text-secondary">Streaming TV &amp; Movies:</span><span className="font-semibold text-on-surface">{customer.StreamingTV} / {customer.StreamingMovies}</span></div>
                    <div className="flex justify-between py-0.5"><span className="text-secondary">Unlimited Data:</span><span className="font-semibold text-on-surface">{customer.UnlimitedData}</span></div>
                  </div>
                </div>
              </div>

              {/* TreeSHAP Feature Explainability */}
              {prediction.feature_contributions && prediction.feature_contributions.length > 0 && (
                <div className="bg-surface-container-low/50 rounded-xl border border-surface-variant overflow-hidden">
                  <div className="px-4 py-3 bg-surface-container-low border-b border-surface-variant flex items-center justify-between">
                    <div>
                      <h4 className="font-bold text-on-surface text-[14px]">
                        2. TreeSHAP Key Risk Drivers &amp; Feature Impact
                      </h4>
                      <p className="text-[11px] text-secondary">
                        Aggregated feature contributions in model log-odds space
                      </p>
                    </div>
                    <span className="text-[11px] font-semibold text-secondary px-2 py-0.5 rounded bg-surface-container-highest/60">
                      Log-Odds Scale
                    </span>
                  </div>
                  <div className="p-4 grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-[12px]">
                    {prediction.feature_contributions.map((fc, idx) => (
                      <div
                        key={idx}
                        className="p-3 rounded-lg bg-surface-container-lowest border border-surface-variant flex items-center justify-between gap-3 shadow-xs"
                      >
                        <div className="flex flex-col min-w-0 pr-1">
                          <span className="font-bold text-on-surface truncate">{fc.feature}</span>
                          <span className="text-[11px] text-secondary truncate">
                            Value: <strong className="text-on-surface font-semibold">{fc.feature_value !== undefined && fc.feature_value !== null ? String(fc.feature_value) : '—'}</strong>
                          </span>
                        </div>
                        <div className="flex flex-col items-end shrink-0 gap-1">
                          <span className="font-mono font-bold text-[12px] text-on-surface">
                            {fc.contribution > 0 ? `+${fc.contribution.toFixed(4)}` : fc.contribution.toFixed(4)}
                          </span>
                          <span
                            className={`px-2 py-0.5 rounded text-[10px] font-bold ${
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

              {/* Recommended Retention Interventions */}
              {prediction.retention_recommendations && prediction.retention_recommendations.length > 0 && (
                <div className="bg-surface-container-low/50 rounded-xl border border-surface-variant overflow-hidden">
                  <div className="px-4 py-3 bg-surface-container-low border-b border-surface-variant">
                    <h4 className="font-bold text-on-surface text-[14px]">
                      3. Prescribed Retention Recommendations
                    </h4>
                  </div>
                  <div className="p-4">
                    <ul className="flex flex-col gap-2 text-[12px]">
                      {prediction.retention_recommendations.map((rec, i) => (
                        <li key={i} className="flex items-start gap-2">
                          <span className="material-symbols-outlined text-primary text-[18px] shrink-0 mt-0.5">
                            check_circle
                          </span>
                          <span className="text-on-surface font-medium">{rec}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}
            </div>
          ) : viewFormat === 'markdown' ? (
            <pre className="whitespace-pre-wrap font-mono text-on-surface bg-surface-container-low/60 p-5 rounded-xl border border-surface-variant overflow-x-auto text-[12px]">
              {reportData.report_markdown}
            </pre>
          ) : viewFormat === 'json' ? (
            <pre className="whitespace-pre-wrap font-mono text-on-surface bg-surface-container-low/60 p-5 rounded-xl border border-surface-variant overflow-x-auto text-[12px]">
              {JSON.stringify(reportData.report_json, null, 2)}
            </pre>
          ) : (
            <pre className="whitespace-pre-wrap font-mono text-on-surface bg-surface-container-low/60 p-5 rounded-xl border border-surface-variant overflow-x-auto text-[12px]">
              {reportData.report_csv}
            </pre>
          )}
        </div>

        {/* Modal Footer with Download Actions */}
        <div className="px-6 py-4 border-t border-surface-variant bg-surface-container-low flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleCopy}
              className={`h-9 px-4 rounded-lg font-semibold text-[12px] flex items-center gap-2 transition-all shadow-xs ${
                copySuccess
                  ? 'bg-emerald-600 text-white'
                  : 'bg-surface-container-lowest border border-surface-variant text-on-surface hover:bg-surface-container-high'
              }`}
            >
              <span className="material-symbols-outlined text-[16px]">
                {copySuccess ? 'check' : 'content_copy'}
              </span>
              <span>{copySuccess ? 'Copied to Clipboard!' : 'Copy Report Summary'}</span>
            </button>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleDownloadCsv}
              className="h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest hover:bg-surface-container-high text-on-surface text-[12px] font-semibold flex items-center gap-1.5 transition-colors"
              title="Download full CSV row with inputs and predictions"
            >
              <span className="material-symbols-outlined text-[16px]">grid_on</span>
              <span>Download .CSV</span>
            </button>

            <button
              type="button"
              onClick={handleDownloadJson}
              className="h-9 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest hover:bg-surface-container-high text-on-surface text-[12px] font-semibold flex items-center gap-1.5 transition-colors"
              title="Download structured JSON report data"
            >
              <span className="material-symbols-outlined text-[16px]">data_object</span>
              <span>Download .JSON</span>
            </button>

            <button
              type="button"
              onClick={handleDownloadMd}
              className="h-9 px-4 rounded-lg bg-primary hover:bg-[#a00010] text-on-primary font-semibold text-[12px] flex items-center gap-2 shadow-sm transition-colors"
              title="Download formatted markdown report file"
            >
              <span className="material-symbols-outlined text-[16px]">download</span>
              <span>Download .MD Report</span>
            </button>
          </div>
        </div>

      </div>
    </div>
  );
};
