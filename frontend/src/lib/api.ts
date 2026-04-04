export type ApiTokenGetter = () => Promise<string | null>;

export type RunStatus =
  | "pending"
  | "queued"
  | "generating_tests"
  | "executing"
  | "evaluating"
  | "aggregating"
  | "complete"
  | "failed";

export type RunListItem = {
  id: string;
  run_id: string;
  model_name: string;
  domain: string | null;
  eval_mode: string | null;
  status: RunStatus;
  created_at: string;
  completed_at: string | null;
  trust_score: number | null;
};

export type RunProgress = {
  run_id: string;
  status: RunStatus;
  progress: number | null;
  current_step: string | null;
  eta_seconds: number | null;
  message: string | null;
};

export type RunDetail = {
  id: string;
  run_id: string;
  model_name: string;
  status: RunStatus;
  domain: string | null;
  eval_mode: string | null;
  metrics: Record<string, number | string | boolean | null>;
  error_message: string | null;
  created_at: string;
  completed_at: string | null;
};

export type ModelListItem = {
  id: string;
  model_id: string;
  model_name: string;
  provider: string;
  version: string | null;
  is_active: boolean;
};

export type LeaderboardEntry = {
  model_name: string;
  provider: string | null;
  trust_score: number;
  pass_rate: number | null;
  eval_runs: number;
};

export type ReportSummary = {
  run_id: string;
  recommendation: string | null;
  trust_metrics: Record<string, unknown>;
  policy_gates: Record<string, unknown>;
  risk_analysis: Record<string, unknown>;
};

export type AuthSyncResponse = {
  organization_id: string;
  membership_role: string;
  synced: boolean;
};

export class ApiClientError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
  }
}

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "";

let tokenGetter: ApiTokenGetter | undefined;

export function setApiTokenGetter(getter?: ApiTokenGetter) {
  tokenGetter = getter;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);

  if (!headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }

  if (tokenGetter) {
    const token = await tokenGetter();
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers,
    cache: "no-store",
  });

  if (!response.ok) {
    const message = await response.text();
    throw new ApiClientError(message || "Request failed", response.status);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

// ---- Admin types -----------------------------------------------------------

export type AdminUsageSummary = {
  billing_period: string;
  eval_runs: number;
  test_cases_executed: number;
  judge_calls: number;
  storage_bytes: number;
  api_requests: number;
  llm_tokens_consumed: number;
};

export type AdminBillingState = {
  plan: string;
  status: string;
  provider: string | null;
  current_period_start: string | null;
  current_period_end: string | null;
  external_subscription_id: string | null;
};

export type AdminSummary = {
  org_id: string;
  usage: AdminUsageSummary;
  billing: AdminBillingState;
  plan_limits: Record<string, number | null>;
  remaining: Record<string, number | null>;
};

export const apiClient = {
  get<T>(path: string): Promise<T> {
    return request<T>(path);
  },
  syncAuth() {
    return request<AuthSyncResponse>("/api/v1/auth/sync", { method: "POST" });
  },
  listRuns() {
    return request<RunListItem[]>("/api/v1/runs");
  },
  getRun(runId: string) {
    return request<RunDetail>(`/api/v1/runs/${runId}`);
  },
  getRunProgress(runId: string) {
    return request<RunProgress>(`/api/v1/runs/${runId}/progress`);
  },
  listModels() {
    return request<ModelListItem[]>("/api/v1/models");
  },
  getLeaderboard() {
    return request<LeaderboardEntry[]>("/api/v1/leaderboard");
  },
  getReport(runId: string) {
    return request<ReportSummary>(`/api/v1/runs/${runId}/report`);
  },
  createRun(body: { model_name: string; domain: string; eval_mode: string; api_key?: string }) {
    return request<{ run_id: string; id: string }>("/api/v1/runs", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },
  triggerAdversarialProfile(body: { model_name: string; domain: string }) {
    return request<{ status: string; message: string }>("/api/v1/adversarial/capability-profile", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },
};
