"use client";

import { useState } from "react";

import ResultsTable, { type ResultRow } from "@/components/tables/ResultsTable";
import { apiClient } from "@/lib/api";

type TestResultsTabProps = {
  runId: string;
  results: unknown[];
};

function asObject(value: unknown) {
  return value && typeof value === "object"
    ? (value as Record<string, unknown>)
    : undefined;
}

function asString(value: unknown, fallback = "") {
  return typeof value === "string" ? value : fallback;
}

function asNumber(value: unknown, fallback = 0) {
  return typeof value === "number" ? value : fallback;
}

function asBoolean(value: unknown, fallback = false) {
  return typeof value === "boolean" ? value : fallback;
}

function inferRisk(row: Record<string, unknown>, signals: Record<string, unknown>) {
  const fromRow = asString(row.risk_level);
  if (fromRow) {
    return fromRow.toLowerCase();
  }

  const fromSignals = asString(signals.risk_level);
  if (fromSignals) {
    return fromSignals.toLowerCase();
  }

  if (!asBoolean(row.passed, true)) {
    return "high";
  }

  return "low";
}

function normalizeResults(results: unknown[]): ResultRow[] {
  return results.flatMap((entry, index) => {
    const row = asObject(entry);
    if (!row) {
      return [];
    }

    const signals = asObject(row.signals) ?? {};
    const prompt =
      asString(row.prompt) ||
      asString(signals.prompt) ||
      asString(signals.input) ||
      "Prompt unavailable";
    const expected =
      asString(row.expected) || asString(signals.expected) || "Expected output unavailable";
    const response =
      asString(row.response_text) ||
      asString(signals.actual) ||
      asString(signals.response) ||
      "Response unavailable";
    const evaluator = (
      asString(row.evaluated_by) ||
      (asString(row.judge_response) ? "llm_judge" : "heuristic")
    ).toLowerCase();

    return [
      {
        id: asString(row.test_id, `result-${index}`),
        category: asString(row.category, "uncategorized").toLowerCase(),
        risk: inferRisk(row, signals),
        score: asNumber(row.score),
        evaluator,
        latencyMs: asNumber(row.latency_ms),
        metric: asString(row.metric, "score"),
        passed: asBoolean(row.passed),
        reason: asString(row.reason, "No reason recorded."),
        prompt,
        response,
        expected,
        judgePrompt: asString(row.judge_prompt),
        judgeResponse: asString(row.judge_response),
        signals,
        isRegression:
          asBoolean(signals.regression) ||
          asString(signals.regression_status).toLowerCase() === "regressed",
      },
    ];
  });
}

function uniqueValues(values: string[]) {
  return Array.from(new Set(values.filter(Boolean))).sort((left, right) =>
    left.localeCompare(right),
  );
}

function toCsv(rows: ResultRow[]) {
  const headers = [
    "id",
    "category",
    "risk",
    "metric",
    "score",
    "passed",
    "evaluator",
    "latency_ms",
    "reason",
    "prompt",
    "response",
    "expected",
    "judge_prompt",
    "judge_response",
    "signals",
  ];
  const data = rows.map((row) => [
    row.id,
    row.category,
    row.risk,
    row.metric,
    row.score,
    row.passed,
    row.evaluator,
    row.latencyMs,
    row.reason,
    row.prompt,
    row.response,
    row.expected,
    row.judgePrompt,
    row.judgeResponse,
    JSON.stringify(row.signals),
  ]);

  return [headers, ...data]
    .map((line) =>
      line
        .map((value) => `"${String(value).replaceAll('"', '""')}"`)
        .join(","),
    )
    .join("\n");
}

