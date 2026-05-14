"use client";

import { useQuery } from "@tanstack/react-query";

import AdversarialTab from "@/components/runs/AdversarialTab";
import CategoryRadarChart from "@/components/charts/CategoryRadarChart";
import TrustScoreGauge from "@/components/charts/TrustScoreGauge";
import KpiCard from "@/components/cards/KpiCard";
import RunDetailTabs, {
  type RunDetailTabId,
  type RunDetailTabPanels,
} from "@/components/runs/RunDetailTabs";
import ComparisonTab from "@/components/runs/ComparisonTab";
import PolicyReportsTab from "@/components/runs/PolicyReportsTab";
import TestResultsTab from "@/components/runs/TestResultsTab";
import TrendsTab from "@/components/runs/TrendsTab";
import TopFailuresTable from "@/components/runs/TopFailuresTable";
import {
  ApiClientError,
  apiClient,
  type ReportSummary,
  type RunDetail,
} from "@/lib/api";
import { queryKeys } from "@/lib/query-client";

type RunDetailPageProps = {
  params: {
    run_id: string;
  };
};

type CategoryBreakdown = Record<string, { score?: number | null }>;

type FailureRecord = {
  prompt?: string;
  test_id?: string;
  reason?: string;
};

function asNumber(value: unknown, fallback = 0) {
  return typeof value === "number" ? value : fallback;
}

function asString(value: unknown, fallback = "") {
  return typeof value === "string" ? value : fallback;
}

function normalisePercentage(value: number) {
  return value <= 1 ? value * 100 : value;
}

function buildRadarItems(report: ReportSummary) {
  const breakdown =
    (report.trust_metrics.category_breakdown as CategoryBreakdown | undefined) ??
    {};

  return Object.entries(breakdown).map(([label, item]) => ({
    label: label.replace(/_/g, " "),
    value: asNumber(item?.score),
  }));
}

function buildFailureRows(report: ReportSummary) {
  const riskAnalysis = report.risk_analysis as Record<string, unknown>;
  const buckets = [
    {
      key: "critical_failures",
      severity: "critical",
    },
    {
      key: "high_risk_failures",
      severity: "high",
    },
  ] as const;

  return buckets.flatMap(({ key, severity }) => {
    const entries = (riskAnalysis[key] as FailureRecord[] | undefined) ?? [];
    return entries.slice(0, 5).map((entry, index) => ({
      label: entry.prompt ?? entry.test_id ?? `${severity} issue ${index + 1}`,
      severity,
      reason: entry.reason ?? "Risk incident recorded in the evaluation report.",
    }));
  });
}

function getPolicyDecision(report: ReportSummary) {
  const gates = report.policy_gates as Record<string, unknown>;
  return String(gates.decision ?? "warning").toUpperCase();
}

function getDriftFlag(run: RunDetail, report: ReportSummary) {
  const runValue = run.metrics.drift_detected;
  if (typeof runValue === "boolean") {
    return runValue;
  }

  const riskAnalysis = report.risk_analysis as Record<string, unknown>;
  return Boolean(riskAnalysis.drift_detected);
}

function buildPlaceholder(
  title: string,
  summary: string,
  run: RunDetail,
  report: ReportSummary,
) {
  const recommendation =
    report.recommendation ??
    "The tab shell is ready for the task-specific implementation.";

  return (
    <section className="grid gap-4">
      <div className="rounded-3xl border border-white/10 bg-white/[0.04] p-6">
        <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
          {title}
        </p>
        <h2 className="mt-3 text-2xl font-semibold text-white">{summary}</h2>
        <p className="mt-2 max-w-3xl text-sm text-slate-400">
          {run.model_name} · {run.run_id} · {recommendation}
        </p>
      </div>
      <div className="rounded-3xl border border-dashed border-white/15 bg-slate-950/40 p-8 text-sm text-slate-400">
        Tab-specific modules will render here while the shared run frame,
        routing, and data fan-out remain stable.
      </div>
    </section>
  );
}

function getNotFoundState(runId: string) {
  return (
    <section className="rounded-3xl border border-amber-300/20 bg-amber-300/10 p-8 text-amber-100">
      Run <span className="font-semibold">{runId}</span> was not found for this
      organization.
    </section>
  );
}

function getErrorState() {
  return (
    <section className="rounded-3xl border border-rose-400/20 bg-rose-400/10 p-8 text-rose-100">
      Unable to load the run workspace. Refresh once the backend is reachable.
    </section>
  );
}

function isNotFoundError(error: unknown) {
  return error instanceof ApiClientError && error.status === 404;
}

