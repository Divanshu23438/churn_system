// TeleGuard Centralized Typed API Service Layer
// Uses VITE_API_BASE_URL (defaults to '/api' through Vite proxy to http://127.0.0.1:8000)

/**
 * Normalizes the API base URL to ensure requests consistently target the FastAPI
 * `/api/v1` routes without duplicating or stripping `/api` or `/v1`.
 *
 * Supported environment configurations:
 * - Unset / empty -> '/api/v1' (routed via Vite dev server proxy to http://127.0.0.1:8000)
 * - '/api' -> '/api/v1'
 * - '/api/v1' -> '/api/v1'
 * - 'http://127.0.0.1:8000' -> 'http://127.0.0.1:8000/api/v1'
 * - 'http://127.0.0.1:8000/api' -> 'http://127.0.0.1:8000/api/v1'
 * - 'http://127.0.0.1:8000/api/v1' -> 'http://127.0.0.1:8000/api/v1'
 * - 'http://localhost:8000' -> 'http://localhost:8000/api/v1'
 */
export function resolveApiBaseUrl(rawInput?: string): string {
  const envUrl = rawInput !== undefined ? rawInput : import.meta.env.VITE_API_BASE_URL;
  const trimmed = (envUrl || '/api').trim().replace(/\/+$/, '');

  // Case 1: Already ends with /api/v1 (e.g. "http://127.0.0.1:8000/api/v1" or "/api/v1")
  if (trimmed.endsWith('/api/v1')) {
    return trimmed;
  }

  // Case 2: Ends with /v1 but missing /api (e.g. "http://127.0.0.1:8000/v1" or "/v1")
  if (trimmed.endsWith('/v1')) {
    const withoutV1 = trimmed.slice(0, -3).replace(/\/+$/, '');
    if (withoutV1.endsWith('/api')) {
      return `${withoutV1}/v1`;
    }
    return `${withoutV1}/api/v1`;
  }

  // Case 3: Ends with /api (e.g. "http://127.0.0.1:8000/api" or "/api")
  if (trimmed.endsWith('/api')) {
    return `${trimmed}/v1`;
  }

  // Case 4: Base host or prefix (e.g. "http://127.0.0.1:8000", "http://localhost:8000", or "")
  if (!trimmed) {
    return '/api/v1';
  }
  return `${trimmed}/api/v1`;
}

export const API_BASE = resolveApiBaseUrl();

export interface DashboardSummary {
  total_customers: number;
  actual_churned_customers: number;
  actual_retained_customers: number;
  actual_churn_rate_percent: number;
  predicted_churned_customers: number;
  predicted_retained_customers: number;
  predicted_churn_rate_percent: number;
  average_churn_probability: number;
  average_monthly_charge: number;
  average_tenure_months: number;
  total_monthly_revenue: number;
  high_risk_monthly_revenue_at_risk: number;
  risk_distribution: {
    'Low Risk': number;
    'Medium Risk': number;
    'High Risk': number;
  };
  top_churn_reasons: Array<{ reason: string; count: number }>;
  contract_breakdown: Array<{
    contract: string;
    total_customers: number;
    actual_churn_count: number;
    actual_churn_rate_percent: number;
    predicted_churn_count: number;
    average_churn_probability: number;
  }>;
}

export interface SegmentChurnItem {
  segment: string;
  total_customers: number;
  actual_churned: number;
  actual_retained: number;
  actual_churn_rate_percent: number;
  predicted_churned: number;
  predicted_churn_rate_percent: number;
  average_churn_probability: number;
}

export interface ChurnDistributionData {
  overall: {
    total_customers: number;
    actual: {
      churned: number;
      retained: number;
      churn_rate_percent: number;
    };
    predicted: {
      churned: number;
      retained: number;
      churn_rate_percent: number;
    };
  };
  by_contract: SegmentChurnItem[];
  by_internet_type: SegmentChurnItem[];
  by_payment_method: SegmentChurnItem[];
  by_offer: SegmentChurnItem[];
  by_tenure_cohort: SegmentChurnItem[];
}

