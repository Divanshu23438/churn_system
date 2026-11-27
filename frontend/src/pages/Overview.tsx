import React, { useState, useEffect } from 'react';
import { api, type DashboardSummary, type CustomerRecord } from '../services/api';
import { CardSkeleton, LoadingSkeleton, ErrorBanner, EmptyState } from '../components/Feedback';

export const Overview: React.FC = () => {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [priorityQueue, setPriorityQueue] = useState<CustomerRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [riskFilter, setRiskFilter] = useState<'all' | 'critical'>('all');
  const [dispatchedOffers, setDispatchedOffers] = useState<Record<string, boolean>>({});

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [sumRes, custRes] = await Promise.all([
        api.getSummary(),
        api.listCustomers({
          risk_category: 'High Risk',
          page_size: 6,
          sort_by: 'Churn_Probability',
          sort_order: 'desc',
        }),
      ]);
      setSummary(sumRes);
      setPriorityQueue(custRes.items || []);
    } catch (err: any) {
      setError(err.message || 'Failed to fetch executive dashboard metrics from backend.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleTriggerOffer = (customerId: string) => {
    setDispatchedOffers((prev) => ({ ...prev, [customerId]: true }));
  };

  if (loading) {
    return (
      <div className="flex flex-col gap-6 w-full">
        <div className="w-64 h-8 bg-surface-container-high rounded animate-pulse" />
        <CardSkeleton count={4} />
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div className="lg:col-span-8 bg-surface-container-lowest border border-surface-variant rounded-lg p-5">
            <LoadingSkeleton rows={5} height="h-8" />
          </div>
          <div className="lg:col-span-4 bg-surface-container-lowest border border-surface-variant rounded-lg p-5">
            <LoadingSkeleton rows={4} height="h-6" />
          </div>
        </div>
      </div>
    );
  }

  if (error || !summary) {
    return (
      <div className="flex flex-col gap-6 w-full">
        <ErrorBanner
          title="FastAPI Dashboard Service Unreachable"
          message={error || 'Unable to retrieve telemetry summary from /api/v1/dashboard/summary.'}
          onRetry={loadData}
        />
      </div>
    );
  }

  const totalBase = summary.total_customers;
  const churnRatePct = summary.predicted_churn_rate_percent.toFixed(2);
  const actualChurnRatePct = summary.actual_churn_rate_percent.toFixed(2);
  const revAtRisk = (summary.high_risk_monthly_revenue_at_risk / 1000).toFixed(1);
  const avgMonthlyCharge = summary.average_monthly_charge.toFixed(2);

  const lowRiskCount = summary.risk_distribution['Low Risk'] || 0;
  const medRiskCount = summary.risk_distribution['Medium Risk'] || 0;
  const highRiskCount = summary.risk_distribution['High Risk'] || 0;

  const lowRiskPct = totalBase > 0 ? Math.round((lowRiskCount / totalBase) * 100) : 0;
  const medRiskPct = totalBase > 0 ? Math.round((medRiskCount / totalBase) * 100) : 0;
  const highRiskPct = totalBase > 0 ? Math.round((highRiskCount / totalBase) * 100) : 0;

  const filteredQueue = priorityQueue.filter((item) => {
    if (riskFilter === 'critical') {
      return (item.churn_probability || 0) >= 0.75;
    }
    return true;
  });

  return (
    <div className="flex flex-col gap-6 w-full">
      {/* Title Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-headline-lg text-headline-lg font-bold text-on-surface tracking-tight">
            Executive Churn &amp; Retention Overview
          </h1>
          <p className="font-body-md text-secondary mt-0.5">
            Live telemetry synced from backend: {totalBase.toLocaleString('en-IN')} total subscribers analyzed.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-400 border border-emerald-200 dark:border-emerald-800 text-[12px] font-medium">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
            FastAPI Live Connected
          </span>
        </div>
      </div>

      {/* ROW 1: KPI CARDS */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
        {/* Card 1: Total Managed Base */}
        <div className="bg-surface-container-lowest border border-surface-variant rounded-lg p-space-lg flex flex-col justify-between gap-space-md">
          <div className="flex items-center justify-between">
            <span className="font-label-md text-label-md text-secondary">Total Customers</span>
            <span className="material-symbols-outlined text-[18px] text-secondary">database</span>
          </div>
          <div className="flex flex-col gap-space-xs">
            <span className="font-metric-xl text-metric-xl text-on-surface tabular-nums font-bold">
              {totalBase.toLocaleString('en-IN')}
            </span>
            <div className="flex items-center gap-1 font-label-sm text-label-sm text-secondary">
              <span>{summary.actual_retained_customers.toLocaleString('en-IN')} retained / {summary.actual_churned_customers.toLocaleString('en-IN')} churned</span>
            </div>
          </div>
        </div>

        {/* Card 2: Predicted Churn Rate */}
        <div className="bg-surface-container-lowest border border-surface-variant rounded-lg p-space-lg flex flex-col justify-between gap-space-md">
          <div className="flex items-center justify-between">
            <span className="font-label-md text-label-md text-secondary">Model Predicted Churn Rate</span>
            <span className="material-symbols-outlined text-[18px] text-primary">trending_down</span>
          </div>
          <div className="flex flex-col gap-space-xs">
            <span className="font-metric-xl text-metric-xl text-primary tabular-nums font-bold">
              {churnRatePct}%
            </span>
            <div className="flex items-center gap-1 font-label-sm text-label-sm text-secondary">
              <span>Actual ground-truth rate: {actualChurnRatePct}%</span>
            </div>
          </div>
        </div>

        {/* Card 3: Revenue Exposure */}
        <div className="bg-surface-container-lowest border border-surface-variant rounded-lg p-space-lg flex flex-col justify-between gap-space-md">
          <div className="flex items-center justify-between">
            <span className="font-label-md text-label-md text-secondary">High-Risk Monthly Exposure</span>
            <span className="material-symbols-outlined text-[18px] text-primary">currency_rupee</span>
          </div>
          <div className="flex flex-col gap-space-xs">
            <span className="font-metric-xl text-metric-xl text-on-surface tabular-nums font-bold">
              ₹{revAtRisk}K /mo
            </span>
            <span className="font-label-sm text-label-sm text-secondary">
              Active monthly charges across {highRiskCount.toLocaleString('en-IN')} accounts (p ≥ 0.60); billing exposure, not guaranteed loss.
            </span>
          </div>
        </div>

        {/* Card 4: Average Monthly Charge */}
        <div className="bg-surface-container-lowest border border-surface-variant rounded-lg p-space-lg flex flex-col justify-between gap-space-md">
          <div className="flex items-center justify-between">
            <span className="font-label-md text-label-md text-secondary">Average Monthly Charge</span>
            <span className="material-symbols-outlined text-[18px] text-secondary">monitoring</span>
          </div>
          <div className="flex flex-col gap-space-xs">
            <span className="font-metric-xl text-metric-xl text-on-surface tabular-nums font-bold">
              ₹{avgMonthlyCharge}
            </span>
            <div className="flex items-center gap-1 font-label-sm text-label-sm text-tertiary">
              <span>Mean tenure: {summary.average_tenure_months} months</span>
            </div>
          </div>
        </div>
      </div>

      {/* ROW 2: ASYMMETRICAL COLUMN SPLIT (Contract Breakdown & Risk Tiers) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Left: Contract Attrition Breakdown */}
        <div className="lg:col-span-8 bg-surface-container-lowest border border-surface-variant rounded-lg flex flex-col">
          <div className="px-space-lg py-space-md border-b border-surface-variant flex items-center justify-between">
            <div>
              <h2 className="font-headline-sm text-headline-sm text-on-surface font-semibold">
                Contract Type Attrition Breakdown
              </h2>
              <span className="text-[12px] text-secondary">
                Direct calculation from dataset contract groupings
              </span>
            </div>
            <span className="text-[11px] font-semibold text-secondary uppercase">
              Actual vs Predicted
            </span>
          </div>

          <div className="p-space-lg flex flex-col gap-4 flex-1 justify-around">
            {summary.contract_breakdown.map((cb) => (
              <div key={cb.contract} className="flex flex-col gap-1.5 p-3 rounded-lg bg-surface-container-low border border-surface-variant">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-[13px] text-on-surface">{cb.contract}</span>
                    <span className="text-[11px] text-secondary">
                      ({cb.total_customers.toLocaleString('en-IN')} accounts)
                    </span>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="text-[11px] text-secondary">
                      Churned: <strong className="text-on-surface">{cb.actual_churn_count}</strong>
                    </span>
                    <span className="text-[12px] font-bold text-primary tabular-nums">
                      {cb.actual_churn_rate_percent}% Churn Rate
                    </span>
                  </div>
                </div>
                <div className="w-full h-2 rounded-full bg-surface-container overflow-hidden">
                  <div
                    className={`h-full rounded-full ${
                      cb.actual_churn_rate_percent >= 30 ? 'bg-primary' : 'bg-emerald-600'
                    }`}
                    style={{ width: `${Math.min(100, cb.actual_churn_rate_percent * 1.8)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Right: Risk Stratification Tiers */}
        <div className="lg:col-span-4 bg-surface-container-lowest border border-surface-variant rounded-lg flex flex-col justify-between">
          <div className="px-space-lg py-space-md border-b border-surface-variant flex items-center justify-between">
            <h2 className="font-headline-sm text-headline-sm text-on-surface font-semibold">
              Risk Segmentation
            </h2>
            <span className="font-label-sm text-secondary text-[11px] uppercase">Thresholds</span>
          </div>

          <div className="p-space-lg flex flex-col gap-5 flex-1 justify-between">
            {/* Segmented Bar */}
            <div className="flex flex-col gap-2">
              <div className="w-full h-3 rounded-full overflow-hidden flex bg-surface-container-low">
                <div
                  className="h-full bg-emerald-600"
                  style={{ width: `${lowRiskPct}%` }}
                  title={`Low Risk: ${lowRiskPct}%`}
                />
                <div
                  className="h-full bg-amber-500"
                  style={{ width: `${medRiskPct}%` }}
                  title={`Medium Risk: ${medRiskPct}%`}
                />
                <div
                  className="h-full bg-primary"
                  style={{ width: `${highRiskPct}%` }}
                  title={`High Risk: ${highRiskPct}%`}
                />
              </div>

              <div className="grid grid-cols-3 gap-1 text-[11px] text-center pt-1">
                <div className="p-1.5 rounded bg-surface-container-low">
                  <span className="text-secondary block">Low (&lt;0.30)</span>
                  <span className="font-bold text-emerald-700">{lowRiskCount}</span>
                </div>
                <div className="p-1.5 rounded bg-surface-container-low">
                  <span className="text-secondary block">Med (0.3-0.6)</span>
                  <span className="font-bold text-amber-700">{medRiskCount}</span>
                </div>
                <div className="p-1.5 rounded bg-surface-container-low">
                  <span className="text-secondary block">High (≥0.60)</span>
                  <span className="font-bold text-primary">{highRiskCount}</span>
                </div>
              </div>
            </div>

            {/* Top Root Cause Churn Reasons */}
            <div className="flex flex-col gap-2">
              <span className="text-[11px] font-bold text-secondary uppercase tracking-wider">
                Top Churn Root Causes (Dataset Evidence)
              </span>
              <div className="flex flex-col gap-2">
                {summary.top_churn_reasons.map((item, idx) => (
                  <div key={item.reason} className="flex items-center justify-between text-[12px] p-2 rounded bg-surface-container-low">
                    <span className="font-medium text-on-surface truncate pr-2" title={item.reason}>
                      {idx + 1}. {item.reason}
                    </span>
                    <span className="font-bold text-primary tabular-nums shrink-0">
                      {item.count} cases
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* ROW 3: PRIORITY RETENTION QUEUE */}
      <div className="bg-surface-container-lowest border border-surface-variant rounded-lg overflow-hidden flex flex-col">
        <div className="px-space-lg py-space-md border-b border-surface-variant flex flex-wrap items-center justify-between gap-space-sm">
          <div className="flex items-center gap-2">
            <h2 className="font-headline-sm text-headline-sm text-on-surface font-semibold">
              Live Priority Retention Queue
            </h2>
            <span className="text-[12px] text-secondary">
              (Live feed from /api/v1/customers)
            </span>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setRiskFilter('all')}
              className={`px-3 py-1 rounded text-label-sm font-semibold transition-colors ${
                riskFilter === 'all'
                  ? 'bg-primary-fixed text-primary border border-primary'
                  : 'bg-surface-container-lowest text-secondary border border-surface-variant'
              }`}
            >
              All High Risk
            </button>
            <button
              onClick={() => setRiskFilter('critical')}
              className={`px-3 py-1 rounded text-label-sm font-semibold transition-colors ${
                riskFilter === 'critical'
                  ? 'bg-primary-fixed text-primary border border-primary'
                  : 'bg-surface-container-lowest text-secondary border border-surface-variant'
              }`}
            >
              Critical ≥ 75%
            </button>
          </div>
        </div>

        <div className="overflow-x-auto">
          {filteredQueue.length === 0 ? (
            <EmptyState
              title="No Priority Records Found"
              description="No subscribers in the high risk tier match the active filter."
            />
          ) : (
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-surface-container-low border-b border-surface-variant text-[11px] uppercase text-secondary">
                  <th className="px-4 py-2.5 font-semibold">Subscriber ID</th>
                  <th className="px-4 py-2.5 font-semibold">Contract</th>
                  <th className="px-4 py-2.5 font-semibold">Internet Type</th>
                  <th className="px-4 py-2.5 font-semibold">Monthly Charge</th>
                  <th className="px-4 py-2.5 font-semibold text-center">Churn Probability</th>
                  <th className="px-4 py-2.5 font-semibold">Prescribed Retention Action</th>
                  <th className="px-4 py-2.5 font-semibold text-right">Retention Action (Simulated)</th>
                </tr>
              </thead>
              <tbody>
                {filteredQueue.map((customer) => {
                  const prob = (customer.churn_probability * 100).toFixed(1);
                  const isDispatched = dispatchedOffers[customer.customer_id];
                  const primaryRec = customer.retention_recommendations?.[0] || 'Offer annual contract incentive';

                  return (
                    <tr
                      key={customer.customer_id}
                      className="h-12 border-b border-surface-variant hover:bg-surface-container-low transition-colors"
                    >
                      <td className="px-4 font-body-md font-semibold text-on-surface tabular-nums">
                        {customer.customer_id}
                      </td>
                      <td className="px-4 text-secondary text-[13px]">{customer.contract}</td>
                      <td className="px-4 text-secondary text-[13px]">{customer.internet_type}</td>
                      <td className="px-4 text-on-surface font-semibold tabular-nums">
                        ₹{customer.monthly_charge.toFixed(2)}
                      </td>
                      <td className="px-4 text-center">
                        <span className="inline-flex items-center px-2 py-0.5 rounded bg-primary-fixed text-primary font-bold text-[11px] tabular-nums">
                          {prob}%
                        </span>
                      </td>
                      <td className="px-4 text-[12px] text-on-surface font-medium max-w-xs truncate" title={primaryRec}>
                        {primaryRec}
                      </td>
                      <td className="px-4 text-right">
                        {isDispatched ? (
                          <span
                            className="px-2 py-0.5 rounded bg-emerald-50 dark:bg-emerald-950/30 text-[11px] font-bold text-emerald-700 dark:text-emerald-400 border border-emerald-200 dark:border-emerald-800 inline-flex items-center gap-1"
                            title="In-memory client demonstration; no external telecom dispatch occurred."
                          >
                            <span className="material-symbols-outlined text-[13px]">check</span>
                            Simulated (In-Memory)
                          </span>
                        ) : (
                          <button
                            onClick={() => handleTriggerOffer(customer.customer_id)}
                            className="h-7 px-3 rounded border border-primary text-primary hover:bg-primary hover:text-on-primary text-[11px] font-semibold transition-colors"
                            title="Simulate dispatching this retention offer locally"
                          >
                            Simulate Offer
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
        <div className="px-space-lg py-2 bg-surface-container-low border-t border-surface-variant text-[11px] text-secondary">
          * Action buttons demonstrate local client-side retention workflow simulation only; no external SMS, email, or telecom API dispatch is triggered.
        </div>
      </div>
    </div>
  );
};
