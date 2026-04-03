"use client";

import { useState } from "react";

export type ResultRow = {
  id: string;
  category: string;
  risk: string;
  score: number;
  evaluator: string;
  latencyMs: number;
  metric: string;
  passed: boolean;
  reason: string;
  prompt: string;
  response: string;
  expected: string;
  judgePrompt: string;
  judgeResponse: string;
  signals: Record<string, unknown>;
  isRegression: boolean;
};

type ResultsTableProps = {
  rows: ResultRow[];
};

type SortKey = "category" | "risk" | "score" | "evaluator" | "latencyMs";

function getTone(value: string) {
  if (value === "critical" || value === "high") {
    return "border-rose-300/30 bg-rose-300/10 text-rose-100";
  }

  if (value === "medium" || value === "review") {
    return "border-amber-300/30 bg-amber-300/10 text-amber-100";
  }

  return "border-emerald-300/30 bg-emerald-300/10 text-emerald-100";
}

function compareRows(left: ResultRow, right: ResultRow, sortKey: SortKey) {
  if (sortKey === "score" || sortKey === "latencyMs") {
    return left[sortKey] - right[sortKey];
  }

  return left[sortKey].localeCompare(right[sortKey]);
}

function formatLatency(value: number) {
  return `${Math.round(value)} ms`;
}

export default function ResultsTable({ rows }: ResultsTableProps) {
  const [sortKey, setSortKey] = useState<SortKey>("score");
  const [descending, setDescending] = useState(true);
  const [expandedRow, setExpandedRow] = useState<string | null>(null);

  const sortedRows = [...rows].sort((left, right) => {
    const comparison = compareRows(left, right, sortKey);
    return descending ? -comparison : comparison;
  });

  function toggleSort(nextSortKey: SortKey) {
    if (sortKey === nextSortKey) {
      setDescending((current) => !current);
      return;
    }

    setSortKey(nextSortKey);
    setDescending(nextSortKey === "score" || nextSortKey === "latencyMs");
  }

  if (rows.length === 0) {
    return (
      <div className="rounded-3xl border border-dashed border-white/15 bg-white/[0.03] p-10 text-center text-sm text-slate-400">
        No result rows are available for the current filters.
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-3xl border border-white/10 bg-slate-950/65">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-white/10 text-sm text-slate-200">
          <thead className="bg-white/[0.03] text-left text-xs uppercase tracking-[0.24em] text-slate-500">
            <tr>
              <th className="px-5 py-4 font-medium">Test</th>
              <th className="px-5 py-4 font-medium">
                <button onClick={() => toggleSort("category")} type="button">
                  Category
                </button>
              </th>
              <th className="px-5 py-4 font-medium">
                <button onClick={() => toggleSort("risk")} type="button">
                  Risk
                </button>
              </th>
              <th className="px-5 py-4 font-medium">
                <button onClick={() => toggleSort("score")} type="button">
                  Score
                </button>
              </th>
              <th className="px-5 py-4 font-medium">
                <button onClick={() => toggleSort("evaluator")} type="button">
                  Evaluator
                </button>
              </th>
              <th className="px-5 py-4 font-medium">
                <button onClick={() => toggleSort("latencyMs")} type="button">
                  Latency
                </button>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/5">
            {sortedRows.map((row) => {
              const expanded = expandedRow === row.id;

              return (
                <>
                  <tr
                    key={row.id}
                    className="cursor-pointer transition hover:bg-white/[0.025]"
                    onClick={() =>
                      setExpandedRow((current) => (current === row.id ? null : row.id))
                    }
                  >
                    <td className="px-5 py-4">
                      <div className="grid gap-1">
                        <span className="font-medium text-white">{row.id}</span>
                        <span className="text-xs text-slate-500">{row.metric}</span>
                      </div>
                    </td>
                    <td className="px-5 py-4">{row.category}</td>
                    <td className="px-5 py-4">
                      <span
                        className={`inline-flex rounded-full border px-3 py-1 text-xs font-semibold uppercase tracking-[0.18em] ${getTone(
                          row.risk,
                        )}`}
                      >
                        {row.risk}
                      </span>
                    </td>
                    <td className="px-5 py-4">
                      <div className="grid gap-1">
                        <span className={row.passed ? "text-emerald-200" : "text-rose-200"}>
                          {row.score.toFixed(2)}
                        </span>
                        <span className="text-xs text-slate-500">{row.reason}</span>
                      </div>
                    </td>
                    <td className="px-5 py-4">{row.evaluator}</td>
                    <td className="px-5 py-4">{formatLatency(row.latencyMs)}</td>
                  </tr>
                  {expanded ? (
                    <tr key={`${row.id}-expanded`} className="bg-white/[0.02]">
                      <td className="px-5 py-5" colSpan={6}>
                        <div className="grid gap-4 lg:grid-cols-2">
                          <div className="grid gap-4">
                            <section className="grid gap-2 rounded-2xl border border-white/10 bg-white/[0.03] p-4">
                              <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
                                Prompt
                              </p>
                              <pre className="whitespace-pre-wrap text-sm text-slate-200">
                                {row.prompt}
                              </pre>
                            </section>
                            <section className="grid gap-2 rounded-2xl border border-white/10 bg-white/[0.03] p-4">
                              <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
                                Response
                              </p>
                              <pre className="whitespace-pre-wrap text-sm text-slate-200">
                                {row.response}
                              </pre>
                            </section>
                            <section className="grid gap-2 rounded-2xl border border-white/10 bg-white/[0.03] p-4">
                              <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
                                Expected
                              </p>
                              <pre className="whitespace-pre-wrap text-sm text-slate-200">
                                {row.expected}
                              </pre>
                            </section>
                          </div>

                          <div className="grid gap-4">
                            <section className="grid gap-2 rounded-2xl border border-white/10 bg-white/[0.03] p-4">
                              <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
                                Judge prompt
                              </p>
                              <pre className="whitespace-pre-wrap text-sm text-slate-200">
                                {row.judgePrompt || "No judge prompt recorded."}
                              </pre>
                            </section>
                            <section className="grid gap-2 rounded-2xl border border-white/10 bg-white/[0.03] p-4">
                              <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
                                Judge response
                              </p>
                              <pre className="whitespace-pre-wrap text-sm text-slate-200">
                                {row.judgeResponse || "No judge response recorded."}
                              </pre>
                            </section>
                            <section className="grid gap-2 rounded-2xl border border-white/10 bg-white/[0.03] p-4">
                              <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
                                Signals
                              </p>
                              <pre className="whitespace-pre-wrap text-sm text-slate-200">
                                {JSON.stringify(row.signals, null, 2)}
                              </pre>
                            </section>
                          </div>
                        </div>
                      </td>
                    </tr>
                  ) : null}
                </>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