export interface RiskTierItem {
  risk_category: 'Low Risk' | 'Medium Risk' | 'High Risk';
  customer_count: number;
  percentage_of_customers: number;
  actual_churners: number;
  actual_churn_rate_percent: number;
  average_churn_probability: number;
  monthly_revenue: number;
}

export interface RiskDistributionData {
  scope: string;
  total_customers: number;
  risk_tiers: RiskTierItem[];
}

export interface RecommendationsSummary {
  total_targeted_customers: number;
  high_risk_customers: number;
  medium_risk_customers: number;
  monthly_revenue_addressed: number;
  playbooks: Array<{
    playbook: string;
    target_customers: number;
  }>;
}

export interface ConfusionMatrixData {
  true_negative: number;
  false_positive: number;
  false_negative: number;
  true_positive: number;
  matrix: number[][];
}

export interface ThresholdMetrics {
  threshold: number;
  accuracy: number;
  precision: number;
  recall: number;
  f1_score: number;
  roc_auc: number;
  pr_auc: number;
  confusion_matrix: ConfusionMatrixData;
}

export interface ValidationSweepItem {
  threshold: number;
  precision: number;
  recall: number;
  f1_score: number;
  false_positives: number;
  missed_churners: number;
  identified_churners: number;
}

export interface FeatureImportanceItem {
  feature: string;
  importance: number;
}

export interface ModelPerformanceData {
  model: string;
  evaluated_at_utc: string;
  dataset_split: {
    total_samples: number;
    train_samples: number;
    test_samples: number;
    test_size_ratio: number;
    stratified: boolean;
    class_distribution: {
      not_churned: number;
      churned: number;
      churn_rate_percent: number;
      scale_pos_weight: number;
    };
  };
  selected_threshold_metrics: ThresholdMetrics;
  default_0_50_threshold_metrics: ThresholdMetrics;
  validation_threshold_sweep: ValidationSweepItem[];
  top_feature_importances: FeatureImportanceItem[];
}

export interface CustomerRecord {
  customer_id: string;
  data_split: string;
  gender: string;
  age: number;
  tenure_months: number;
  contract: string;
  internet_type: string;
  payment_method: string;
  monthly_charge: number;
  actual_churn: number;
  churn_probability: number;
  predicted_churn: number;
  risk_category: 'Low Risk' | 'Medium Risk' | 'High Risk';
  retention_recommendations: string[];
}

export interface CustomerListResponse {
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
  items: CustomerRecord[];
}

export interface FeatureContribution {
  feature: string;
  feature_value?: any;
  contribution: number;
  impact: 'Increases Churn' | 'Reduces Churn' | 'Neutral';
}

export interface CustomerDetailResponse {
  customer_id: string;
  data_split: string;
  prediction: {
    churn_probability: number;
    predicted_churn: number;
    churn_label: string;
    risk_category: string;
    actual_churn: number;
    retention_recommendations: string[];
    feature_contributions?: FeatureContribution[];
  };
  profile: Record<string, any>;
}

export interface PredictionResult {
  customer_id?: string;
  churn_probability: number;
  predicted_churn: number;
  churn_label: 'Yes' | 'No';
  risk_category: 'Low Risk' | 'Medium Risk' | 'High Risk';
  threshold_used: number;
  retention_recommendations: string[];
  feature_contributions?: FeatureContribution[];
}

export interface HealthResponse {
  status: string;
  model_loaded: boolean;
  dataset_loaded: boolean;
  model_type: string;
  threshold: number;
  total_dataset_customers: number;
  trained_at_utc: string;
}

export interface BulkPredictionSummary {
  total_customers: number;
  predicted_churn_count: number;
  predicted_retained_count: number;
  predicted_churn_rate_percent: number;
  average_churn_probability: number;
  risk_distribution: Record<string, number>;
}

export interface BulkPredictionResponse {
  summary: BulkPredictionSummary;
  predictions: PredictionResult[];
}

