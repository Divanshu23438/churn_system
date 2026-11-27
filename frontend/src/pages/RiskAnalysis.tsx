import React, { useState, useEffect } from 'react';
import {
  api,
  type RiskDistributionData,
  type CustomerRecord,
  type ModelPerformanceData,
} from '../services/api';
import { CardSkeleton, LoadingSkeleton, ErrorBanner, EmptyState } from '../components/Feedback';

export const RiskAnalysis: React.FC = () => {
  const [riskData, setRiskData] = useState<RiskDistributionData | null>(null);
  const [modelPerf, setModelPerf] = useState<ModelPerformanceData | null>(null);
  const [highRiskCustomers, setHighRiskCustomers] = useState<CustomerRecord[]>([]);
  const [split, setSplit] = useState<'all' | 'train' | 'test'>('all');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [distRes, perfRes, custRes] = await Promise.all([
        api.getRiskDistribution(split === 'all' ? undefined : split),
        api.getModelPerformance(),
        api.listCustomers({ risk_category: 'High Risk', page_size: 6, sort_by: 'Churn_Probability' }),
      ]);
      setRiskData(distRes);
      setModelPerf(perfRes);
      setHighRiskCustomers(custRes.items || []);
    } catch (err: any) {
      setError(err.message || 'Failed to fetch risk distribution from backend.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [split]);

  if (loading) {
    return (
      <div className="flex flex-col gap-6 w-full">
        <div className="w-64 h-8 bg-surface-container-high rounded animate-pulse" />
        <CardSkeleton count={4} />
        <div className="bg-surface-container-lowest border border-surface-variant rounded-lg p-5">
          <LoadingSkeleton rows={5} height="h-8" />
        </div>
      </div>
    );
  }

  if (error || !riskData) {
    return (
      <div className="flex flex-col gap-6 w-full">
        <ErrorBanner
          title="Risk Analysis Service Error"
          message={error || 'Unable to retrieve risk distribution from /api/v1/dashboard/risk-distribution.'}
          onRetry={loadData}
        />
      </div>
    );
  }

  const highTier = riskData.risk_tiers.find((t) => t.risk_category === 'High Risk');
  const medTier = riskData.risk_tiers.find((t) => t.risk_category === 'Medium Risk');
  const lowTier = riskData.risk_tiers.find((t) => t.risk_category === 'Low Risk');

  const highCount = highTier?.customer_count || 0;
  const highRev = highTier?.monthly_revenue ? (highTier.monthly_revenue / 1000).toFixed(1) : '0';
  const highChurnRate = highTier?.actual_churn_rate_percent.toFixed(1) || '0';

  return (
    <div className="flex flex-col gap-6 w-full">
      {/* Title Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-headline-lg text-headline-lg font-bold text-on-surface tracking-tight">
            Comprehensive Risk Stratification &amp; Drivers
          </h1>
          <p className="font-body-md text-secondary mt-0.5">
            Stratified metrics across scope: <strong className="text-on-surface capitalize">{riskData.scope.replace('_', ' ')}</strong> ({riskData.total_customers.toLocaleString('en-IN')} total accounts).
          </p>
        </div>
        <div className="flex items-center gap-1.5 bg-surface-container-low p-1 rounded-lg border border-surface-variant">
          <button
            onClick={() => setSplit('all')}
            className={`px-3 py-1 rounded text-label-sm font-semibold transition-colors ${
              split === 'all'
                ? 'bg-surface-container-lowest text-on-surface shadow-xs'
                : 'text-secondary hover:text-on-surface'
            }`}
          >
            Full Dataset (7,043)
          </button>
          <button
            onClick={() => setSplit('train')}
            className={`px-3 py-1 rounded text-label-sm font-semibold transition-colors ${
              split === 'train'
                ? 'bg-surface-container-lowest text-on-surface shadow-xs'
                : 'text-secondary hover:text-on-surface'
            }`}
          >
            Train Set (5,634)
          </button>
          <button
            onClick={() => setSplit('test')}
            className={`px-3 py-1 rounded text-label-sm font-semibold transition-colors ${
              split === 'test'
                ? 'bg-surface-container-lowest text-on-surface shadow-xs'
                : 'text-secondary hover:text-on-surface'
            }`}
          >
            Test Set (1,409)
          </button>
        </div>
      </div>

      {/* Row 1: KPI Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-5">
        {/* KPI 1 */}
        <div className="bg-surface-container-lowest border border-surface-variant rounded-lg p-space-lg flex flex-col justify-between">
          <div className="flex items-start justify-between">
            <span className="text-secondary font-label-md font-medium">Subscribers at High Risk</span>
            <div className="w-8 h-8 rounded bg-primary/10 flex items-center justify-center">
              <span className="material-symbols-outlined text-primary text-[18px]">shield_person</span>
            </div>
          </div>
          <div className="mt-3">
            <div className="font-metric-xl text-metric-xl text-on-surface tracking-tight font-bold tabular-nums">
              {highCount.toLocaleString('en-IN')}
            </div>
            <div className="flex items-center gap-1.5 mt-1 text-body-sm">
              <span className="inline-flex items-center text-primary font-semibold font-label-sm">
                {highTier ? highTier.percentage_of_customers.toFixed(1) : 0}% of scope
              </span>
              <span className="text-secondary font-label-sm">classified ≥ 0.60 probability</span>
            </div>
          </div>
        </div>

        {/* KPI 2 */}
        <div className="bg-surface-container-lowest border border-surface-variant rounded-lg p-space-lg flex flex-col justify-between">
          <div className="flex items-start justify-between">
            <span className="text-secondary font-label-md font-medium">High Risk Churn Precision</span>
            <div className="w-8 h-8 rounded bg-surface-container flex items-center justify-center">
              <span className="material-symbols-outlined text-secondary text-[18px]">speed</span>
            </div>
          </div>
          <div className="mt-3">
            <div className="font-metric-xl text-metric-xl text-on-surface tracking-tight font-bold tabular-nums">
              {highChurnRate}%
            </div>
            <div className="flex items-center gap-1.5 mt-1 text-body-sm">
              <span className="text-secondary font-label-sm">
                {highTier?.actual_churners} verified churners in tier
              </span>
            </div>
          </div>
        </div>

        {/* KPI 3 */}
        <div className="bg-surface-container-lowest border border-surface-variant rounded-lg p-space-lg flex flex-col justify-between">
          <div className="flex items-start justify-between">
            <span className="text-secondary font-label-md font-medium">High-Risk Monthly Exposure</span>
            <div className="w-8 h-8 rounded bg-primary/10 flex items-center justify-center">
              <span className="material-symbols-outlined text-primary text-[18px]">currency_rupee</span>
            </div>
          </div>
          <div className="mt-3">
            <div className="font-metric-xl text-metric-xl text-primary tracking-tight font-bold tabular-nums">
              ₹{highRev}K /mo
            </div>
            <div className="flex items-center gap-1.5 mt-1 text-body-sm">
              <span className="text-secondary font-label-sm">Monthly billing exposure across accounts with p ≥ 0.60</span>
            </div>
          </div>
        </div>

        {/* KPI 4 */}
        <div className="bg-surface-container-lowest border border-surface-variant rounded-lg p-space-lg flex flex-col justify-between">
          <div className="flex items-start justify-between">
            <span className="text-secondary font-label-md font-medium">Model Calibration</span>
            <div className="w-8 h-8 rounded bg-amber-50 flex items-center justify-center">
              <span className="material-symbols-outlined text-amber-700 text-[18px]">tune</span>
            </div>
          </div>
          <div className="mt-3">
            <div className="font-metric-xl text-metric-xl text-on-surface tracking-tight font-bold tabular-nums">
              p ≥ 0.60
            </div>
            <div className="flex items-center gap-1.5 mt-1 text-body-sm">
              <span className="text-secondary font-label-sm">Optimal retention cost-benefit point</span>
            </div>
          </div>
        </div>
      </div>

      {/* Row 2: 60% Left / 40% Right */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Left: Top Feature Importance Drivers (from modelPerformance) */}
        <div className="lg:col-span-7 bg-surface-container-lowest border border-surface-variant rounded-lg flex flex-col">
          <div className="px-space-lg py-space-md border-b border-surface-variant flex items-center justify-between">
            <div>
              <h2 className="font-headline-sm text-headline-sm text-on-surface font-semibold">
                XGBoost Feature Risk Attribution
              </h2>
              <p className="font-body-sm text-body-sm text-secondary">
                Relative feature impact on predicted customer churn propensity
              </p>
            </div>
            <span className="px-2 py-0.5 rounded text-[11px] font-semibold bg-surface-container text-on-surface">
              Gain Metric
            </span>
          </div>

          <div className="p-space-lg flex flex-col gap-3.5 flex-1 justify-around">
            {(modelPerf?.top_feature_importances || []).slice(0, 7).map((feat, idx) => {
              const pct = (feat.importance * 100).toFixed(2);
              const isHigh = idx < 2;

              return (
                <div key={feat.feature} className="flex flex-col gap-1">
                  <div className="flex items-center justify-between text-[12px]">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[11px] font-bold text-secondary">
                        {String(idx + 1).padStart(2, '0')}
                      </span>
                      <span className="font-medium text-on-surface">{feat.feature}</span>
                    </div>
                    <span className="font-bold text-on-surface tabular-nums">{pct}%</span>
                  </div>
                  <div className="w-full h-2 rounded-full bg-surface-container overflow-hidden">
                    <div
                      className={`h-full rounded-full transition-all duration-300 ${
                        isHigh ? 'bg-primary' : 'bg-slate-500'
                      }`}
                      style={{ width: `${Math.min(100, feat.importance * 100 * 3.5)}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Right: Risk Tiers Breakdown */}
        <div className="lg:col-span-5 bg-surface-container-lowest border border-surface-variant rounded-lg flex flex-col justify-between">
          <div className="px-space-lg py-space-md border-b border-surface-variant flex items-center justify-between">
            <h2 className="font-headline-sm text-headline-sm text-on-surface font-semibold">
              Live Risk Tier Breakdown
            </h2>
            <span className="font-label-sm text-secondary text-[11px]">
              Scope: {riskData.total_customers.toLocaleString('en-IN')} Total
            </span>
          </div>

          <div className="p-space-lg flex flex-col gap-4 flex-1 justify-around">
            {/* High Risk Tier Card */}
            <div className="p-3.5 rounded-lg border border-red-200 bg-red-50/50 dark:bg-red-950/20 flex flex-col gap-2">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="w-2.5 h-2.5 rounded-full bg-primary" />
                  <span className="font-bold text-[14px] text-primary">High Risk Tier (≥ 0.60)</span>
                </div>
                <span className="text-[12px] font-semibold text-primary tabular-nums">
                  {highTier ? highTier.percentage_of_customers.toFixed(1) : 0}%
                </span>
              </div>
              <div className="grid grid-cols-3 gap-2 text-[11px] pt-1">
                <div>
                  <span className="text-secondary block">Accounts:</span>
                  <span className="font-bold text-on-surface">{highTier?.customer_count || 0}</span>
                </div>
                <div>
                  <span className="text-secondary block">Actual Churn:</span>
                  <span className="font-bold text-primary">{highTier?.actual_churn_rate_percent.toFixed(1)}%</span>
                </div>
                <div>
                  <span className="text-secondary block">Monthly Exposure:</span>
                  <span className="font-bold text-on-surface">₹{highTier?.monthly_revenue ? (highTier.monthly_revenue / 1000).toFixed(1) : 0}k</span>
                </div>
              </div>
            </div>

            {/* Medium Risk Tier Card */}
            <div className="p-3.5 rounded-lg border border-amber-200 bg-amber-50/50 dark:bg-amber-950/20 flex flex-col gap-2">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="w-2.5 h-2.5 rounded-full bg-amber-500" />
                  <span className="font-bold text-[14px] text-amber-800 dark:text-amber-400">Medium Risk (0.30 - 0.59)</span>
                </div>
                <span className="text-[12px] font-semibold text-amber-800 dark:text-amber-400 tabular-nums">
                  {medTier ? medTier.percentage_of_customers.toFixed(1) : 0}%
                </span>
              </div>
              <div className="grid grid-cols-3 gap-2 text-[11px] pt-1">
                <div>
                  <span className="text-secondary block">Accounts:</span>
                  <span className="font-bold text-on-surface">{medTier?.customer_count || 0}</span>
                </div>
                <div>
                  <span className="text-secondary block">Actual Churn:</span>
                  <span className="font-bold text-amber-700">{medTier?.actual_churn_rate_percent.toFixed(1)}%</span>
                </div>
                <div>
                  <span className="text-secondary block">Monthly Exposure:</span>
                  <span className="font-bold text-on-surface">₹{medTier?.monthly_revenue ? (medTier.monthly_revenue / 1000).toFixed(1) : 0}k</span>
                </div>
              </div>
            </div>

            {/* Low Risk Tier Card */}
            <div className="p-3.5 rounded-lg border border-emerald-200 bg-emerald-50/50 dark:bg-emerald-950/20 flex flex-col gap-2">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="w-2.5 h-2.5 rounded-full bg-emerald-500" />
                  <span className="font-bold text-[14px] text-emerald-800 dark:text-emerald-400">Low Risk Tier (&lt; 0.30)</span>
                </div>
                <span className="text-[12px] font-semibold text-emerald-800 dark:text-emerald-400 tabular-nums">
                  {lowTier ? lowTier.percentage_of_customers.toFixed(1) : 0}%
                </span>
              </div>
              <div className="grid grid-cols-3 gap-2 text-[11px] pt-1">
                <div>
                  <span className="text-secondary block">Accounts:</span>
                  <span className="font-bold text-on-surface">{lowTier?.customer_count || 0}</span>
                </div>
                <div>
                  <span className="text-secondary block">Actual Churn:</span>
                  <span className="font-bold text-emerald-700">{lowTier?.actual_churn_rate_percent.toFixed(1)}%</span>
                </div>
                <div>
                  <span className="text-secondary block">Monthly Exposure:</span>
                  <span className="font-bold text-on-surface">₹{lowTier?.monthly_revenue ? (lowTier.monthly_revenue / 1000).toFixed(1) : 0}k</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Row 3: Live High-Risk Customer Watchlist Sample */}
      <div className="bg-surface-container-lowest border border-surface-variant rounded-lg overflow-hidden flex flex-col">
        <div className="px-space-lg py-space-md border-b border-surface-variant flex items-center justify-between">
          <h2 className="font-headline-sm text-headline-sm text-on-surface font-semibold">
            Live High-Risk Accounts Sample
          </h2>
          <span className="text-secondary text-[12px]">Fetched from live dataset query</span>
        </div>
        <div className="overflow-x-auto">
          {highRiskCustomers.length === 0 ? (
            <EmptyState
              title="No High-Risk Customers"
              description="No accounts were returned in the high risk tier."
            />
          ) : (
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-surface-container-low border-b border-surface-variant text-[11px] uppercase text-secondary">
                  <th className="px-4 py-2.5 font-semibold">Customer ID</th>
                  <th className="px-4 py-2.5 font-semibold">Contract</th>
                  <th className="px-4 py-2.5 font-semibold">Tenure</th>
                  <th className="px-4 py-2.5 font-semibold">Monthly Charge Exposure (₹)</th>
                  <th className="px-4 py-2.5 font-semibold text-center">Predicted Probability</th>
                  <th className="px-4 py-2.5 font-semibold">Action</th>
                </tr>
              </thead>
              <tbody>
                {highRiskCustomers.map((cust) => (
                  <tr key={cust.customer_id} className="h-12 border-b border-surface-variant hover:bg-surface-container-low">
                    <td className="px-4 font-semibold text-on-surface tabular-nums">{cust.customer_id}</td>
                    <td className="px-4 text-secondary text-[13px]">{cust.contract}</td>
                    <td className="px-4 text-secondary tabular-nums">{cust.tenure_months} mos</td>
                    <td className="px-4 text-on-surface font-semibold tabular-nums">₹{cust.monthly_charge.toFixed(2)}</td>
                    <td className="px-4 text-center">
                      <span className="px-2 py-0.5 rounded bg-primary-fixed text-primary font-bold text-[11px] tabular-nums">
                        {(cust.churn_probability * 100).toFixed(1)}%
                      </span>
                    </td>
                    <td className="px-4 text-secondary text-[12px] truncate max-w-xs">
                      {cust.retention_recommendations?.[0] || 'Offer annual contract incentive'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
};