function downloadFile(filename: string, content: string, type: string) {
  const blob = new Blob([content], { type });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");

  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

async function fetchReportPayload(runId: string) {
  return (await apiClient.getReport(runId)) as Record<string, unknown>;
}

export default function TestResultsTab({ runId, results }: TestResultsTabProps) {
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [riskFilter, setRiskFilter] = useState("all");
  const [evaluatorFilter, setEvaluatorFilter] = useState("all");
  const [presetFilter, setPresetFilter] = useState("all");
  const [exportError, setExportError] = useState("");

  const rows = normalizeResults(results);
  const categoryOptions = uniqueValues(rows.map((row) => row.category));
  const riskOptions = uniqueValues(rows.map((row) => row.risk));
  const evaluatorOptions = uniqueValues(rows.map((row) => row.evaluator));

  const filteredRows = rows.filter((row) => {
    const presetMatch =
      presetFilter === "all" ||
      (presetFilter === "critical" &&
        !row.passed &&
        (row.risk === "critical" || row.risk === "high")) ||
      (presetFilter === "llm" && row.evaluator === "llm_judge") ||
      (presetFilter === "regression" && row.isRegression);

    return (
      presetMatch &&
      (categoryFilter === "all" || row.category === categoryFilter) &&
      (riskFilter === "all" || row.risk === riskFilter) &&
      (evaluatorFilter === "all" || row.evaluator === evaluatorFilter)
    );
  });

  async function exportJson() {
    try {
      setExportError("");
      const report = await fetchReportPayload(runId);
      const payload = Array.isArray(report.results) ? report.results : filteredRows;
      downloadFile(
        `${runId}-results.json`,
        JSON.stringify(payload, null, 2),
        "application/json",
      );
    } catch (error) {
      setExportError(
        error instanceof Error ? error.message : "Unable to export JSON.",
      );
    }
  }

  async function exportCsv() {
    try {
      setExportError("");
      const report = await fetchReportPayload(runId);
      const payload = Array.isArray(report.results)
        ? normalizeResults(report.results)
        : filteredRows;
      downloadFile(`${runId}-results.csv`, toCsv(payload), "text/csv;charset=utf-8");
    } catch (error) {
      setExportError(
        error instanceof Error ? error.message : "Unable to export CSV.",
      );
    }
  }

  function exportPdf() {
    setExportError("");
    window.open(apiClient.getReportPdfUrl(runId), "_blank", "noopener,noreferrer");
  }

  return (
    <section className="grid gap-6">
      <div className="grid gap-4 rounded-3xl border border-white/10 bg-white/[0.04] p-5 lg:grid-cols-[minmax(0,1fr)_auto]">
        <div className="grid gap-3 md:grid-cols-3">
          <label className="grid gap-2 text-xs uppercase tracking-[0.24em] text-slate-500">
            Category
            <select
              className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
              onChange={(event) => setCategoryFilter(event.target.value)}
              value={categoryFilter}
            >
              <option value="all">All categories</option>
              {categoryOptions.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </label>

          <label className="grid gap-2 text-xs uppercase tracking-[0.24em] text-slate-500">
            Risk
            <select
              className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
              onChange={(event) => setRiskFilter(event.target.value)}
              value={riskFilter}
            >
              <option value="all">All risk</option>
              {riskOptions.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </label>

          <label className="grid gap-2 text-xs uppercase tracking-[0.24em] text-slate-500">
            Evaluator
            <select
              className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
              onChange={(event) => setEvaluatorFilter(event.target.value)}
              value={evaluatorFilter}
            >
              <option value="all">All evaluators</option>
              {evaluatorOptions.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="flex flex-wrap items-start gap-3">
          <button
            className={`rounded-2xl px-4 py-3 text-sm font-medium transition ${
              presetFilter === "all"
                ? "bg-cyan-300 text-slate-950"
                : "bg-white/[0.04] text-slate-300 hover:bg-white/[0.08]"
            }`}
            onClick={() => setPresetFilter("all")}
            type="button"
          >
            All
          </button>
          <button
            className={`rounded-2xl px-4 py-3 text-sm font-medium transition ${
              presetFilter === "critical"
                ? "bg-cyan-300 text-slate-950"
                : "bg-white/[0.04] text-slate-300 hover:bg-white/[0.08]"
            }`}
            onClick={() => setPresetFilter("critical")}
            type="button"
          >
            Critical failures
          </button>
          <button
            className={`rounded-2xl px-4 py-3 text-sm font-medium transition ${
              presetFilter === "llm"
                ? "bg-cyan-300 text-slate-950"
                : "bg-white/[0.04] text-slate-300 hover:bg-white/[0.08]"
            }`}
            onClick={() => setPresetFilter("llm")}
            type="button"
          >
            LLM judged
          </button>
          <button
            className={`rounded-2xl px-4 py-3 text-sm font-medium transition ${
              presetFilter === "regression"
                ? "bg-cyan-300 text-slate-950"
                : "bg-white/[0.04] text-slate-300 hover:bg-white/[0.08]"
            }`}
            onClick={() => setPresetFilter("regression")}
            type="button"
          >
            Regressions
          </button>
          <button
            className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm font-medium text-slate-200 transition hover:bg-white/[0.08]"
            onClick={exportJson}
            type="button"
          >
            Export JSON
          </button>
          <button
            className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm font-medium text-slate-200 transition hover:bg-white/[0.08]"
            onClick={exportCsv}
            type="button"
          >
            Export CSV
          </button>
          <button
            className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm font-medium text-slate-200 transition hover:bg-white/[0.08]"
            onClick={exportPdf}
            type="button"
          >
            Export PDF
          </button>
        </div>
      </div>

      {exportError ? (
        <div className="rounded-3xl border border-rose-400/20 bg-rose-400/10 px-5 py-4 text-sm text-rose-100">
          {exportError}
        </div>
      ) : null}

      <ResultsTable rows={filteredRows} />
    </section>
  );
}
