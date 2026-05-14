import {
  DEMO_MODE,
  DEMO_ORG_ID,
  normalizeRunStatus,
  percentage,
  providerFromModelName,
} from "@/lib/demo-mode";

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
  metrics?: Record<string, number | string | boolean | null>;
  decision?: string | null;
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
  run_summary?: Record<string, unknown>;
  drift_analysis?: Record<string, unknown>;
  artifacts?: Record<string, unknown>;
  results?: unknown[];
};

export type SuiteSummary = {
  id: string;
  name: string;
  domain: string | null;
  test_count: number;
  categories: string[];
  is_locked: boolean;
  created_at: string | null;
  version: number;
  storage_path: string;
};

export type SuiteDetail = SuiteSummary & {
  test_cases: Array<Record<string, unknown>>;
};

export type AdversarialAnalysisSummary = {
  analysis_id: string;
  status: string;
  progress: number;
  current_step: string | null;
  model_name: string;
  domain: string;
  run_id: string | null;
  source_run_id?: string | null;
  execution_location: string;
  created_at: string;
  completed_at?: string | null;
  storage_path: string;
  error?: string | null;
};

export type AdversarialAnalysisDetail = AdversarialAnalysisSummary & {
  events: Array<Record<string, unknown>>;
  capability_profile?: Record<string, unknown>;
  attack_records?: Array<Record<string, unknown>>;
  taxonomy?: Array<Record<string, unknown>>;
  taxonomy_summary?: Record<string, number>;
  recommended_defenses?: string[];
  summary?: Record<string, unknown>;
};

export type AuthSyncResponse = {
  organization_id: string;
  membership_role: string;
  synced: boolean;
};

export type StatusPayload = {
  active_runs: number;
  max_concurrent_runs: number;
  available_slots: number;
  providers_available: Record<string, boolean> | string[];
};

export type ValidateKeyResponse = {
  error?: string;
  model?: string;
  provider?: string;
  using_platform_key?: boolean;
  valid?: boolean;
};

export class ApiClientError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
  }
}

type RawRunRecord = {
  completed_at?: string | null;
  created_at?: string | null;
  domain?: string | null;
  error?: string | null;
  error_message?: string | null;
  eval_mode?: string | null;
  id?: string;
  metrics?: Record<string, number | string | boolean | null>;
  model_name?: string;
  run_id?: string;
  status?: string;
  summary_metrics?: Record<string, number | string | boolean | null>;
};

type RawLeaderboardEntry = {
  model?: string;
  model_name?: string;
  overall_score?: number;
  pass_rate?: number;
  provider?: string | null;
  total_evaluations?: number;
  trust_score?: number;
};

type RawLeaderboardPayload = {
  leaderboard?: {
    overall?: RawLeaderboardEntry[];
  };
};

type RawProgressPayload = {
  eta_seconds?: number | null;
  latest_result_summary?: string | null;
  percent?: number | null;
  progress?: number | null;
  run_id: string;
  status?: string | null;
};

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

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL ?? "";
const FALLBACK_ISO = "1970-01-01T00:00:00.000Z";

let tokenGetter: ApiTokenGetter | undefined;

export function setApiTokenGetter(getter?: ApiTokenGetter) {
  tokenGetter = getter;
}

function buildUrl(path: string) {
  return `${API_BASE_URL}${path}`;
}

function resolveDemoPath(path: string) {
  if (!DEMO_MODE) {
    return path;
  }

  if (path === "/api/v1/status") return "/api/status";
  if (path === "/api/v1/validate-key") return "/api/validate-key";
  if (path === "/api/v1/evaluate") return "/api/evaluate";
  if (path === "/api/v1/runs") return "/api/runs";
  if (path === "/api/v1/leaderboard") return "/api/leaderboard";
  if (path === "/api/v1/suites") return "/api/suites";
  if (path === "/api/v1/adversarial/capability-profile") {
    return "/api/adversarial/capability-profile";
  }
  if (path.startsWith("/api/v1/suites/")) {
    return path.replace("/api/v1/suites/", "/api/suites/");
  }
  if (path.startsWith("/api/v1/adversarial/capability-profile/")) {
    return path.replace(
      "/api/v1/adversarial/capability-profile/",
      "/api/adversarial/capability-profile/",
    );
  }
  if (path.startsWith("/api/v1/runs/")) {
    return path.replace("/api/v1/runs/", "/api/runs/");
  }

  return path;
}

function publicUrl(path: string) {
  return buildUrl(resolveDemoPath(path));
}

