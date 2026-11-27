import React, { useState, useEffect } from 'react';
import { api, type CustomerRecord, type RecommendationsSummary } from '../services/api';
import { CardSkeleton, LoadingSkeleton, ErrorBanner, EmptyState } from '../components/Feedback';

export const RetentionRecommendations: React.FC = () => {
  const [recommendationsData, setRecommendationsData] = useState<RecommendationsSummary | null>(null);
  const [recommendationsQueue, setRecommendationsQueue] = useState<CustomerRecord[]>([]);
  const [dispatchedMap, setDispatchedMap] = useState<Record<string, boolean>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [recsRes, custRes] = await Promise.all([
        api.getRecommendationsSummary(),
        api.listCustomers({
          risk_category: 'High Risk',
          page_size: 8,
          sort_by: 'Churn_Probability',
          sort_order: 'desc',
        }),
      ]);
      setRecommendationsData(recsRes);
      setRecommendationsQueue(custRes.items || []);
    } catch (err: any) {
      setError(err.message || 'Failed to load retention recommendations from backend.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleAction = (customerId: string) => {
    setDispatchedMap((prev) => ({ ...prev, [customerId]: true }));
  };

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

  if (error || !recommendationsData) {
    return (
      <div className="flex flex-col gap-6 w-full">
        <ErrorBanner
          title="Retention Recommendations Unavailable"
          message={error || 'Unable to retrieve playbooks from /api/v1/dashboard/recommendations.'}
          onRetry={loadData}
        />
      </div>
    );
  }

  const totalTargeted = recommendationsData.total_targeted_customers;
  const highRiskTargeted = recommendationsData.high_risk_customers;
  const mediumRiskTargeted = recommendationsData.medium_risk_customers;
  const monthlyRevenueSaved = (recommendationsData.monthly_revenue_addressed / 1000).toFixed(1);

  return (
    <div className="flex flex-col gap-6 w-full">
      {/* Title Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-headline-lg text-headline-lg font-bold text-on-surface tracking-tight">
            Prescriptive Retention &amp; Intervention Playbooks
          </h1>
          <p className="font-body-md text-secondary mt-0.5">
            Model-prescribed retention strategies mapped to {totalTargeted.toLocaleString('en-IN')} at-risk customer profiles.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded bg-emerald-50 text-emerald-800 text-[12px] font-semibold border border-emerald-200">
            <span className="w-2 h-2 rounded-full bg-emerald-600 animate-pulse" />
            Active Strategy Engine
          </span>
        </div>
      </div>

      {/* Top Summary KPI Row (4 Cards) */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-5">
        {/* KPI 1: Targeted At-Risk Accounts */}
        <div className="p-space-lg rounded-lg bg-surface-container-lowest border border-surface-variant flex flex-col justify-between">
          <div className="flex items-start justify-between">
            <div>
              <span className="font-label-sm text-label-sm text-secondary uppercase tracking-wider">
                Total At-Risk Accounts
              </span>
              <div className="mt-1 flex items-baseline gap-2">
                <span className="font-metric-xl text-metric-xl text-on-surface tracking-tight font-bold">
                  {totalTargeted.toLocaleString('en-IN')}
                </span>
              </div>
            </div>
            <div className="w-9 h-9 rounded bg-surface-container-low border border-surface-variant flex items-center justify-center text-on-surface">
              <span className="material-symbols-outlined text-[20px]">play_circle</span>
            </div>
          </div>
          <div className="mt-space-md pt-space-sm border-t border-surface-variant flex items-center justify-between text-body-sm font-body-sm text-secondary">
            <span>High: <strong className="text-primary">{highRiskTargeted}</strong></span>
            <span>Medium: <strong className="text-amber-700">{mediumRiskTargeted}</strong></span>
          </div>
        </div>

        {/* KPI 2: Combined At-Risk Exposure (High + Med) */}
        <div className="p-space-lg rounded-lg bg-surface-container-lowest border border-surface-variant flex flex-col justify-between">
          <div className="flex items-start justify-between">
            <div>
              <span className="font-label-sm text-label-sm text-secondary uppercase tracking-wider">
                Combined At-Risk Exposure (High + Med)
              </span>
              <div className="mt-1 flex items-baseline gap-2">
                <span className="font-metric-xl text-metric-xl text-primary tracking-tight font-bold">
                  ₹{monthlyRevenueSaved}K /mo
                </span>
              </div>
            </div>
            <div className="w-9 h-9 rounded bg-primary/10 border border-primary/20 flex items-center justify-center text-primary">
              <span className="material-symbols-outlined text-[20px]">currency_rupee</span>
            </div>
          </div>
          <div className="mt-space-md pt-space-sm border-t border-surface-variant text-[12px] text-secondary">
            Total monthly charges across {totalTargeted.toLocaleString('en-IN')} targeted accounts (High: ₹160.4K + Med: ₹61.2K)
          </div>
        </div>

        {/* KPI 3: Top Playbook Volume */}
        <div className="p-space-lg rounded-lg bg-surface-container-lowest border border-surface-variant flex flex-col justify-between">
          <div className="flex items-start justify-between">
            <div>
              <span className="font-label-sm text-label-sm text-secondary uppercase tracking-wider">
                Top Prescribed Strategy
              </span>
              <div className="mt-1 flex items-baseline gap-2">
                <span className="font-metric-xl text-metric-xl text-on-surface tracking-tight font-bold truncate max-w-[200px]" title={recommendationsData.playbooks[0]?.playbook}>
                  {recommendationsData.playbooks[0]?.target_customers.toLocaleString('en-IN') || 0}
                </span>
              </div>
            </div>
            <div className="w-9 h-9 rounded bg-surface-container-low border border-surface-variant flex items-center justify-center text-on-surface">
              <span className="material-symbols-outlined text-[20px]">assignment</span>
            </div>
          </div>
          <div className="mt-space-md pt-space-sm border-t border-surface-variant text-[12px] text-secondary truncate">
            {recommendationsData.playbooks[0]?.playbook || 'None'}
          </div>
        </div>

        {/* KPI 4: Total Playbook Varieties */}
        <div className="p-space-lg rounded-lg bg-surface-container-lowest border border-surface-variant flex flex-col justify-between">
          <div className="flex items-start justify-between">
            <div>
              <span className="font-label-sm text-label-sm text-secondary uppercase tracking-wider">
                Active Playbook Rules
              </span>
              <div className="mt-1 flex items-baseline gap-2">
                <span className="font-metric-xl text-metric-xl text-on-surface tracking-tight font-bold">
                  {recommendationsData.playbooks.length} Rules
                </span>
              </div>
            </div>
            <div className="w-9 h-9 rounded bg-surface-container-low border border-surface-variant flex items-center justify-center text-on-surface">
              <span className="material-symbols-outlined text-[20px]">rule</span>
            </div>
          </div>
          <div className="mt-space-md pt-space-sm border-t border-surface-variant text-[12px] text-secondary">
            Generated from XGBoost decision path rules
          </div>
        </div>
      </div>

      {/* Middle Section: Active Playbooks Ranked by Volume */}
      <div className="rounded-lg bg-surface-container-lowest border border-surface-variant overflow-hidden flex flex-col">
        <div className="px-space-lg py-space-md border-b border-surface-variant flex items-center justify-between">
          <div>
            <h2 className="font-headline-sm text-headline-sm text-on-surface font-semibold">
              Prescriptive Retention Playbooks (Backend Rule Engine)
            </h2>
            <p className="text-[12px] text-secondary">
              Ranked by targeted subscriber volume across high &amp; medium risk accounts
            </p>
          </div>
          <span className="text-[12px] font-semibold text-secondary">
            {recommendationsData.playbooks.length} Active Types
          </span>
        </div>

        <div className="p-4 grid grid-cols-1 md:grid-cols-2 gap-4">
          {recommendationsData.playbooks.map((pb, idx) => {
            const pct = Math.round((pb.target_customers / totalTargeted) * 100);

            return (
              <div
                key={pb.playbook}
                className="p-4 rounded-lg border border-surface-variant bg-surface-container-low flex flex-col justify-between gap-3"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-start gap-2.5">
                    <span className="font-mono text-primary font-bold text-[14px] mt-0.5">
                      #{idx + 1}
                    </span>
                    <div>
                      <h3 className="font-bold text-[14px] text-on-surface">{pb.playbook}</h3>
                      <p className="text-[12px] text-secondary mt-0.5">
                        Targeted: <strong className="text-on-surface">{pb.target_customers.toLocaleString('en-IN')}</strong> accounts ({pct}% of at-risk cohort)
                      </p>
                    </div>
                  </div>
                  <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-50 text-emerald-800 border border-emerald-200 shrink-0">
                    Active
                  </span>
                </div>

                <div className="w-full h-2 rounded-full bg-surface-container overflow-hidden">
                  <div
                    className="h-full bg-primary rounded-full transition-all duration-300"
                    style={{ width: `${Math.min(100, pct * 1.5)}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Real-Time Dispatch Queue */}
      <div className="bg-surface-container-lowest border border-surface-variant rounded-lg overflow-hidden flex flex-col">
        <div className="p-4 border-b border-surface-variant flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="font-headline-sm text-headline-sm text-on-surface font-semibold">
              Live Targeted Retention Queue
            </h2>
            <p className="text-[12px] text-secondary">
              High-priority accounts pending prescriptive campaign dispatch
            </p>
          </div>
          <span className="text-[12px] text-secondary">Direct feed from customer prediction engine</span>
        </div>

        <div className="overflow-x-auto">
          {recommendationsQueue.length === 0 ? (
            <EmptyState
              title="No Accounts in Queue"
              description="No customers are currently pending retention dispatch."
            />
          ) : (
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-surface-container-low border-b border-surface-variant text-[11px] uppercase text-secondary">
                  <th className="py-2.5 px-4 font-semibold">Subscriber ID</th>
                  <th className="py-2.5 px-4 font-semibold">Contract</th>
                  <th className="py-2.5 px-4 font-semibold">Internet</th>
                  <th className="py-2.5 px-4 font-semibold">Risk Score</th>
                  <th className="py-2.5 px-4 font-semibold">Prescribed Retention Action</th>
                  <th className="py-2.5 px-4 font-semibold text-right">Retention Action (Simulated)</th>
                </tr>
              </thead>
              <tbody>
                {recommendationsQueue.map((cust) => {
                  const isDone = dispatchedMap[cust.customer_id];
                  const primaryRec = cust.retention_recommendations?.[0] || 'Offer annual contract incentive';

                  return (
                    <tr key={cust.customer_id} className="h-12 border-b border-surface-variant hover:bg-surface-container-low">
                      <td className="px-4 font-semibold text-on-surface tabular-nums">{cust.customer_id}</td>
                      <td className="px-4 text-secondary text-[13px]">{cust.contract}</td>
                      <td className="px-4 text-secondary text-[13px]">{cust.internet_type}</td>
                      <td className="px-4">
                        <span className="px-2 py-0.5 rounded bg-primary-fixed text-primary font-bold text-[11px] tabular-nums">
                          {(cust.churn_probability * 100).toFixed(1)}%
                        </span>
                      </td>
                      <td className="px-4 font-medium text-on-surface text-[12px] max-w-sm truncate" title={primaryRec}>
                        {primaryRec}
                      </td>
                      <td className="px-4 text-right">
                        {isDone ? (
                          <span
                            className="px-2.5 py-1 rounded bg-emerald-50 dark:bg-emerald-950/30 text-emerald-800 dark:text-emerald-400 border border-emerald-200 dark:border-emerald-800 text-[11px] font-bold inline-flex items-center gap-1"
                            title="In-memory client demonstration; no external telecom dispatch occurred."
                          >
                            <span className="material-symbols-outlined text-[14px]">check</span>
                            Simulated (In-Memory)
                          </span>
                        ) : (
                          <button
                            onClick={() => handleAction(cust.customer_id)}
                            className="h-7 px-3 rounded bg-primary hover:bg-[#a00010] text-on-primary text-[11px] font-semibold transition-colors"
                            title="Simulate dispatching this retention offer locally"
                          >
                            Simulate Incentive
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
        <div className="px-4 py-2.5 bg-surface-container-low border-t border-surface-variant text-[11px] text-secondary">
          * Action buttons demonstrate local client-side retention workflow simulation only; no external SMS, email, or telecom API dispatch is triggered.
        </div>
      </div>
    </div>
  );
};
