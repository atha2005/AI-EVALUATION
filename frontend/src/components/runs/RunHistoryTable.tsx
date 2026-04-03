"use client";

import Link from "next/link";
import { useState } from "react";

import type { RunListItem } from "@/lib/api";

type RunHistoryRow = RunListItem & {
  decision?: string | null;
  metrics?: Record<string, unknown> | null;
};

type RunHistoryTableProps = {
  runs: RunHistoryRow[];
};

function getStatusTone(status: string) {
  if (status === "complete") {
    return "border-emerald-300/30 bg-emerald-300/10 text-emerald-100";
  }

  if (status === "failed") {
    return "border-rose-300/30 bg-rose-300/10 text-rose-100";
  }

  return "border-amber-300/30 bg-amber-300/10 text-amber-100";
}

function getDecisionTone(decision: string) {
  if (decision === "approve") {
    return "border-cyan-300/30 bg-cyan-300/10 text-cyan-100";
  }

  if (decision === "block") {
    return "border-rose-300/30 bg-rose-300/10 text-rose-100";
  }

  return "border-amber-300/30 bg-amber-300/10 text-amber-100";
}

function getDecision(run: RunHistoryRow) {
  const fromRow =
    typeof run.decision === "string"
      ? run.decision
      : typeof run.metrics?.decision === "string"
        ? String(run.metrics.decision)
        : typeof run.metrics?.policy_decision === "string"
          ? String(run.metrics.policy_decision)
          : null;

  if (fromRow) {
    return fromRow.toLowerCase();
  }

  if (typeof run.trust_score === "number") {
    if (run.trust_score >= 85) {
      return "approve";
    }

    if (run.trust_score >= 70) {
      return "review";
    }
  }

  return run.status === "failed" ? "block" : "review";
}

function formatDate(value: string | null) {
  if (!value) {
    return "In progress";
  }

  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(new Date(value));
}

function formatTrustScore(score: number | null) {
  if (typeof score !== "number") {
    return "n/a";
  }

  return `${Math.round(score)}%`;
}

function uniqueValues(values: string[]) {
  return Array.from(new Set(values.filter(Boolean))).sort((left, right) =>
    left.localeCompare(right),
  );
}

export default function RunHistoryTable({ runs }: RunHistoryTableProps) {
  const [statusFilter, setStatusFilter] = useState("all");
  const [modelFilter, setModelFilter] = useState("all");
  const [domainFilter, setDomainFilter] = useState("all");
  const [decisionFilter, setDecisionFilter] = useState("all");

  const rows = runs.map((run) => ({
    ...run,
    decisionLabel: getDecision(run),
  }));
  const statusOptions = uniqueValues(rows.map((run) => run.status));
  const modelOptions = uniqueValues(rows.map((run) => run.model_name));
  const domainOptions = uniqueValues(
    rows.map((run) => run.domain ?? "general"),
  );
  const decisionOptions = uniqueValues(rows.map((run) => run.decisionLabel));

  const filteredRuns = rows.filter((run) => {
    const domainLabel = run.domain ?? "general";

    return (
      (statusFilter === "all" || run.status === statusFilter) &&
      (modelFilter === "all" || run.model_name === modelFilter) &&
      (domainFilter === "all" || domainLabel === domainFilter) &&
      (decisionFilter === "all" || run.decisionLabel === decisionFilter)
    );
  });

  if (runs.length === 0) {
    return (
      <div className="rounded-3xl border border-dashed border-white/15 bg-white/[0.03] p-10 text-center text-sm text-slate-400">
        No evaluation runs have been recorded for this organization yet.
      </div>
    );
  }

  return (
    <div className="rounded-3xl border border-white/10 bg-slate-950/65">
      <div className="grid gap-3 border-b border-white/10 p-5 md:grid-cols-4">
        <label className="grid gap-2 text-xs uppercase tracking-[0.24em] text-slate-500">
          Status
          <select
            className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
            onChange={(event) => setStatusFilter(event.target.value)}
            value={statusFilter}
          >
            <option value="all">All statuses</option>
            {statusOptions.map((status) => (
              <option key={status} value={status}>
                {status.replace(/_/g, " ")}
              </option>
            ))}
          </select>
        </label>

        <label className="grid gap-2 text-xs uppercase tracking-[0.24em] text-slate-500">
          Model
          <select
            className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
            onChange={(event) => setModelFilter(event.target.value)}
            value={modelFilter}
          >
            <option value="all">All models</option>
            {modelOptions.map((model) => (
              <option key={model} value={model}>
                {model}
              </option>
            ))}
          </select>
        </label>

        <label className="grid gap-2 text-xs uppercase tracking-[0.24em] text-slate-500">
          Domain
          <select
            className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
            onChange={(event) => setDomainFilter(event.target.value)}
            value={domainFilter}
          >
            <option value="all">All domains</option>
            {domainOptions.map((domain) => (
              <option key={domain} value={domain}>
                {domain}
              </option>
            ))}
          </select>
        </label>

        <label className="grid gap-2 text-xs uppercase tracking-[0.24em] text-slate-500">
          Decision
          <select
            className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
            onChange={(event) => setDecisionFilter(event.target.value)}
            value={decisionFilter}
          >
            <option value="all">All decisions</option>
            {decisionOptions.map((decision) => (
              <option key={decision} value={decision}>
                {decision}
              </option>
            ))}
          </select>
        </label>
      </div>

      {filteredRuns.length === 0 ? (
        <div className="p-10 text-center text-sm text-slate-400">
          No runs match the current filters.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-white/10 text-sm text-slate-200">
            <thead className="bg-white/[0.03] text-left text-xs uppercase tracking-[0.24em] text-slate-500">
              <tr>
                <th className="px-5 py-4 font-medium">Run</th>
                <th className="px-5 py-4 font-medium">Model</th>
                <th className="px-5 py-4 font-medium">Domain</th>
                <th className="px-5 py-4 font-medium">Status</th>
                <th className="px-5 py-4 font-medium">Decision</th>
                <th className="px-5 py-4 font-medium">Trust</th>
                <th className="px-5 py-4 font-medium">Completed</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {filteredRuns.map((run) => (
                <tr key={run.run_id} className="transition hover:bg-white/[0.025]">
                  <td className="px-5 py-4">
                    <div className="grid gap-1">
                      <Link
                        className="font-medium text-white transition hover:text-cyan-200"
                        href={`/runs/${run.run_id}`}
                      >
                        {run.run_id}
                      </Link>
                      <span className="text-xs text-slate-500">
                        {run.eval_mode ?? "balanced"}
                      </span>
                    </div>
                  </td>
                  <td className="px-5 py-4">{run.model_name}</td>
                  <td className="px-5 py-4">{run.domain ?? "general"}</td>
                  <td className="px-5 py-4">
                    <span
                      className={`inline-flex rounded-full border px-3 py-1 text-xs font-semibold uppercase tracking-[0.18em] ${getStatusTone(
                        run.status,
                      )}`}
                    >
                      {run.status.replace(/_/g, " ")}
                    </span>
                  </td>
                  <td className="px-5 py-4">
                    <span
                      className={`inline-flex rounded-full border px-3 py-1 text-xs font-semibold uppercase tracking-[0.18em] ${getDecisionTone(
                        run.decisionLabel,
                      )}`}
                    >
                      {run.decisionLabel}
                    </span>
                  </td>
                  <td className="px-5 py-4">{formatTrustScore(run.trust_score)}</td>
                  <td className="px-5 py-4 text-slate-400">
                    {formatDate(run.completed_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
