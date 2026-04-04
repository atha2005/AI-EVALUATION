"use client";

import { useQuery } from "@tanstack/react-query";
import { apiClient, type AdminSummary } from "@/lib/api";

// ---- API helpers -----------------------------------------------------------

async function fetchAdminSummary(): Promise<AdminSummary> {
  return apiClient.get<AdminSummary>("/api/v1/admin/summary");
}

// ---- UI helpers ------------------------------------------------------------

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

function PlanBadge({ plan }: { plan: string }) {
  const colorMap: Record<string, string> = {
    free: "text-slate-400 bg-slate-400/10 border-slate-400/30",
    pro: "text-blue-400 bg-blue-400/10 border-blue-400/30",
    enterprise: "text-violet-400 bg-violet-400/10 border-violet-400/30",
  };
  const color = colorMap[plan.toLowerCase()] ?? colorMap.free;
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold uppercase tracking-wide ${color}`}
    >
      {plan}
    </span>
  );
}

function StatusBadge({ status }: { status: string }) {
  const isActive = status === "active" || status === "trialing";
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium ${
        isActive
          ? "border-green-400/30 bg-green-400/10 text-green-400"
          : "border-red-400/30 bg-red-400/10 text-red-400"
      }`}
    >
      <span
        className={`inline-block h-1.5 w-1.5 rounded-full ${isActive ? "bg-green-400" : "bg-red-400"}`}
      />
      {status}
    </span>
  );
}

function UsageBar({
  label,
  used,
  limit,
}: {
  label: string;
  used: number;
  limit: number | null;
}) {
  const pct = limit == null || limit <= 0 ? 0 : Math.min(100, (used / limit) * 100);
  const isUnlimited = limit == null || limit === -1;
  const isWarning = !isUnlimited && pct >= 80;
  const isDanger = !isUnlimited && pct >= 95;

  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-sm">
        <span className="text-slate-400">{label}</span>
        <span className="font-mono text-slate-300">
          {used.toLocaleString()}
          {isUnlimited ? " / ∞" : ` / ${limit!.toLocaleString()}`}
        </span>
      </div>
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-700">
        {!isUnlimited && (
          <div
            className={`h-full rounded-full transition-all ${
              isDanger
                ? "bg-red-500"
                : isWarning
                  ? "bg-amber-500"
                  : "bg-blue-500"
            }`}
            style={{ width: `${pct}%` }}
          />
        )}
        {isUnlimited && <div className="h-full w-full rounded-full bg-violet-500/40" />}
      </div>
    </div>
  );
}

// ---- Main component --------------------------------------------------------

export function BillingSummary() {
  const { data, isLoading, error } = useQuery<AdminSummary>({
    queryKey: ["admin-summary"],
    queryFn: fetchAdminSummary,
    refetchInterval: 60_000,
  });

  if (isLoading) {
    return (
      <div className="animate-pulse space-y-4">
        {[0, 1, 2].map((i) => (
          <div key={i} className="h-16 rounded-lg bg-slate-800" />
        ))}
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="rounded-lg border border-red-400/30 bg-red-400/10 px-4 py-3 text-sm text-red-400">
        Failed to load billing summary.
      </div>
    );
  }

  const { usage, billing, plan_limits, remaining } = data;

  return (
    <div className="space-y-6">
      {/* Subscription header */}
      <div className="flex flex-wrap items-center gap-3">
        <PlanBadge plan={billing.plan} />
        <StatusBadge status={billing.status} />
        {billing.current_period_end && (
          <span className="text-xs text-slate-500">
            Period ends{" "}
            {new Date(billing.current_period_end).toLocaleDateString("en-US", {
              month: "short",
              day: "numeric",
              year: "numeric",
            })}
          </span>
        )}
      </div>

      {/* Usage gauges */}
      <div className="space-y-3 rounded-lg border border-slate-700 bg-slate-800/50 p-4">
        <h3 className="text-sm font-medium text-slate-300">
          Usage — {usage.billing_period}
        </h3>
        <div className="space-y-3">
          <UsageBar
            label="Eval Runs"
            used={usage.eval_runs}
            limit={plan_limits.eval_runs_per_month ?? null}
          />
          <UsageBar
            label="API Requests"
            used={usage.api_requests}
            limit={plan_limits.api_requests_per_month ?? null}
          />
          <UsageBar
            label="Judge Calls"
            used={usage.judge_calls}
            limit={plan_limits.judge_calls_per_month ?? null}
          />
        </div>
      </div>

      {/* Remaining quota summary */}
      <div className="grid grid-cols-3 gap-3">
        {(
          [
            ["Runs left", remaining.eval_runs],
            ["API reqs left", remaining.api_requests],
            ["Judge calls left", remaining.judge_calls],
          ] as [string, number | null][]
        ).map(([label, val]) => (
          <div
            key={label}
            className="rounded-lg border border-slate-700 bg-slate-800/50 px-3 py-2 text-center"
          >
            <p className="text-xs text-slate-500">{label}</p>
            <p className="mt-0.5 text-lg font-semibold text-slate-200">
              {val == null ? "∞" : val.toLocaleString()}
            </p>
          </div>
        ))}
      </div>

      {/* Storage */}
      <div className="flex items-center justify-between rounded-lg border border-slate-700 bg-slate-800/50 px-4 py-3 text-sm">
        <span className="text-slate-400">Storage used</span>
        <span className="font-mono text-slate-300">
          {formatBytes(usage.storage_bytes)}
          {plan_limits.storage_bytes != null && plan_limits.storage_bytes > 0
            ? ` / ${formatBytes(plan_limits.storage_bytes)}`
            : " / ∞"}
        </span>
      </div>
    </div>
  );
}

export default BillingSummary;
