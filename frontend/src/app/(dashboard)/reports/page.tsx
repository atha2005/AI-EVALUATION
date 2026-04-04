"use client";

import { useQuery } from "@tanstack/react-query";
import { apiClient, type RunListItem, type AdminSummary } from "@/lib/api";
import { BillingSummary } from "@/components/admin/BillingSummary";

// ---- Helpers ---------------------------------------------------------------

function formatDate(iso: string) {
  return new Date(iso).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function TrustBadge({ score }: { score: number | null }) {
  if (score == null) return <span className="text-slate-500">—</span>;
  const color =
    score >= 70
      ? "text-green-400 bg-green-400/10 border-green-400/30"
      : score >= 50
        ? "text-amber-400 bg-amber-400/10 border-amber-400/30"
        : "text-red-400 bg-red-400/10 border-red-400/30";
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-semibold mono ${color}`}
    >
      {score.toFixed(1)}
    </span>
  );
}

// ---- Recent Runs summary table ---------------------------------------------

function RecentRunsTable({ runs }: { runs: RunListItem[] }) {
  if (!runs.length) {
    return (
      <p className="py-8 text-center text-sm text-slate-500">
        No evaluation runs yet.
      </p>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-slate-700 text-left">
            <th className="pb-2 pr-4 font-medium text-slate-400">Model</th>
            <th className="pb-2 pr-4 font-medium text-slate-400">Domain</th>
            <th className="pb-2 pr-4 font-medium text-slate-400">Status</th>
            <th className="pb-2 pr-4 font-medium text-slate-400">Trust</th>
            <th className="pb-2 font-medium text-slate-400">Date</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800">
          {runs.map((run) => (
            <tr key={run.run_id} className="hover:bg-slate-800/30">
              <td className="py-2 pr-4 font-mono text-slate-300">
                {run.model_name}
              </td>
              <td className="py-2 pr-4 text-slate-400">
                {run.domain ?? "—"}
              </td>
              <td className="py-2 pr-4">
                <span
                  className={`text-xs font-medium ${
                    run.status === "complete"
                      ? "text-green-400"
                      : run.status === "failed"
                        ? "text-red-400"
                        : "text-amber-400"
                  }`}
                >
                  {run.status}
                </span>
              </td>
              <td className="py-2 pr-4">
                <TrustBadge score={run.trust_score} />
              </td>
              <td className="py-2 text-slate-500">
                {formatDate(run.created_at)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// ---- Org stats card (member-visible) ----------------------------------------

function OrgStatsCard() {
  const { data, isLoading } = useQuery({
    queryKey: ["org-stats"],
    queryFn: () => apiClient.get<{
      org_id: string;
      plan: string;
      billing_period: string;
      eval_runs_this_period: number;
      api_requests_this_period: number;
    }>("/api/v1/admin/org-stats"),
    refetchInterval: 60_000,
  });

  if (isLoading || !data) {
    return (
      <div className="h-24 animate-pulse rounded-lg bg-slate-800" />
    );
  }

  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      {(
        [
          ["Plan", data.plan.toUpperCase()],
          ["Period", data.billing_period],
          ["Runs (period)", data.eval_runs_this_period.toString()],
          ["API reqs (period)", data.api_requests_this_period.toString()],
        ] as [string, string][]
      ).map(([label, value]) => (
        <div
          key={label}
          className="rounded-lg border border-slate-700 bg-slate-800/50 px-4 py-3"
        >
          <p className="text-xs text-slate-500">{label}</p>
          <p className="mt-1 font-mono text-base font-semibold text-slate-200">
            {value}
          </p>
        </div>
      ))}
    </div>
  );
}

// ---- Page ------------------------------------------------------------------

export default function ReportsPage() {
  const runsQuery = useQuery<RunListItem[]>({
    queryKey: ["runs"],
    queryFn: () => apiClient.listRuns(),
  });

  const recentRuns = (runsQuery.data ?? []).slice(0, 10);

  return (
    <div className="space-y-8 p-6">
      {/* Page header */}
      <div>
        <h1 className="text-2xl font-semibold text-slate-100">Reports</h1>
        <p className="mt-1 text-sm text-slate-400">
          Usage analytics, billing summary, and evaluation history.
        </p>
      </div>

      {/* Org stats (visible to all members) */}
      <section>
        <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-slate-500">
          Organization Overview
        </h2>
        <OrgStatsCard />
      </section>

      {/* Billing summary (owner/admin only — gracefully hidden on 403) */}
      <section>
        <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-slate-500">
          Billing & Quota
        </h2>
        <div className="rounded-lg border border-slate-700 bg-slate-900 p-5">
          <BillingSummary />
        </div>
      </section>

      {/* Recent evaluations */}
      <section>
        <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-slate-500">
          Recent Evaluations
        </h2>
        <div className="rounded-lg border border-slate-700 bg-slate-900 p-5">
          {runsQuery.isLoading ? (
            <div className="space-y-2">
              {[0, 1, 2].map((i) => (
                <div key={i} className="h-8 animate-pulse rounded bg-slate-800" />
              ))}
            </div>
          ) : (
            <RecentRunsTable runs={recentRuns} />
          )}
        </div>
      </section>
    </div>
  );
}
