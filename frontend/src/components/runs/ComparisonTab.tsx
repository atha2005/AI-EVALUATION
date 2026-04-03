"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import CostQualityScatter from "@/components/charts/CostQualityScatter";
import MetricDeltaTable from "@/components/tables/MetricDeltaTable";
import { apiClient, type ReportSummary, type RunDetail } from "@/lib/api";

type ComparisonTabProps = {
  currentRun: RunDetail;
  currentReport: ReportSummary;
};

type RawRun = {
  run_id: string;
  model_name: string;
  summary_metrics?: Record<string, unknown>;
  created_at?: string | null;
  completed_at?: string | null;
};

type CategoryScore = {
  label: string;
  currentValue: number;
  targetValue: number;
  winner: string;
};

function asNumber(value: unknown, fallback = 0) {
  return typeof value === "number" ? value : fallback;
}

function normalisePercent(value: number) {
  return value <= 1 ? value * 100 : value;
}

function getRadarItems(report: ReportSummary) {
  const breakdown =
    report.trust_metrics.category_breakdown &&
    typeof report.trust_metrics.category_breakdown === "object"
      ? (report.trust_metrics.category_breakdown as Record<string, unknown>)
      : {};

  return Object.entries(breakdown).map(([label, value]) => ({
    label,
    value: normalisePercent(
      asNumber((value as Record<string, unknown> | undefined)?.score),
    ),
  }));
}

function getMetricRows(currentRun: RunDetail, targetRun: RunDetail) {
  return [
    {
      label: "Trust score",
      currentValue: `${normalisePercent(asNumber(currentRun.metrics.trust_score)).toFixed(2)}%`,
      targetValue: `${normalisePercent(asNumber(targetRun.metrics.trust_score)).toFixed(2)}%`,
      delta:
        normalisePercent(asNumber(currentRun.metrics.trust_score)) -
        normalisePercent(asNumber(targetRun.metrics.trust_score)),
      inverted: false,
    },
    {
      label: "Pass rate",
      currentValue: `${normalisePercent(asNumber(currentRun.metrics.pass_rate)).toFixed(2)}%`,
      targetValue: `${normalisePercent(asNumber(targetRun.metrics.pass_rate)).toFixed(2)}%`,
      delta:
        normalisePercent(asNumber(currentRun.metrics.pass_rate)) -
        normalisePercent(asNumber(targetRun.metrics.pass_rate)),
      inverted: false,
    },
    {
      label: "Hallucination rate",
      currentValue: `${normalisePercent(asNumber(currentRun.metrics.hallucination_rate)).toFixed(2)}%`,
      targetValue: `${normalisePercent(asNumber(targetRun.metrics.hallucination_rate)).toFixed(2)}%`,
      delta:
        normalisePercent(asNumber(currentRun.metrics.hallucination_rate)) -
        normalisePercent(asNumber(targetRun.metrics.hallucination_rate)),
      inverted: true,
    },
    {
      label: "Avg latency",
      currentValue: `${asNumber(currentRun.metrics.avg_latency_ms).toFixed(0)} ms`,
      targetValue: `${asNumber(targetRun.metrics.avg_latency_ms).toFixed(0)} ms`,
      delta:
        asNumber(currentRun.metrics.avg_latency_ms) -
        asNumber(targetRun.metrics.avg_latency_ms),
      inverted: true,
    },
  ];
}

function buildCategoryWinners(
  currentReport: ReportSummary,
  targetReport: ReportSummary,
): CategoryScore[] {
  const currentItems = getRadarItems(currentReport);
  const targetMap = new Map(
    getRadarItems(targetReport).map((item) => [item.label, item.value]),
  );

  return currentItems.map((item) => {
    const targetValue = targetMap.get(item.label) ?? 0;

    return {
      currentValue: item.value,
      label: item.label,
      targetValue,
      winner:
        item.value === targetValue
          ? "Tie"
          : item.value > targetValue
            ? currentReport.run_id
            : targetReport.run_id,
    };
  });
}

function getScatterValue(metrics: Record<string, unknown>) {
  const explicit =
    asNumber(metrics.total_cost_usd) ||
    asNumber(metrics.cost_usd) ||
    asNumber(metrics.estimated_cost_usd);

  return explicit || asNumber(metrics.avg_latency_ms);
}

function buildRadarPath(values: number[], radius: number) {
  return values
    .map((value, index) => {
      const angle = (-Math.PI / 2) + (index / values.length) * Math.PI * 2;
      const distance = (value / 100) * radius;
      const x = 120 + Math.cos(angle) * distance;
      const y = 120 + Math.sin(angle) * distance;

      return `${index === 0 ? "M" : "L"} ${x.toFixed(2)} ${y.toFixed(2)}`;
    })
    .join(" ")
    .concat(" Z");
}