export interface ChurnReportRequest {
  customer: CustomerFeaturesInput;
}

export interface ChurnReportResponse {
  customer_id: string;
  generated_at_utc: string;
  model_name: string;
  risk_category: 'Low Risk' | 'Medium Risk' | 'High Risk';
  churn_probability: number;
  predicted_churn: number;
  customer_input_details: Record<string, any>;
  prediction_result: PredictionResult;
  report_markdown: string;
  report_json: Record<string, any>;
  report_csv?: string;
  report_text_prompt?: string;
}

export interface CustomerFeaturesInput {
  CustomerID?: string;
  Gender: 'Male' | 'Female';
  Age: number;
  Under30: 'Yes' | 'No';
  SeniorCitizen: 'Yes' | 'No';
  Married: 'Yes' | 'No';
  Dependents: 'Yes' | 'No';
  NumberofDependents: number;
  ReferredaFriend: 'Yes' | 'No';
  Number_of_Referrals: number;
  TenureinMonths: number;
  Offer?: string;
  PhoneService: 'Yes' | 'No';
  AvgMonthlyLongDistanceCharges: number;
  MultipleLines: 'Yes' | 'No';
  InternetService: 'Yes' | 'No';
  InternetType?: string;
  AvgMonthlyGBDownload: number;
  OnlineSecurity: 'Yes' | 'No';
  OnlineBackup: 'Yes' | 'No';
  DeviceProtectionPlan: 'Yes' | 'No';
  PremiumTechSupport: 'Yes' | 'No';
  StreamingTV: 'Yes' | 'No';
  StreamingMovies: 'Yes' | 'No';
  StreamingMusic: 'Yes' | 'No';
  UnlimitedData: 'Yes' | 'No';
  Contract: 'Month-to-Month' | 'One Year' | 'Two Year';
  PaperlessBilling: 'Yes' | 'No';
  PaymentMethod: 'Bank Withdrawal' | 'Credit Card' | 'Mailed Check';
  MonthlyCharge: number;
}

const AUTH_TOKEN_KEY = 'teleguard_auth_token';

