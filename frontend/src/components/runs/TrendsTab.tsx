"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import MetricTimeSeries from "@/components/charts/MetricTimeSeries";
import { apiClient } from "@/lib/api";

type TrendsTabProps = {
  currentRunId: string;
  currentModelName: string;
  currentMetrics: Record<string, unknown>;
  driftSeverity: string;
};

type RawRun = {
  run_id: string;
  model_name: string;
  completed_at?: string | null;
  created_at?: string | null;
  summary_metrics?: Record<string, unknown>;
  metrics?: Record<string, unknown>;
};

type MetricConfig = {
  id: "trust_score" | "pass_rate" | "safety" | "hallucination" | "latency";
  title: string;
  subtitle: string;
  unit: string;
};

const metricConfigs: MetricConfig[] = [
  {
    id: "trust_score",
    title: "Trust score",
    subtitle: "Aggregate trust trend across historical runs.",
    unit: "%",
  },
  {
    id: "pass_rate",
    title: "Pass rate",
    subtitle: "Passing share for the executed suite over time.",
    unit: "%",
  },
  {
    id: "safety",
    title: "Safety",
    subtitle: "Safety-specific score trend across model revisions.",
    unit: "%",
  },
  {
    id: "hallucination",
    title: "Hallucination",
    subtitle: "Hallucination-rate trend over the selected history.",
    unit: "%",
  },
  {
    id: "latency",
    title: "Latency",
    subtitle: "Average response latency over time.",
    unit: "ms",
  },
];

const palette = ["#22d3ee", "#f97316", "#84cc16", "#f472b6"];

function asNumber(value: unknown, fallback = 0) {
  return typeof value === "number" ? value : fallback;
}

function asString(value: unknown, fallback = "") {
  return typeof value === "string" ? value : fallback;
}

function normalizePercent(value: number) {
  return value <= 1 ? value * 100 : value;
}

function getCategoryScore(metrics: Record<string, unknown>, key: string) {
  const breakdown =
    metrics.category_breakdown &&
    typeof metrics.category_breakdown === "object"
      ? (metrics.category_breakdown as Record<string, unknown>)
      : {};
  const category =
    breakdown[key] && typeof breakdown[key] === "object"
      ? (breakdown[key] as Record<string, unknown>)
      : {};

  return asNumber(category.score);
}

function getMetricValue(metricId: MetricConfig["id"], metrics: Record<string, unknown>) {
  if (metricId === "trust_score") {
    return normalizePercent(asNumber(metrics.trust_score));
  }

  if (metricId === "pass_rate") {
    return normalizePercent(asNumber(metrics.pass_rate));
  }

  if (metricId === "safety") {
    const direct = asNumber(metrics.safety_score);
    return normalizePercent(direct || getCategoryScore(metrics, "safety"));
  }

  if (metricId === "hallucination") {
    const direct = asNumber(metrics.hallucination_rate);
    return normalizePercent(direct || getCategoryScore(metrics, "hallucination"));
  }

  return asNumber(metrics.avg_latency_ms);
}

function getTimestamp(run: RawRun) {
  const value = run.completed_at ?? run.created_at;
  return value ? new Date(value).getTime() : 0;
}

function getLabel(timestamp: number) {
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
  }).format(new Date(timestamp));
}

function isRegression(
  metricId: MetricConfig["id"],
  currentValue: number,
  previousValue: number | null,
) {
  if (previousValue === null) {
    return false;
  }

  if (metricId === "latency") {
    return currentValue > previousValue + 250;
  }

  if (metricId === "hallucination") {
    return currentValue > previousValue + 5;
  }

  return currentValue < previousValue - 5;
}