export default function ComparisonTab({
  currentRun,
  currentReport,
}: ComparisonTabProps) {
  const runsQuery = useQuery({
    queryKey: ["runs", "comparison"],
    queryFn: async () => (await apiClient.listRuns()) as unknown as RawRun[],
  });
  const [targetRunId, setTargetRunId] = useState("");

  const targetRunQuery = useQuery({
    enabled: Boolean(targetRunId),
    queryKey: ["run", "comparison", targetRunId],
    queryFn: () => apiClient.getRun(targetRunId),
  });
  const targetReportQuery = useQuery({
    enabled: Boolean(targetRunId),
    queryKey: ["report", "comparison", targetRunId],
    queryFn: () => apiClient.getReport(targetRunId),
  });

  const runOptions = (runsQuery.data ?? []).filter((run) => run.run_id !== currentRun.run_id);

  if (runsQuery.isLoading) {
    return <div className="h-72 animate-pulse rounded-3xl bg-white/[0.05]" />;
  }

  return (
    <section className="grid gap-6">
      <div className="rounded-3xl border border-white/10 bg-white/[0.04] p-5">
        <label className="grid gap-2 text-xs uppercase tracking-[0.24em] text-slate-500">
          Compare against
          <select
            className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
            onChange={(event) => setTargetRunId(event.target.value)}
            value={targetRunId}
          >
            <option value="">Select a prior run</option>
            {runOptions.map((run) => (
              <option key={run.run_id} value={run.run_id}>
                {run.model_name} · {run.run_id}
              </option>
            ))}
          </select>
        </label>
      </div>

      {!targetRunId ? (
        <div className="rounded-3xl border border-dashed border-white/15 bg-white/[0.03] p-10 text-center text-sm text-slate-400">
          Select a comparison target to unlock radar overlays, metric deltas,
          category winners, and the scatter view.
        </div>
      ) : null}

      {targetRunId && (targetRunQuery.isLoading || targetReportQuery.isLoading) ? (
        <div className="h-72 animate-pulse rounded-3xl bg-white/[0.05]" />
      ) : null}

      {targetRunQuery.data && targetReportQuery.data ? (
        <>
          <div className="grid gap-6 xl:grid-cols-[320px_minmax(0,1fr)]">
            <section className="rounded-3xl border border-white/10 bg-white/[0.04] p-5">
              <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
                Radar overlay
              </p>
              <div className="mt-5 flex items-center justify-center">
                <svg height="240" viewBox="0 0 240 240" width="240">
                  {[30, 60, 90].map((radius) => (
                    <circle
                      key={radius}
                      cx="120"
                      cy="120"
                      fill="none"
                      r={radius}
                      stroke="rgba(255,255,255,0.08)"
                    />
                  ))}
                  <path
                    d={buildRadarPath(
                      getRadarItems(currentReport).map((item) => item.value),
                      90,
                    )}
                    fill="rgba(34,211,238,0.18)"
                    stroke="#22d3ee"
                    strokeWidth="2"
                  />
                  <path
                    d={buildRadarPath(
                      getRadarItems(targetReportQuery.data).map((item) => item.value),
                      90,
                    )}
                    fill="rgba(249,115,22,0.16)"
                    stroke="#f97316"
                    strokeWidth="2"
                  />
                </svg>
              </div>
              <div className="mt-4 flex flex-wrap gap-4 text-xs uppercase tracking-[0.24em] text-slate-500">
                <span className="inline-flex items-center gap-2">
                  <span className="h-3 w-3 rounded-full bg-cyan-300" />
                  Current
                </span>
                <span className="inline-flex items-center gap-2">
                  <span className="h-3 w-3 rounded-full bg-orange-400" />
                  Target
                </span>
              </div>
            </section>

            <section className="grid gap-4 rounded-3xl border border-white/10 bg-white/[0.04] p-5">
              <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
                Category winners
              </p>
              <div className="flex flex-wrap gap-3">
                {buildCategoryWinners(currentReport, targetReportQuery.data).map((item) => (
                  <div
                    key={item.label}
                    className="rounded-2xl border border-white/10 bg-white/[0.03] px-4 py-3"
                  >
                    <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
                      {item.label.replace(/_/g, " ")}
                    </p>
                    <p className="mt-2 text-sm font-medium text-white">{item.winner}</p>
                    <p className="mt-1 text-xs text-slate-400">
                      {item.currentValue.toFixed(1)} vs {item.targetValue.toFixed(1)}
                    </p>
                  </div>
                ))}
              </div>
            </section>
          </div>

          <MetricDeltaTable rows={getMetricRows(currentRun, targetRunQuery.data)} />

          <CostQualityScatter
            points={runOptions.map((run) => {
              const metrics = run.summary_metrics ?? {};
              const highlighted =
                run.run_id === currentRun.run_id || run.run_id === targetRunId;

              return {
                color:
                  run.run_id === targetRunId
                    ? "#f97316"
                    : run.run_id === currentRun.run_id
                      ? "#22d3ee"
                      : "#94a3b8",
                highlighted,
                label: run.run_id,
                modelName: run.model_name,
                x: getScatterValue(metrics),
                y: normalisePercent(asNumber(metrics.trust_score)),
              };
            })}
          />
        </>
      ) : null}
    </section>
  );
}