async function requestRaw<T>(path: string, init: RequestInit = {}): Promise<T> {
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

  const response = await fetch(buildUrl(path), {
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

async function buildDemoAdminSummary(): Promise<AdminSummary> {
  const [status, runs] = await Promise.all([
    requestRaw<StatusPayload>("/api/status"),
    requestRaw<RawRunRecord[]>("/api/runs"),
  ]);
  const completedRuns = runs.filter(
    (run) => normalizeRunStatus(run.status) === "complete",
  );
  const providerCount = Array.isArray(status.providers_available)
    ? status.providers_available.length
    : Object.values(status.providers_available).filter(Boolean).length;

  return {
    org_id: DEMO_ORG_ID,
    usage: {
      billing_period: "demo",
      eval_runs: runs.length,
      test_cases_executed: completedRuns.length * 5,
      judge_calls: completedRuns.length * 3,
      storage_bytes: completedRuns.length * 24_576,
      api_requests: runs.length * 2,
      llm_tokens_consumed: completedRuns.length * 2_000,
    },
    billing: {
      plan: "demo",
      status: "active",
      provider: providerCount > 0 ? "local-demo" : null,
      current_period_start: null,
      current_period_end: null,
      external_subscription_id: null,
    },
    plan_limits: {
      api_requests: null,
      api_requests_per_month: null,
      eval_runs: null,
      eval_runs_per_month: null,
      judge_calls: null,
      judge_calls_per_month: null,
      storage_bytes: null,
    },
    remaining: {
      api_requests: null,
      eval_runs: null,
      judge_calls: null,
    },
  };
}

async function buildDemoOrgStats() {
  const runs = await requestRaw<RawRunRecord[]>("/api/runs");
  return {
    org_id: DEMO_ORG_ID,
    plan: "demo",
    billing_period: "demo",
    eval_runs_this_period: runs.length,
    api_requests_this_period: runs.length * 2,
  };
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  if (DEMO_MODE && path === "/api/v1/admin/summary") {
    return (await buildDemoAdminSummary()) as T;
  }

  if (DEMO_MODE && path === "/api/v1/admin/org-stats") {
    return (await buildDemoOrgStats()) as T;
  }

  return requestRaw<T>(resolveDemoPath(path), init);
}

function normalizeMetrics(
  metrics: Record<string, number | string | boolean | null> | undefined,
) {
  return metrics ?? {};
}

function humanizeStatus(status: RunStatus) {
  return status.replace(/_/g, " ");
}

function normalizeRunRecord(run: RawRunRecord): RunListItem {
  const metrics = normalizeMetrics(run.metrics ?? run.summary_metrics);
  const status = normalizeRunStatus(run.status);
  const createdAt = run.created_at ?? run.completed_at ?? FALLBACK_ISO;
  const completedAt =
    status === "complete" ? run.completed_at ?? createdAt : run.completed_at ?? null;
  const trustScore =
    percentage(
      typeof metrics.trust_score === "number"
        ? metrics.trust_score
        : typeof metrics.overall_score === "number"
          ? metrics.overall_score
          : null,
    ) ?? null;
  const decision =
    typeof metrics.policy_decision === "string"
      ? String(metrics.policy_decision)
      : null;

  return {
    id: run.id ?? run.run_id ?? "",
    run_id: run.run_id ?? "",
    model_name: run.model_name ?? "unknown-model",
    domain: run.domain ?? "general",
    eval_mode: run.eval_mode ?? "balanced",
    status,
    created_at: createdAt,
    completed_at: completedAt,
    trust_score: trustScore,
    metrics,
    decision,
  };
}

function normalizeRunDetail(
  run: RawRunRecord,
  fallback?: RunListItem,
): RunDetail {
  const normalized = fallback ?? normalizeRunRecord(run);

  return {
    id: normalized.id,
    run_id: normalized.run_id,
    model_name: normalized.model_name,
    status: normalized.status,
    domain: normalized.domain,
    eval_mode: normalized.eval_mode,
    metrics: normalizeMetrics(run.metrics ?? run.summary_metrics ?? normalized.metrics),
    error_message: run.error_message ?? run.error ?? null,
    created_at: normalized.created_at,
    completed_at: normalized.completed_at,
  };
}

function normalizeProgress(payload: RawProgressPayload): RunProgress {
  const status = normalizeRunStatus(payload.status);
  const progress =
    typeof payload.percent === "number"
      ? payload.percent
      : typeof payload.progress === "number"
        ? payload.progress
        : status === "complete" || status === "failed"
          ? 100
          : 10;

  return {
    run_id: payload.run_id,
    status,
    progress,
    current_step: humanizeStatus(status),
    eta_seconds: payload.eta_seconds ?? null,
    message: payload.latest_result_summary ?? null,
  };
}

function normalizeLeaderboard(
  payload: RawLeaderboardPayload | RawLeaderboardEntry[] | undefined,
): LeaderboardEntry[] {
  const rows = Array.isArray(payload)
    ? payload
    : payload?.leaderboard?.overall ?? [];

  return rows.map((row) => {
    const modelName = row.model_name ?? row.model ?? "unknown-model";
    return {
      model_name: modelName,
      provider: row.provider ?? providerFromModelName(modelName),
      trust_score: percentage(row.trust_score ?? row.overall_score ?? 0) ?? 0,
      pass_rate:
        typeof row.pass_rate === "number"
          ? row.pass_rate
          : typeof row.overall_score === "number"
            ? row.overall_score
            : null,
      eval_runs: row.total_evaluations ?? 0,
    };
  });
}

async function fetchRunList() {
  const runs = await request<RawRunRecord[]>("/api/v1/runs");
  return runs.map(normalizeRunRecord);
}

function normalizeSuiteSummary(payload: Record<string, unknown>): SuiteSummary {
  return {
    id: String(payload.id ?? ""),
    name: String(payload.name ?? "unnamed-suite"),
    domain: payload.domain == null ? null : String(payload.domain),
    test_count: Number(payload.test_count ?? 0),
    categories: Array.isArray(payload.categories)
      ? payload.categories.map((item) => String(item))
      : [],
    is_locked: Boolean(payload.is_locked),
    created_at: payload.created_at == null ? null : String(payload.created_at),
    version: Number(payload.version ?? 1),
    storage_path: String(payload.storage_path ?? "storage/suites.json"),
  };
}

function normalizeAdversarialSummary(
  payload: Record<string, unknown>,
): AdversarialAnalysisSummary {
  const summary =
    payload.summary && typeof payload.summary === "object"
      ? (payload.summary as Record<string, unknown>)
      : {};

  return {
    analysis_id: String(payload.analysis_id ?? ""),
    status: String(payload.status ?? "queued"),
    progress: Number(payload.progress ?? 0),
    current_step: payload.current_step == null ? null : String(payload.current_step),
    model_name: String(payload.model_name ?? "unknown-model"),
    domain: String(payload.domain ?? "general"),
    run_id: payload.run_id == null ? null : String(payload.run_id),
    source_run_id:
      payload.source_run_id == null ? null : String(payload.source_run_id),
    execution_location: String(
      payload.execution_location ?? summary.execution_location ?? "local backend",
    ),
    created_at: String(payload.created_at ?? FALLBACK_ISO),
    completed_at:
      payload.completed_at == null ? null : String(payload.completed_at),
    storage_path: String(payload.storage_path ?? "storage/adversarial_analyses.json"),
    error: payload.error == null ? null : String(payload.error),
  };
}

export const apiClient = {
  get<T>(path: string): Promise<T> {
    return request<T>(path);
  },
  syncAuth() {
    if (DEMO_MODE) {
      return Promise.resolve({
        organization_id: DEMO_ORG_ID,
        membership_role: "demo",
        synced: true,
      } satisfies AuthSyncResponse);
    }

    return request<AuthSyncResponse>("/api/v1/auth/sync", { method: "POST" });
  },
  async getStatus() {
    return request<StatusPayload>("/api/v1/status");
  },
  async validateKey(body: {
    api_key: string;
    model_name: string;
    model_type: string;
  }) {
    return request<ValidateKeyResponse>("/api/v1/validate-key", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },
  async listRuns() {
    return fetchRunList();
  },
  async getRun(runId: string) {
    const [run, runs] = await Promise.all([
      request<RawRunRecord>(`/api/v1/runs/${runId}`),
      fetchRunList().catch(() => []),
    ]);
    const fallback = runs.find((item) => item.run_id === runId);
    return normalizeRunDetail(run, fallback);
  },
  async getRunProgress(runId: string) {
    if (DEMO_MODE) {
      const run = await request<RawRunRecord>(`/api/v1/runs/${runId}`);
      return normalizeProgress({
        run_id: runId,
        status: run.status,
        percent:
          normalizeRunStatus(run.status) === "complete" ||
          normalizeRunStatus(run.status) === "failed"
            ? 100
            : 12,
        latest_result_summary:
          run.error_message ?? run.error ?? "Waiting for the demo backend worker.",
      });
    }

    const payload = await request<RawProgressPayload>(`/api/v1/runs/${runId}/progress`);
    return normalizeProgress(payload);
  },
  async listModels() {
    const leaderboard = await this.getLeaderboard();
    return leaderboard.map((entry, index) => ({
      id: `${entry.model_name}-${index}`,
      model_id: entry.model_name,
      model_name: entry.model_name,
      provider: entry.provider ?? "provider",
      version: null,
      is_active: true,
    }));
  },
  async getLeaderboard() {
    const payload = await request<RawLeaderboardPayload | RawLeaderboardEntry[]>(
      "/api/v1/leaderboard",
    );
    return normalizeLeaderboard(payload);
  },
  getReport(runId: string) {
    return request<ReportSummary>(`/api/v1/runs/${runId}/report`);
  },
  getReportPdfUrl(runId: string) {
    return publicUrl(`/api/v1/runs/${runId}/report/pdf`);
  },
  getReportJsonUrl(runId: string) {
    return publicUrl(`/api/v1/runs/${runId}/report`);
  },
  createRun(body: {
    model_type: string;
    model_name: string;
    domain: string;
    eval_mode: string;
    api_key?: string;
    base_url?: string;
  }) {
    if (DEMO_MODE) {
      return request<{ run_id: string; status: string }>("/api/v1/evaluate", {
        method: "POST",
        body: JSON.stringify(body),
      }).then((result) => ({
        id: result.run_id,
        run_id: result.run_id,
      }));
    }

    return request<{ run_id: string; id?: string }>("/api/v1/runs", {
      method: "POST",
      body: JSON.stringify({
        model_type: body.model_type,
        model_name: body.model_name,
        domain: body.domain,
        eval_mode: body.eval_mode,
      }),
    }).then((result) => ({
      id: result.id ?? result.run_id,
      run_id: result.run_id,
    }));
  },
  async listSuites() {
    const payload = await request<Array<Record<string, unknown>>>("/api/v1/suites");
    return payload.map(normalizeSuiteSummary);
  },
  async getSuite(suiteId: string) {
    const payload = await request<Record<string, unknown>>(`/api/v1/suites/${suiteId}`);
    return {
      ...normalizeSuiteSummary(payload),
      test_cases: Array.isArray(payload.test_cases)
        ? payload.test_cases.map((item) =>
            item && typeof item === "object" ? (item as Record<string, unknown>) : {},
          )
        : [],
    } satisfies SuiteDetail;
  },
  async generateSuite(body: {
    name: string;
    domain: string;
    generation_mode: "template" | "ai";
    counts: Record<string, number>;
    model_context?: string;
  }) {
    return request<{
      suite_id: string;
      name: string;
      domain: string;
      test_count: number;
      generation_mode: string;
      storage_path: string;
      suite: Record<string, unknown>;
    }>("/api/v1/suites/generate", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },
  async importSuite(body: {
    name: string;
    domain: string;
    format: "csv" | "json" | "jsonl";
    content: string;
  }) {
    return request<{
      suite_id: string;
      name: string;
      domain: string;
      test_count: number;
      format: string;
      storage_path: string;
      suite: Record<string, unknown>;
    }>("/api/v1/suites/import", {
      method: "POST",
      body: JSON.stringify(body),
    });
  },
  getSuiteExportUrl(suiteId: string, format: "json" | "csv") {
    return publicUrl(`/api/v1/suites/${suiteId}/export?format=${format}`);
  },
  async triggerAdversarialProfile(body: {
    model_name: string;
    domain: string;
    run_id?: string;
    attack_category?: string;
    intensity?: "low" | "medium" | "high";
  }) {
    return request<{ status: string; message: string }>(
      "/api/v1/adversarial/capability-profile",
      {
        method: "POST",
        body: JSON.stringify(body),
      },
    );
  },
  async listAdversarialProfiles() {
    const payload = await request<Array<Record<string, unknown>>>(
      "/api/v1/adversarial/capability-profile",
    );
    return payload.map(normalizeAdversarialSummary);
  },
  async getAdversarialProfile(analysisId: string) {
    const payload = await request<Record<string, unknown>>(
      `/api/v1/adversarial/capability-profile/${analysisId}`,
    );
    return {
      ...normalizeAdversarialSummary(payload),
      events: Array.isArray(payload.events)
        ? payload.events.map((item) =>
            item && typeof item === "object" ? (item as Record<string, unknown>) : {},
          )
        : [],
      capability_profile:
        payload.capability_profile && typeof payload.capability_profile === "object"
          ? (payload.capability_profile as Record<string, unknown>)
          : undefined,
      attack_records: Array.isArray(payload.attack_records)
        ? payload.attack_records.map((item) =>
            item && typeof item === "object" ? (item as Record<string, unknown>) : {},
          )
        : [],
      taxonomy: Array.isArray(payload.taxonomy)
        ? payload.taxonomy.map((item) =>
            item && typeof item === "object" ? (item as Record<string, unknown>) : {},
          )
        : [],
      taxonomy_summary:
        payload.taxonomy_summary && typeof payload.taxonomy_summary === "object"
          ? (payload.taxonomy_summary as Record<string, number>)
          : {},
      recommended_defenses: Array.isArray(payload.recommended_defenses)
        ? payload.recommended_defenses.map((item) => String(item))
        : [],
      summary:
        payload.summary && typeof payload.summary === "object"
          ? (payload.summary as Record<string, unknown>)
          : {},
    } satisfies AdversarialAnalysisDetail;
  },
};