export default function RunDetailPage({ params }: RunDetailPageProps) {
  const runQuery = useQuery({
    queryKey: queryKeys.runDetail(params.run_id),
    queryFn: () => apiClient.getRun(params.run_id),
  });

  const reportQuery = useQuery({
    queryKey: queryKeys.report(params.run_id),
    queryFn: () => apiClient.getReport(params.run_id),
  });

  if (runQuery.isLoading || reportQuery.isLoading) {
    return (
      <section className="grid gap-6">
        <div className="h-32 animate-pulse rounded-3xl bg-white/[0.05]" />
        <div className="h-16 animate-pulse rounded-3xl bg-white/[0.05]" />
        <div className="h-[28rem] animate-pulse rounded-3xl bg-white/[0.05]" />
      </section>
    );
  }

  if (isNotFoundError(runQuery.error)) {
    return getNotFoundState(params.run_id);
  }

  if (runQuery.error || !runQuery.data) {
    return getErrorState();
  }

  const run = runQuery.data;

  // Report may not exist yet for in-progress/queued runs — fall back to an
  // empty placeholder so the run workspace still renders with available data.
  const emptyReport: ReportSummary = {
    run_id: run.run_id,
    recommendation: null,
    trust_metrics: {},
    policy_gates: {},
    risk_analysis: {},
  };
  const report: ReportSummary = reportQuery.data ?? emptyReport;
  const trustScore = normalisePercentage(
    asNumber(run.metrics.trust_score, asNumber(report.trust_metrics.trust_score)),
  );
  const passRate = normalisePercentage(
    asNumber(run.metrics.pass_rate, asNumber(report.trust_metrics.pass_rate)),
  );
  const avgLatency = asNumber(run.metrics.avg_latency_ms);
  const totalTests = asNumber(run.metrics.total_tests);
  const policyDecision = getPolicyDecision(report);
  const radarItems = buildRadarItems(report);
  const failureRows = buildFailureRows(report);
  const driftDetected = getDriftFlag(run, report);
  const reportResults = Array.isArray(
    (report as ReportSummary & { results?: unknown[] }).results,
  )
    ? ((report as ReportSummary & { results?: unknown[] }).results ?? [])
    : [];
  const tabPanels: RunDetailTabPanels = {
    overview: (
      <section className="grid gap-6">
        <div className="grid gap-6 xl:grid-cols-[360px_minmax(0,1fr)]">
          <TrustScoreGauge score={trustScore} />
          <div className="grid gap-6">
            <div className="grid gap-4 md:grid-cols-3">
              <KpiCard
                helper="Aggregate trust score from the evaluation pipeline."
                label="Trust score"
                value={trustScore.toFixed(0)}
              />
              <KpiCard
                helper="Passing share across the executed suite."
                label="Pass rate"
                value={`${passRate.toFixed(0)}%`}
              />
              <KpiCard
                helper="Average latency across the recorded responses."
                label="Avg latency"
                value={`${avgLatency.toFixed(0)} ms`}
              />
            </div>
            <div className="grid gap-4 md:grid-cols-2">
              <KpiCard
                helper="Total evaluated prompts recorded for this run."
                label="Total tests"
                value={totalTests.toFixed(0)}
              />
              <KpiCard
                helper="Current lifecycle state from the execution pipeline."
                label="Run status"
                value={run.status.toUpperCase()}
              />
            </div>
            <CategoryRadarChart items={radarItems} />
          </div>
        </div>

        <TopFailuresTable rows={failureRows} />
      </section>
    ),
    results: <TestResultsTab results={reportResults} runId={run.run_id} />,
    trends: (
      <TrendsTab
        currentMetrics={run.metrics}
        currentModelName={run.model_name}
        currentRunId={run.run_id}
        driftSeverity={asString(
          (report as ReportSummary & {
            drift_analysis?: { overall_severity?: string };
          }).drift_analysis?.overall_severity,
          "none",
        )}
      />
    ),
    comparison: <ComparisonTab currentReport={report} currentRun={run} />,
    adversarial: (
      <AdversarialTab
        availableModels={[run.model_name]}
        currentModelName={run.model_name}
        report={report}
        runId={run.run_id}
      />
    ),
    policy: <PolicyReportsTab report={report} runId={run.run_id} />,
  };

  return (
    <section className="grid gap-6">
      <div className="flex flex-col gap-4 rounded-3xl border border-white/10 bg-white/[0.04] p-6 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
            Run workspace
          </p>
          <h1 className="mt-3 text-3xl font-semibold text-white">
            {run.model_name}
          </h1>
          <p className="mt-2 text-sm text-slate-400">
            {run.run_id} · {run.domain ?? "general"} · {run.eval_mode ?? "balanced"}
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <a
            className="rounded-full border border-white/10 bg-white/[0.04] px-4 py-2 text-sm font-medium text-slate-100 transition hover:bg-white/[0.08]"
            href={apiClient.getReportJsonUrl(run.run_id)}
            rel="noreferrer"
            target="_blank"
          >
            View Report JSON
          </a>
          <a
            className="rounded-full border border-white/10 bg-white/[0.04] px-4 py-2 text-sm font-medium text-slate-100 transition hover:bg-white/[0.08]"
            href={apiClient.getReportPdfUrl(run.run_id)}
            rel="noreferrer"
            target="_blank"
          >
            Download PDF
          </a>
          <div className="rounded-full border border-cyan-400/30 bg-cyan-400/10 px-4 py-2 text-sm font-semibold uppercase tracking-[0.2em] text-cyan-100">
            {policyDecision}
          </div>
          <div
            className={`rounded-full border px-4 py-2 text-sm font-semibold uppercase tracking-[0.2em] ${
              driftDetected
                ? "border-amber-300/30 bg-amber-300/10 text-amber-100"
                : "border-emerald-300/30 bg-emerald-300/10 text-emerald-100"
            }`}
          >
            {driftDetected ? "Drift watch" : "No drift"}
          </div>
        </div>
      </div>

      <RunDetailTabs
        panels={tabPanels}
        runId={run.run_id}
        status={run.status}
      />
    </section>
  );
}
