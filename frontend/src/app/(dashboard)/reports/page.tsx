"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";

import { BillingSummary } from "@/components/admin/BillingSummary";
import { apiClient, type AdminSummary, type RunListItem } from "@/lib/api";

function formatDate(iso: string) {
  return new Date(iso).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function TrustBadge({ score }: { score: number | null }) {
  if (score == null) return <span className="text-slate-500">n/a</span>;
  const color =
    score >= 70
      ? "text-green-400 bg-green-400/10 border-green-400/30"
      : score >= 50
        ? "text-amber-400 bg-amber-400/10 border-amber-400/30"
        : "text-red-400 bg-red-400/10 border-red-400/30";
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-semibold ${color}`}
    >
      {score.toFixed(1)}
    </span>
  );
}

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
            <th className="pb-2 pr-4 font-medium text-slate-400">Date</th>
            <th className="pb-2 font-medium text-slate-400">Actions</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800">
          {runs.map((run) => (
            <tr key={run.run_id} className="hover:bg-slate-800/30">
              <td className="py-3 pr-4 font-mono text-slate-300">{run.model_name}</td>
              <td className="py-3 pr-4 text-slate-400">{run.domain ?? "n/a"}</td>
              <td className="py-3 pr-4">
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
              <td className="py-3 pr-4">
                <TrustBadge score={run.trust_score} />
              </td>
              <td className="py-3 pr-4 text-slate-500">{formatDate(run.created_at)}</td>
              <td className="py-3">
                <div className="flex flex-wrap gap-2">
                  <Link
                    className="rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-xs font-medium text-slate-200 transition hover:bg-white/[0.08]"
                    href={`/runs/${run.run_id}`}
                  >
                    Open run
                  </Link>
                  <a
                    className="rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-xs font-medium text-slate-200 transition hover:bg-white/[0.08]"
                    href={apiClient.getReportJsonUrl(run.run_id)}
                    rel="noreferrer"
                    target="_blank"
                  >
                    JSON
                  </a>
                  <a
                    className="rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-xs font-medium text-slate-200 transition hover:bg-white/[0.08]"
                    href={apiClient.getReportPdfUrl(run.run_id)}
                    rel="noreferrer"
                    target="_blank"
                  >
                    PDF
                  </a>
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function OrgStatsCard() {
  const { data, isLoading } = useQuery({
    queryKey: ["org-stats"],
    queryFn: () =>
      apiClient.get<{
        org_id: string;
        plan: string;
        billing_period: string;
        eval_runs_this_period: number;
        api_requests_this_period: number;
      }>("/api/v1/admin/org-stats"),
    refetchInterval: 60_000,
  });

  if (isLoading || !data) {
    return <div className="h-24 animate-pulse rounded-lg bg-slate-800" />;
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

export default function ReportsPage() {
  const runsQuery = useQuery<RunListItem[]>({
    queryKey: ["runs"],
    queryFn: () => apiClient.listRuns(),
  });

  const recentRuns = (runsQuery.data ?? []).slice(0, 20);

  return (
    <div className="space-y-8 p-6">
      <div>
        <h1 className="text-2xl font-semibold text-slate-100">Reports</h1>
        <p className="mt-1 text-sm text-slate-400">
          Open any run to inspect the full report, every test artifact, model
          response, failure reason, and PDF export.
        </p>
      </div>

      <section>
        <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-slate-500">
          Organization Overview
        </h2>
        <OrgStatsCard />
      </section>

      <section>
        <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-slate-500">
          Billing & Quota
        </h2>
        <div className="rounded-lg border border-slate-700 bg-slate-900 p-5">
          <BillingSummary />
        </div>
      </section>

      <section>
        <h2 className="mb-3 text-sm font-medium uppercase tracking-wide text-slate-500">
          Past Runs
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
