import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { api, type CustomerRecord, type CustomerDetailResponse } from '../services/api';
import { LoadingSkeleton, ErrorBanner, EmptyState } from '../components/Feedback';

export const CustomerManagement: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialSearch = searchParams.get('search') || '';

  const [customers, setCustomers] = useState<CustomerRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [searchTerm, setSearchTerm] = useState(initialSearch);
  const [riskFilter, setRiskFilter] = useState<string>('');
  const [contractFilter, setContractFilter] = useState<string>('');
  const [activeTab, setActiveTab] = useState<'all' | 'postpaid' | 'prepaid' | 'atrisk'>('all');
  const [sortBy, setSortBy] = useState<string>('Churn_Probability');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');
  const [selectedCustomer, setSelectedCustomer] = useState<CustomerDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isDetailOpen, setIsDetailOpen] = useState(false);

  useEffect(() => {
    if (initialSearch) {
      setSearchTerm(initialSearch);
    }
  }, [initialSearch]);

  const fetchCustomers = async () => {
    setLoading(true);
    setError(null);
    try {
      let contractParam: string | undefined = contractFilter || undefined;
      if (activeTab === 'postpaid') contractParam = 'One Year';
      if (activeTab === 'prepaid') contractParam = 'Month-to-Month';

      let riskParam: string | undefined = riskFilter || undefined;
      if (activeTab === 'atrisk') riskParam = 'High Risk';

      const res = await api.listCustomers({
        page,
        page_size: pageSize,
        risk_category: riskParam,
        contract: contractParam,
        search: searchTerm.trim() || undefined,
        sort_by: sortBy,
        sort_order: sortOrder,
      });

      setCustomers(res.items || []);
      setTotal(res.total_items || 0);
      setTotalPages(res.total_pages || 1);
    } catch (err: any) {
      setError(err.message || 'Failed to fetch customer directory.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCustomers();
  }, [page, pageSize, riskFilter, contractFilter, activeTab, sortBy, sortOrder]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    if (searchTerm.trim()) {
      setSearchParams({ search: searchTerm.trim() });
    } else {
      setSearchParams({});
    }
    fetchCustomers();
  };

  const handleReset = () => {
    setSearchTerm('');
    setRiskFilter('');
    setContractFilter('');
    setActiveTab('all');
    setSortBy('Churn_Probability');
    setSortOrder('desc');
    setSearchParams({});
    setPage(1);
  };

  const handleOpenDetail = async (customerId: string) => {
    setDetailLoading(true);
    setIsDetailOpen(true);
    try {
      const fullCust = await api.getCustomerDetail(customerId);
      setSelectedCustomer(fullCust);
    } catch (err: any) {
      console.error('Failed to get customer detail', err);
    } finally {
      setDetailLoading(false);
    }
  };

  return (
    <div className="flex flex-col gap-6 w-full">
      {/* Title Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-headline-lg text-headline-lg font-bold text-on-surface tracking-tight">
            Customer Directory &amp; Account Management
          </h1>
          <p className="font-body-md text-secondary mt-0.5">
            Paginated subscriber directory with server-side search and telemetry inspection.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="font-label-sm text-secondary">
            Showing <strong className="text-on-surface">{customers.length}</strong> of{' '}
            <strong className="text-on-surface">{total.toLocaleString('en-IN')}</strong> matched records
          </span>
        </div>
      </div>

      {/* Filter & Segment Ribbon */}
      <div className="bg-surface-container-lowest border border-surface-variant rounded-lg">
        {/* Quick Tabs */}
        <div className="flex items-center overflow-x-auto border-b border-surface-variant px-space-md gap-space-sm">
          <button
            onClick={() => {
              setActiveTab('all');
              setPage(1);
            }}
            className={`py-space-md px-space-sm font-label-md text-label-md transition-colors whitespace-nowrap ${
              activeTab === 'all'
                ? 'font-semibold text-primary border-b-2 border-primary'
                : 'text-secondary hover:text-on-surface border-b-2 border-transparent'
            }`}
          >
            All Subscribers
          </button>
          <button
            onClick={() => {
              setActiveTab('atrisk');
              setPage(1);
            }}
            className={`py-space-md px-space-sm font-label-md text-label-md transition-colors whitespace-nowrap flex items-center gap-1.5 ${
              activeTab === 'atrisk'
                ? 'font-semibold text-primary border-b-2 border-primary'
                : 'text-secondary hover:text-on-surface border-b-2 border-transparent'
            }`}
          >
            <span className="w-1.5 h-1.5 rounded-full bg-primary" />
            High Risk Watchlist
          </button>
          <button
            onClick={() => {
              setActiveTab('prepaid');
              setPage(1);
            }}
            className={`py-space-md px-space-sm font-label-md text-label-md transition-colors whitespace-nowrap ${
              activeTab === 'prepaid'
                ? 'font-semibold text-primary border-b-2 border-primary'
                : 'text-secondary hover:text-on-surface border-b-2 border-transparent'
            }`}
          >
            Month-to-Month Contracts
          </button>
          <button
            onClick={() => {
              setActiveTab('postpaid');
              setPage(1);
            }}
            className={`py-space-md px-space-sm font-label-md text-label-md transition-colors whitespace-nowrap ${
              activeTab === 'postpaid'
                ? 'font-semibold text-primary border-b-2 border-primary'
                : 'text-secondary hover:text-on-surface border-b-2 border-transparent'
            }`}
          >
            One Year Contracts
          </button>
        </div>

        {/* Secondary Filter Controls Row */}
        <div className="p-space-md flex flex-wrap items-center justify-between gap-space-md">
          {/* Search Input */}
          <form onSubmit={handleSearchSubmit} className="relative flex-1 min-w-[280px] max-w-xl">
            <span className="material-symbols-outlined text-[18px] text-secondary absolute left-3 top-1/2 -translate-y-1/2">
              search
            </span>
            <input
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full h-9 pl-9 pr-8 rounded-lg bg-surface-container-lowest border border-surface-variant font-body-md text-body-md text-on-surface placeholder:text-secondary focus:outline-none focus:border-primary text-[13px]"
              placeholder="Search by Customer ID (e.g., 7590-VHVEG)..."
              type="text"
            />
          </form>

          {/* Filter Dropdowns */}
          <div className="flex flex-wrap items-center gap-space-sm">
            {/* Risk Tier Filter */}
            <div className="flex items-center gap-1.5">
              <span className="text-[12px] text-secondary">Risk:</span>
              <select
                value={riskFilter}
                onChange={(e) => {
                  setRiskFilter(e.target.value);
                  setPage(1);
                }}
                className="h-9 px-2 rounded-lg bg-surface-container-lowest border border-surface-variant text-[12px] font-medium text-on-surface focus:outline-none focus:border-primary"
              >
                <option value="">All Tiers</option>
                <option value="High Risk">High Risk (≥ 0.60)</option>
                <option value="Medium Risk">Medium Risk (0.30 - 0.59)</option>
                <option value="Low Risk">Low Risk (&lt; 0.30)</option>
              </select>
            </div>

            {/* Contract Filter */}
            <div className="flex items-center gap-1.5">
              <span className="text-[12px] text-secondary">Contract:</span>
              <select
                value={contractFilter}
                onChange={(e) => {
                  setContractFilter(e.target.value);
                  setPage(1);
                }}
                className="h-9 px-2 rounded-lg bg-surface-container-lowest border border-surface-variant text-[12px] font-medium text-on-surface focus:outline-none focus:border-primary"
              >
                <option value="">All Contracts</option>
                <option value="Month-to-Month">Month-to-Month</option>
                <option value="One Year">One Year</option>
                <option value="Two Year">Two Year</option>
              </select>
            </div>

            {/* Sort Dropdown */}
            <div className="flex items-center gap-1.5">
              <span className="text-[12px] text-secondary">Sort:</span>
              <select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value)}
                className="h-9 px-2 rounded-lg bg-surface-container-lowest border border-surface-variant text-[12px] font-medium text-on-surface focus:outline-none focus:border-primary"
              >
                <option value="Churn_Probability">Churn Risk (Highest)</option>
                <option value="MonthlyCharge">Monthly Charge</option>
                <option value="TenureinMonths">Tenure in Months</option>
                <option value="Age">Age</option>
                <option value="CustomerID">Customer ID</option>
              </select>
            </div>

            <button
              onClick={handleReset}
              className="text-primary hover:underline font-label-sm text-[12px] font-semibold ml-2"
              type="button"
            >
              Reset Filters
            </button>
          </div>
        </div>
      </div>

      {error && (
        <ErrorBanner
          title="Failed to Load Customers"
          message={error}
          onRetry={fetchCustomers}
        />
      )}

      {/* Main Customers Table */}
      <div className="bg-surface-container-lowest border border-surface-variant rounded-lg overflow-hidden flex flex-col">
        <div className="overflow-x-auto">
          {loading ? (
            <div className="p-4">
              <LoadingSkeleton rows={8} height="h-10" />
            </div>
          ) : customers.length === 0 ? (
            <EmptyState
              icon="search_off"
              title="No Matching Customers Found"
              description="No subscriber records match your current search and filter combination."
              actionText="Reset All Filters"
              onAction={handleReset}
            />
          ) : (
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-surface-container-low border-b border-surface-variant text-[11px] uppercase text-secondary">
                  <th className="px-4 py-2.5 font-semibold">Customer ID</th>
                  <th className="px-4 py-2.5 font-semibold">Age / Gender</th>
                  <th className="px-4 py-2.5 font-semibold">Contract</th>
                  <th className="px-4 py-2.5 font-semibold">Internet Tech</th>
                  <th className="px-4 py-2.5 font-semibold">Tenure</th>
                  <th className="px-4 py-2.5 font-semibold">Monthly Charge</th>
                  <th className="px-4 py-2.5 font-semibold">Churn Probability</th>
                  <th className="px-4 py-2.5 font-semibold">Risk Tier</th>
                  <th className="px-4 py-2.5 font-semibold text-right">Action</th>
                </tr>
              </thead>
              <tbody>
                {customers.map((cust) => {
                  const prob = (cust.churn_probability * 100).toFixed(1);
                  const tier = cust.risk_category;

                  return (
                    <tr
                      key={cust.customer_id}
                      className="h-12 border-b border-surface-variant hover:bg-surface-container-low transition-colors"
                    >
                      <td className="px-4 font-semibold text-on-surface tabular-nums">
                        <button
                          onClick={() => handleOpenDetail(cust.customer_id)}
                          className="text-primary hover:underline text-left font-bold"
                        >
                          {cust.customer_id}
                        </button>
                      </td>
                      <td className="px-4 text-secondary text-[12px]">
                        {cust.age} yrs • {cust.gender}
                      </td>
                      <td className="px-4 text-on-surface text-[13px]">{cust.contract}</td>
                      <td className="px-4 text-secondary text-[13px]">{cust.internet_type}</td>
                      <td className="px-4 text-on-surface tabular-nums text-[13px]">{cust.tenure_months} mos</td>
                      <td className="px-4 font-semibold text-on-surface tabular-nums">
                        ₹{cust.monthly_charge.toFixed(2)}
                      </td>
                      <td className="px-4 tabular-nums">
                        <span className="font-semibold text-on-surface">{prob}%</span>
                      </td>
                      <td className="px-4">
                        <span
                          className={`inline-flex items-center px-2 py-0.5 rounded text-[11px] font-semibold ${
                            tier === 'High Risk'
                              ? 'bg-red-50 text-primary border border-red-200'
                              : tier === 'Medium Risk'
                              ? 'bg-amber-50 text-amber-700 border border-amber-200'
                              : 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                          }`}
                        >
                          {tier}
                        </span>
                      </td>
                      <td className="px-4 text-right">
                        <button
                          onClick={() => handleOpenDetail(cust.customer_id)}
                          className="h-7 px-2.5 rounded border border-surface-variant text-[12px] font-medium text-on-surface hover:bg-surface-container-low transition-colors inline-flex items-center gap-1"
                        >
                          <span className="material-symbols-outlined text-[14px] text-secondary">visibility</span>
                          Profile
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>

        {/* Pagination Bar */}
        <div className="px-space-lg py-3 bg-surface-container-low border-t border-surface-variant flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2 text-[12px] text-secondary">
            <span>Rows per page:</span>
            <select
              value={pageSize}
              onChange={(e) => {
                setPageSize(Number(e.target.value));
                setPage(1);
              }}
              className="h-7 px-2 rounded bg-surface-container-lowest border border-surface-variant text-on-surface font-medium text-[12px]"
            >
              <option value={10}>10</option>
              <option value={20}>20</option>
              <option value={50}>50</option>
            </select>
            <span>
              Page <strong className="text-on-surface">{page}</strong> of{' '}
              <strong className="text-on-surface">{totalPages}</strong>
            </span>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page <= 1}
              className="h-8 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-[12px] font-medium text-on-surface disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-container-low"
            >
              Previous
            </button>
            <button
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              disabled={page >= totalPages}
              className="h-8 px-3 rounded-lg border border-surface-variant bg-surface-container-lowest text-[12px] font-medium text-on-surface disabled:opacity-40 disabled:cursor-not-allowed hover:bg-surface-container-low"
            >
              Next
            </button>
          </div>
        </div>
      </div>

      {/* Customer Detail Modal (100% Live from /api/v1/customers/{id}) */}
      {isDetailOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-surface-container-lowest border border-surface-variant rounded-xl max-w-2xl w-full max-h-[90vh] overflow-y-auto shadow-2xl flex flex-col">
            {detailLoading || !selectedCustomer ? (
              <div className="p-8">
                <LoadingSkeleton rows={6} height="h-8" />
              </div>
            ) : (
              <>
                {/* Header */}
                <div className="px-6 py-4 border-b border-surface-variant flex items-center justify-between sticky top-0 bg-surface-container-lowest z-10">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-lg bg-primary/10 flex items-center justify-center text-primary">
                      <span className="material-symbols-outlined text-[24px]">account_circle</span>
                    </div>
                    <div>
                      <h3 className="font-headline-sm font-bold text-on-surface">
                        Subscriber Profile: {selectedCustomer.customer_id}
                      </h3>
                      <div className="flex items-center gap-2 text-[12px] text-secondary">
                        <span>Dataset Split: <strong className="text-on-surface uppercase">{selectedCustomer.data_split}</strong></span>
                        <span>•</span>
                        <span>Ground Truth Churn: <strong>{selectedCustomer.prediction.actual_churn === 1 ? 'Yes' : 'No'}</strong></span>
                      </div>
                    </div>
                  </div>
                  <button
                    onClick={() => setIsDetailOpen(false)}
                    className="w-8 h-8 rounded-lg hover:bg-surface-container-low flex items-center justify-center text-secondary"
                  >
                    <span className="material-symbols-outlined text-[20px]">close</span>
                  </button>
                </div>

                {/* Body */}
                <div className="p-6 flex flex-col gap-5">
                  {/* Risk Banner */}
                  <div
                    className={`p-4 rounded-lg border flex items-center justify-between ${
                      selectedCustomer.prediction.risk_category === 'High Risk'
                        ? 'bg-red-50/70 border-red-200 text-red-900'
                        : selectedCustomer.prediction.risk_category === 'Medium Risk'
                        ? 'bg-amber-50/70 border-amber-200 text-amber-900'
                        : 'bg-emerald-50/70 border-emerald-200 text-emerald-900'
                    }`}
                  >
                    <div>
                      <span className="text-[11px] uppercase tracking-wider font-bold block">
                        Predicted Churn Probability
                      </span>
                      <div className="text-2xl font-bold">
                        {(selectedCustomer.prediction.churn_probability * 100).toFixed(1)}%{' '}
                        <span className="text-sm font-semibold">({selectedCustomer.prediction.risk_category})</span>
                      </div>
                    </div>
                    <div className="text-right">
                      <span className="text-[11px] block font-semibold text-secondary">Model Decision</span>
                      <span className="font-bold text-[14px]">
                        {selectedCustomer.prediction.predicted_churn === 1 ? 'Predicted Churn' : 'Predicted Retain'}
                      </span>
                    </div>
                  </div>

                  {/* TreeSHAP Feature Explainability */}
                  {selectedCustomer.prediction.feature_contributions && selectedCustomer.prediction.feature_contributions.length > 0 && (
                    <div className="p-4 rounded-lg bg-surface-container-low border border-surface-variant flex flex-col gap-2.5">
                      <div className="flex items-center justify-between">
                        <div>
                          <span className="text-[11px] font-bold uppercase text-secondary block">
                            Key Risk Drivers &amp; Feature Explainability (TreeSHAP)
                          </span>
                          <span className="text-[11px] text-secondary">
                            Aggregated feature contributions in model log-odds space
                          </span>
                        </div>
                        <span className="text-[10px] px-2 py-0.5 rounded font-semibold uppercase bg-surface-container-highest/60 text-secondary">
                          Log-Odds Scale
                        </span>
                      </div>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        {selectedCustomer.prediction.feature_contributions.map((fc, i) => (
                          <div
                            key={i}
                            className={`p-2.5 rounded border flex items-center justify-between text-[12px] gap-2 ${
                              fc.impact === 'Increases Churn'
                                ? 'bg-red-50/60 dark:bg-red-950/20 border-red-200 dark:border-red-900/40 text-red-900 dark:text-red-300'
                                : fc.impact === 'Reduces Churn'
                                ? 'bg-emerald-50/60 dark:bg-emerald-950/20 border-emerald-200 dark:border-emerald-900/40 text-emerald-900 dark:text-emerald-300'
                                : 'bg-slate-50/60 dark:bg-slate-950/20 border-slate-200 dark:border-slate-800 text-slate-800 dark:text-slate-300'
                            }`}
                          >
                            <div className="flex flex-col min-w-0 pr-1">
                              <span className="font-semibold truncate max-w-[170px]" title={fc.feature}>
                                {fc.feature}
                              </span>
                              <span className="text-[10px] opacity-80 truncate">
                                Value: <strong>{fc.feature_value !== undefined && fc.feature_value !== null ? String(fc.feature_value) : '—'}</strong>
                              </span>
                            </div>
                            <div className="flex items-center gap-1.5 shrink-0">
                              <span className="font-mono font-bold text-[11px]">
                                {fc.contribution > 0 ? `+${fc.contribution.toFixed(3)}` : fc.contribution.toFixed(3)}
                              </span>
                              <span className="text-[10px] px-1.5 py-0.5 rounded font-semibold uppercase bg-surface-container-lowest">
                                {fc.impact === 'Increases Churn' ? 'Risk ↑' : fc.impact === 'Reduces Churn' ? 'Retain ↓' : 'Neutral •'}
                              </span>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Retention Recommendations */}
                  <div className="p-3.5 rounded-lg bg-surface-container-low border border-surface-variant flex flex-col gap-1.5">
                    <span className="text-[11px] font-bold uppercase text-secondary">
                      Prescriptive Recommendations ({selectedCustomer.prediction.retention_recommendations.length})
                    </span>
                    <ul className="list-disc list-inside text-[13px] text-on-surface font-medium space-y-1">
                      {selectedCustomer.prediction.retention_recommendations.map((rec, i) => (
                        <li key={i}>{rec}</li>
                      ))}
                    </ul>
                  </div>

                  {/* Raw Profile Attributes from Database */}
                  <div>
                    <h4 className="text-[12px] font-bold text-secondary uppercase tracking-wider mb-2">
                      Full Account Telemetry (Database Record)
                    </h4>
                    <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 text-[12px]">
                      {Object.entries(selectedCustomer.profile)
                        .filter(([k]) => k !== 'CustomerID' && k !== 'Churn_Probability' && k !== 'Retention_Recommendation')
                        .slice(0, 15)
                        .map(([key, val]) => (
                          <div key={key} className="p-2 rounded bg-surface-container-low truncate">
                            <span className="text-secondary block text-[10px] uppercase font-semibold truncate" title={key}>
                              {key}
                            </span>
                            <span className="font-bold text-on-surface" title={String(val)}>
                              {val === null || val === undefined || val === '' ? 'None' : String(val)}
                            </span>
                          </div>
                        ))}
                    </div>
                  </div>
                </div>

                {/* Footer */}
                <div className="px-6 py-3 border-t border-surface-variant flex justify-end bg-surface-container-low">
                  <button
                    onClick={() => setIsDetailOpen(false)}
                    className="h-9 px-4 rounded-lg border border-surface-variant bg-surface-container-lowest text-[13px] font-semibold text-on-surface hover:bg-surface-container"
                  >
                    Close
                  </button>
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