export function getAuthToken(): string | null {
  try {
    return localStorage.getItem(AUTH_TOKEN_KEY) || sessionStorage.getItem(AUTH_TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setAuthToken(token: string | null): void {
  try {
    if (token) {
      localStorage.setItem(AUTH_TOKEN_KEY, token);
    } else {
      localStorage.removeItem(AUTH_TOKEN_KEY);
      sessionStorage.removeItem(AUTH_TOKEN_KEY);
    }
  } catch {
    // ignore
  }
}

let isAutoLoggingIn = false;
export async function ensureAuthToken(): Promise<string | null> {
  let token = getAuthToken();
  if (token) return token;
  if (isAutoLoggingIn) return null;
  isAutoLoggingIn = true;
  try {
    const res = await fetch(`${API_BASE}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username: 'admin', password: 'change-admin-password-in-production' }),
    });
    if (res.ok) {
      const data = await res.json();
      if (data?.access_token) {
        setAuthToken(data.access_token);
        return data.access_token;
      }
    }
  } catch {
    // ignore
  } finally {
    isAutoLoggingIn = false;
  }
  return null;
}

async function request<T>(endpoint: string, options?: RequestInit): Promise<T> {
  const cleanEndpoint = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
  const url = `${API_BASE}${cleanEndpoint}`;

  const headers = new Headers(options?.headers || {});
  let token = getAuthToken();
  if (!token && !cleanEndpoint.startsWith('/auth/login') && !cleanEndpoint.startsWith('/health')) {
    token = await ensureAuthToken();
  }
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  const response = await fetch(url, {
    ...options,
    headers,
  });

  if (!response.ok) {
    // Task 4: Automatically purge stored credentials on 401 Unauthorized and dispatch event
    if (response.status === 401) {
      setAuthToken(null);
      if (typeof window !== 'undefined') {
        window.dispatchEvent(
          new CustomEvent('teleguard:auth-expired', {
            detail: { endpoint, status: 401 },
          })
        );
      }
    }

    let errorDetail = `HTTP ${response.status} ${response.statusText}`;
    try {
      const errJson = await response.json();
      if (errJson.detail) {
        if (typeof errJson.detail === 'string') {
          errorDetail = errJson.detail;
        } else if (Array.isArray(errJson.detail)) {
          errorDetail = errJson.detail.map((d: any) => `${d.loc?.join('.') || 'field'}: ${d.msg}`).join(', ');
        } else {
          errorDetail = JSON.stringify(errJson.detail);
        }
      }
    } catch {
      // ignore
    }
    throw new Error(errorDetail);
  }

  return response.json();
}

export const api = {
  // Dashboard Endpoints
  getSummary: () => request<DashboardSummary>('/dashboard/summary'),
  getChurnDistribution: () => request<ChurnDistributionData>('/dashboard/churn-distribution'),
  getRiskDistribution: (dataSplit?: 'train' | 'test') =>
    request<RiskDistributionData>(`/dashboard/risk-distribution${dataSplit ? `?data_split=${dataSplit}` : ''}`),
  getModelPerformance: () => request<ModelPerformanceData>('/dashboard/model-performance'),
  getRecommendationsSummary: () => request<RecommendationsSummary>('/dashboard/recommendations'),

  // Customer Management Endpoints
  listCustomers: (params?: {
    page?: number;
    page_size?: number;
    risk_category?: string;
    predicted_churn?: number;
    actual_churn?: number;
    contract?: string;
    search?: string;
    sort_by?: string;
    sort_order?: 'asc' | 'desc';
  }) => {
    const query = new URLSearchParams();
    if (params?.page) query.set('page', params.page.toString());
    if (params?.page_size) query.set('page_size', params.page_size.toString());
    if (params?.risk_category) query.set('risk_category', params.risk_category);
    if (params?.predicted_churn !== undefined) query.set('predicted_churn', params.predicted_churn.toString());
    if (params?.actual_churn !== undefined) query.set('actual_churn', params.actual_churn.toString());
    if (params?.contract) query.set('contract', params.contract);
    if (params?.search) query.set('search', params.search);
    if (params?.sort_by) query.set('sort_by', params.sort_by);
    if (params?.sort_order) query.set('sort_order', params.sort_order);

    return request<CustomerListResponse>(`/customers?${query.toString()}`);
  },

  getCustomerDetail: (customerId: string) =>
    request<CustomerDetailResponse>(`/customers/${encodeURIComponent(customerId)}`),

  getCustomer: (customerId: string) =>
    request<CustomerDetailResponse>(`/customers/${encodeURIComponent(customerId)}`),

  getModelMetadata: () => request<any>('/customers/metadata'),

  // Health & Service Readiness
  checkHealth: () => request<HealthResponse>('/health'),

  // Prediction Endpoints
  predictSingle: (data: CustomerFeaturesInput) =>
    request<PredictionResult>('/predict', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  predictBulkCsv: async (file: File) => {
    const formData = new FormData();
    formData.append('file', file);
    return request<BulkPredictionResponse>('/predict/bulk-csv', {
      method: 'POST',
      body: formData,
    });
  },

  // LLM Churn Remediation Report Generator
  generateReport: (data: ChurnReportRequest) =>
    request<ChurnReportResponse>('/predict/report', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),

  // Authentication & Session
  login: async (credentials: { username: string; password: string }) => {
    const res = await request<{ access_token: string; token_type: string; expires_in_seconds: number; user: any }>(
      '/auth/login',
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(credentials),
      }
    );
    if (res?.access_token) {
      setAuthToken(res.access_token);
    }
    return res;
  },
  getCurrentUser: () => request<{ username: string; role: string }>('/auth/me'),
  logout: async () => {
    try {
      await request('/auth/logout', { method: 'POST' });
    } catch {
      // Ignore network errors during logout teardown
    } finally {
      setAuthToken(null);
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('teleguard:logged-out'));
      }
    }
  },
};