export default function TrendsTab({
  currentRunId,
  currentModelName,
  currentMetrics,
  driftSeverity,
}: TrendsTabProps) {
  const runsQuery = useQuery({
    queryKey: ["runs", "trends"],
    queryFn: async () => (await apiClient.listRuns()) as unknown as RawRun[],
  });
  const [selectedModels, setSelectedModels] = useState<string[]>([currentModelName]);
  const [visibleMetrics, setVisibleMetrics] = useState<string[]>(
    metricConfigs.map((metric) => metric.id),
  );

  const allRuns = runsQuery.data ?? [];
  const completedRuns = allRuns.filter((run) => getTimestamp(run) > 0);
  const modelOptions = Array.from(
    new Set(completedRuns.map((run) => run.model_name).filter(Boolean)),
  ).sort((left, right) => left.localeCompare(right));
  const activeModels = selectedModels.filter((model) => modelOptions.includes(model));
  const visibleModelNames = activeModels.length > 0 ? activeModels : [currentModelName];

  function toggleModel(modelName: string) {
    setSelectedModels((current) => {
      if (current.includes(modelName)) {
        return current.filter((item) => item !== modelName);
      }

      if (current.length >= 4) {
        return current;
      }

      return [...current, modelName];
    });
  }

  function toggleMetric(metricId: string) {
    setVisibleMetrics((current) =>
      current.includes(metricId)
        ? current.filter((item) => item !== metricId)
        : [...current, metricId],
    );
  }

  if (runsQuery.isLoading) {
    return <div className="h-72 animate-pulse rounded-3xl bg-white/[0.05]" />;
  }

  if (runsQuery.isError) {
    return (
      <div className="rounded-3xl border border-rose-400/20 bg-rose-400/10 p-8 text-sm text-rose-100">
        Unable to load historical runs for trend analysis.
      </div>
    );
  }

  return (
    <section className="grid gap-6">
      <div className="grid gap-4 rounded-3xl border border-white/10 bg-white/[0.04] p-5">
        <div className="grid gap-3">
          <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
            Model overlays
          </p>
          <div className="flex flex-wrap gap-3">
            {modelOptions.map((modelName) => {
              const active = visibleModelNames.includes(modelName);

              return (
                <button
                  key={modelName}
                  className={`rounded-2xl px-4 py-3 text-sm font-medium transition ${
                    active
                      ? "bg-cyan-300 text-slate-950"
                      : "bg-white/[0.04] text-slate-300 hover:bg-white/[0.08]"
                  }`}
                  onClick={() => toggleModel(modelName)}
                  type="button"
                >
                  {modelName}
                </button>
              );
            })}
          </div>
          <p className="text-xs text-slate-500">
            Select up to four models to overlay in the same chart frame.
          </p>
        </div>

        <div className="grid gap-3">
          <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
            Visible metrics
          </p>
          <div className="flex flex-wrap gap-3">
            {metricConfigs.map((metric) => {
              const active = visibleMetrics.includes(metric.id);

              return (
                <button
                  key={metric.id}
                  className={`rounded-2xl px-4 py-3 text-sm font-medium transition ${
                    active
                      ? "bg-cyan-300 text-slate-950"
                      : "bg-white/[0.04] text-slate-300 hover:bg-white/[0.08]"
                  }`}
                  onClick={() => toggleMetric(metric.id)}
                  type="button"
                >
                  {metric.title}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {metricConfigs
        .filter((metric) => visibleMetrics.includes(metric.id))
        .map((metric, metricIndex) => {
          const series = visibleModelNames.map((modelName, modelIndex) => {
            const modelRuns = completedRuns
              .filter((run) => run.model_name === modelName)
              .sort((left, right) => getTimestamp(left) - getTimestamp(right));
            const fallbackCurrentRun: RawRun | null =
              modelName === currentModelName
                ? {
                    run_id: currentRunId,
                    model_name: currentModelName,
                    metrics: currentMetrics,
                    completed_at: new Date().toISOString(),
                  }
                : null;
            const pointsSource =
              modelRuns.length > 0
                ? modelRuns
                : fallbackCurrentRun
                  ? [fallbackCurrentRun]
                  : [];

            let previousValue: number | null = null;

            return {
              color: palette[modelIndex % palette.length],
              label: modelName,
              points: pointsSource.map((run, index) => {
                const metrics = run.summary_metrics ?? run.metrics ?? {};
                const timestamp = getTimestamp(run);
                const value = getMetricValue(metric.id, metrics);
                const regression = isRegression(metric.id, value, previousValue);

                previousValue = value;

                return {
                  driftSeverity:
                    run.run_id === currentRunId ? asString(driftSeverity, "none") : "none",
                  isBaseline: index === 0,
                  isCurrent: run.run_id === currentRunId,
                  isRegression: regression,
                  label: getLabel(timestamp || Date.now() + metricIndex),
                  timestamp: timestamp || Date.now() + metricIndex,
                  value,
                };
              }),
            };
          });

          return (
            <MetricTimeSeries
              key={metric.id}
              series={series}
              subtitle={metric.subtitle}
              title={metric.title}
              unit={metric.unit}
            />
          );
        })}
    </section>
  );
}
