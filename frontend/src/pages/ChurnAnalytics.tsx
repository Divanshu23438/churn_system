import React, { useState, useEffect } from 'react';
import { api, type ChurnDistributionData, type DashboardSummary, type SegmentChurnItem } from '../services/api';
import { CardSkeleton, LoadingSkeleton, ErrorBanner } from '../components/Feedback';

export const ChurnAnalytics: React.FC = () => {
  const [churnData, setChurnData] = useState<ChurnDistributionData | null>(null);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [activeDimension, setActiveDimension] = useState<'contract' | 'internet' | 'payment' | 'tenure' | 'offer'>('contract');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [distRes, sumRes] = await Promise.all([
        api.getChurnDistribution(),
        api.getSummary(),
      ]);
      setChurnData(distRes);
      setSummary(sumRes);
    } catch (err: any) {
      setError(err.message || 'Failed to fetch churn analytics distribution from backend.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  if (loading) {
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

  if (error || !churnData || !summary) {
    return (
      <div className="flex flex-col gap-6 w-full">
        <ErrorBanner
          title="Churn Analytics Data Unavailable"
          message={error || 'Unable to retrieve distribution metrics from /api/v1/dashboard/churn-distribution.'}
          onRetry={loadData}
        />
      </div>
    );
  }

  const overall = churnData.overall;
  const segments: SegmentChurnItem[] =
    activeDimension === 'contract'
      ? churnData.by_contract
      : activeDimension === 'internet'
      ? churnData.by_internet_type
      : activeDimension === 'payment'
      ? churnData.by_payment_method
      : activeDimension === 'tenure'
      ? churnData.by_tenure_cohort
      : churnData.by_offer;

  const totalEvaluated = overall.total_customers;
  const churnRatePct = overall.actual.churn_rate_percent.toFixed(2);
  const totalChurned = overall.actual.churned;
  const predictedRatePct = overall.predicted.churn_rate_percent.toFixed(2);

  return (
    <div className="flex flex-col gap-6 w-full">
      {/* Title Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-headline-lg text-headline-lg font-bold text-on-surface tracking-tight">
            Churn Analytics &amp; Attrition Diagnostics
          </h1>
          <p className="font-body-md text-secondary mt-0.5">
            Real customer breakdowns across contracts, internet tiers, billing methods, and tenure cohorts.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="font-label-sm text-secondary uppercase tracking-wider font-semibold">Base:</span>
          <span className="px-2.5 py-1 rounded bg-surface-container font-mono text-[12px] text-on-surface">
            {totalEvaluated.toLocaleString('en-IN')} Records
          </span>
        </div>
      </div>

      {/* Row 1: 4 KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
        {/* KPI 1: Overall Actual Churn */}
        <div className="bg-surface-container-lowest border border-surface-variant rounded-lg p-space-lg flex flex-col justify-between gap-space-md">
          <div className="flex items-center justify-between">
            <span className="font-label-md text-label-md text-secondary">Ground-Truth Churn Rate</span>
            <span className="material-symbols-outlined text-[18px] text-primary">person_cancel</span>
          </div>
          <div className="flex flex-col gap-1">
            <span className="font-metric-xl text-metric-xl text-on-surface tabular-nums font-bold">
              {churnRatePct}%
            </span>
            <span className="text-[12px] text-secondary">
              {totalChurned.toLocaleString('en-IN')} churned subscribers
            </span>
          </div>
          <div className="pt-2 border-t border-surface-variant flex items-center justify-between text-[11px] text-secondary">
            <span>Predicted rate: <strong className="text-primary">{predictedRatePct}%</strong></span>
          </div>
        </div>

        {/* KPI 2: Retained Customers */}
        <div className="bg-surface-container-lowest border border-surface-variant rounded-lg p-space-lg flex flex-col justify-between gap-space-md">
          <div className="flex items-center justify-between">
            <span className="font-label-md text-label-md text-secondary">Retained Subscriber Base</span>
            <span className="material-symbols-outlined text-[18px] text-emerald-600">verified</span>
          </div>
          <div className="flex flex-col gap-1">
            <span className="font-metric-xl text-metric-xl text-emerald-700 dark:text-emerald-400 tabular-nums font-bold">
              {overall.actual.retained.toLocaleString('en-IN')}
            </span>
            <span className="text-[12px] text-secondary">
              {(100 - overall.actual.churn_rate_percent).toFixed(2)}% retention rate
            </span>
          </div>
          <div className="pt-2 border-t border-surface-variant text-[11px] text-secondary">
            <span>Stable recurring customer base</span>
          </div>
        </div>

        {/* KPI 3: Mean Monthly Charge */}
        <div className="bg-surface-container-lowest border border-surface-variant rounded-lg p-space-lg flex flex-col justify-between gap-space-md">
          <div className="flex items-center justify-between">
            <span className="font-label-md text-label-md text-secondary">Average Monthly ARPU</span>
            <span className="material-symbols-outlined text-[18px] text-secondary">currency_rupee</span>
          </div>
          <div className="flex flex-col gap-1">
            <span className="font-metric-xl text-metric-xl text-on-surface tabular-nums font-bold">
              ₹{summary.average_monthly_charge.toFixed(2)}
            </span>
            <span className="text-[12px] text-secondary">
              Monthly revenue: ₹{(summary.total_monthly_revenue / 1000).toFixed(1)}k
            </span>
          </div>
          <div className="pt-2 border-t border-surface-variant text-[11px] text-secondary">
            <span>Across all active customer plans</span>
          </div>
        </div>

        {/* KPI 4: Mean Tenure */}
        <div className="bg-surface-container-lowest border border-surface-variant rounded-lg p-space-lg flex flex-col justify-between gap-space-md">
          <div className="flex items-center justify-between">
            <span className="font-label-md text-label-md text-secondary">Average Account Tenure</span>
            <span className="material-symbols-outlined text-[18px] text-secondary">schedule</span>
          </div>
          <div className="flex flex-col gap-1">
            <span className="font-metric-xl text-metric-xl text-on-surface tabular-nums font-bold">
              {summary.average_tenure_months.toFixed(1)} mos
            </span>
            <span className="text-[12px] text-secondary">
              Mean customer loyalty duration
            </span>
          </div>
          <div className="pt-2 border-t border-surface-variant text-[11px] text-secondary">
            <span>Primary risk inflection &lt; 12 months</span>
          </div>
        </div>
      </div>

      {/* Row 2: Dynamic Segment Breakdown */}
      <div className="bg-surface-container-lowest border border-surface-variant rounded-lg flex flex-col">
        <div className="px-space-lg py-space-md border-b border-surface-variant flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-headline-sm text-headline-sm text-on-surface font-semibold">
              Categorical Churn Breakdown
            </h2>
            <span className="text-[12px] text-secondary">
              Computed from live dataset distributions
            </span>
          </div>
          {/* Dimension Toggle Pills */}
          <div className="flex flex-wrap items-center bg-surface-container-low p-1 rounded-lg border border-surface-variant gap-1">
            <button
              onClick={() => setActiveDimension('contract')}
              className={`px-3 py-1 rounded text-label-sm font-semibold transition-colors ${
                activeDimension === 'contract'
                  ? 'bg-surface-container-lowest text-on-surface shadow-xs'
                  : 'text-secondary hover:text-on-surface'
              }`}
            >
              Contract
            </button>
            <button
              onClick={() => setActiveDimension('internet')}
              className={`px-3 py-1 rounded text-label-sm font-semibold transition-colors ${
                activeDimension === 'internet'
                  ? 'bg-surface-container-lowest text-on-surface shadow-xs'
                  : 'text-secondary hover:text-on-surface'
              }`}
            >
              Internet Type
            </button>
            <button
              onClick={() => setActiveDimension('payment')}
              className={`px-3 py-1 rounded text-label-sm font-semibold transition-colors ${
                activeDimension === 'payment'
                  ? 'bg-surface-container-lowest text-on-surface shadow-xs'
                  : 'text-secondary hover:text-on-surface'
              }`}
            >
              Payment Method
            </button>
            <button
              onClick={() => setActiveDimension('tenure')}
              className={`px-3 py-1 rounded text-label-sm font-semibold transition-colors ${
                activeDimension === 'tenure'
                  ? 'bg-surface-container-lowest text-on-surface shadow-xs'
                  : 'text-secondary hover:text-on-surface'
              }`}
            >
              Tenure Cohort
            </button>
            <button
              onClick={() => setActiveDimension('offer')}
              className={`px-3 py-1 rounded text-label-sm font-semibold transition-colors ${
                activeDimension === 'offer'
                  ? 'bg-surface-container-lowest text-on-surface shadow-xs'
                  : 'text-secondary hover:text-on-surface'
              }`}
            >
              Offer Type
            </button>
          </div>
        </div>

        <div className="p-space-lg flex flex-col gap-4">
          {segments.map((seg) => {
            const isHighVulnerability = seg.actual_churn_rate_percent >= 30;

            return (
              <div
                key={seg.segment}
                className="p-3.5 rounded-lg border border-surface-variant bg-surface-container-low flex flex-col gap-2"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-[14px] text-on-surface">{seg.segment}</span>
                    {isHighVulnerability && (
                      <span className="px-2 py-0.5 rounded bg-primary-fixed text-primary text-[10px] font-bold">
                        High Churn Vulnerability
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-4 text-[12px]">
                    <span className="text-secondary">
                      Accounts: <strong className="text-on-surface">{seg.total_customers.toLocaleString('en-IN')}</strong>
                    </span>
                    <span className="text-secondary">
                      Churned: <strong className="text-primary">{seg.actual_churned}</strong>
                    </span>
                    <span className="font-bold text-primary tabular-nums text-[13px]">
                      {seg.actual_churn_rate_percent}% Churn Rate
                    </span>
                  </div>
                </div>

                <div className="w-full h-2.5 rounded-full bg-surface-container overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all duration-300 ${
                      isHighVulnerability ? 'bg-primary' : 'bg-emerald-600'
                    }`}
                    style={{ width: `${Math.min(100, seg.actual_churn_rate_percent * 2)}%` }}
                  />
                </div>

                <div className="flex items-center justify-between text-[11px] text-secondary pt-0.5">
                  <span>Model Predicted Rate: {seg.predicted_churn_rate_percent}%</span>
                  <span>Average Churn Probability: {(seg.average_churn_probability * 100).toFixed(1)}%</span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Row 3: Tenure Cohort Retention Matrix (Live from by_tenure_cohort) */}
      <div className="bg-surface-container-lowest border border-surface-variant rounded-lg overflow-hidden flex flex-col">
        <div className="px-space-lg py-space-md border-b border-surface-variant flex items-center justify-between">
          <div>
            <h2 className="font-headline-sm text-headline-sm text-on-surface font-semibold">
              Tenure Cohort Lifecycle Retention Matrix
            </h2>
            <span className="text-[12px] text-secondary">
              Actual subscriber retention grouped by tenure duration bins
            </span>
          </div>
          <span className="text-[12px] font-semibold text-secondary">
            4 Cohort Bins
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="bg-surface-container-low border-b border-surface-variant text-[11px] uppercase text-secondary">
                <th className="py-2.5 px-4 font-semibold">Tenure Cohort</th>
                <th className="py-2.5 px-4 font-semibold text-right">Total Accounts</th>
                <th className="py-2.5 px-4 font-semibold text-right">Retained Base</th>
                <th className="py-2.5 px-4 font-semibold text-right">Actual Churned</th>
                <th className="py-2.5 px-4 font-semibold text-right">Actual Churn Rate</th>
                <th className="py-2.5 px-4 font-semibold text-right">Retention Rate</th>
                <th className="py-2.5 px-4 font-semibold text-right">Mean Risk Score</th>
              </tr>
            </thead>
            <tbody>
              {churnData.by_tenure_cohort.map((tc) => {
                const retRate = (100 - tc.actual_churn_rate_percent).toFixed(2);
                const isCritical = tc.actual_churn_rate_percent >= 35;

                return (
                  <tr key={tc.segment} className="h-12 border-b border-surface-variant hover:bg-surface-container-low">
                    <td className="px-4 font-bold text-on-surface text-[13px]">{tc.segment}</td>
                    <td className="px-4 text-right tabular-nums text-on-surface">
                      {tc.total_customers.toLocaleString('en-IN')}
                    </td>
                    <td className="px-4 text-right tabular-nums text-emerald-700 font-semibold">
                      {tc.actual_retained.toLocaleString('en-IN')}
                    </td>
                    <td className="px-4 text-right tabular-nums text-primary font-semibold">
                      {tc.actual_churned.toLocaleString('en-IN')}
                    </td>
                    <td className="px-4 text-right tabular-nums">
                      <span
                        className={`inline-flex items-center px-2 py-0.5 rounded text-[11px] font-bold ${
                          isCritical ? 'bg-red-50 text-primary border border-red-200' : 'bg-surface-container text-secondary'
                        }`}
                      >
                        {tc.actual_churn_rate_percent}%
                      </span>
                    </td>
                    <td className="px-4 text-right tabular-nums text-on-surface font-bold text-[13px]">
                      {retRate}%
                    </td>
                    <td className="px-4 text-right tabular-nums text-secondary">
                      {(tc.average_churn_probability * 100).toFixed(1)}%
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
