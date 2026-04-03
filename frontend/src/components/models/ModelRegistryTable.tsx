"use client";

import Link from "next/link";

type ModelRegistryRow = {
  complianceState: "pass" | "warning" | "block";
  lastEvaluation: string;
  modelName: string;
  provider: string;
  providerAvailable: boolean;
  status: string;
  trustScore: number;
};

type ModelRegistryTableProps = {
  rows: ModelRegistryRow[];
};

function getTone(state: ModelRegistryRow["complianceState"]) {
  if (state === "pass") {
    return "border-emerald-300/30 bg-emerald-300/10 text-emerald-100";
  }

  if (state === "block") {
    return "border-rose-300/30 bg-rose-300/10 text-rose-100";
  }

  return "border-amber-300/30 bg-amber-300/10 text-amber-100";
}

export type { ModelRegistryRow };

export default function ModelRegistryTable({ rows }: ModelRegistryTableProps) {
  if (rows.length === 0) {
    return (
      <div className="rounded-3xl border border-dashed border-white/15 bg-white/[0.03] p-10 text-center text-sm text-slate-400">
        No registered models were found for this organization yet.
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-3xl border border-white/10 bg-slate-950/65">
      <table className="min-w-full divide-y divide-white/10 text-sm text-slate-200">
        <thead className="bg-white/[0.03] text-left text-xs uppercase tracking-[0.24em] text-slate-500">
          <tr>
            <th className="px-5 py-4 font-medium">Model</th>
            <th className="px-5 py-4 font-medium">Provider</th>
            <th className="px-5 py-4 font-medium">Status</th>
            <th className="px-5 py-4 font-medium">Last evaluation</th>
            <th className="px-5 py-4 font-medium">Compliance</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/5">
          {rows.map((row) => (
            <tr key={row.modelName}>
              <td className="px-5 py-4">
                <div className="grid gap-1">
                  <Link
                    className="font-medium text-white transition hover:text-cyan-200"
                    href={`/models/${encodeURIComponent(row.modelName)}`}
                  >
                    {row.modelName}
                  </Link>
                  <span className="text-xs text-slate-500">
                    Trust {row.trustScore.toFixed(1)}%
                  </span>
                </div>
              </td>
              <td className="px-5 py-4">
                <div className="grid gap-1">
                  <span>{row.provider}</span>
                  <span className="text-xs text-slate-500">
                    {row.providerAvailable ? "Provider available" : "Provider unavailable"}
                  </span>
                </div>
              </td>
              <td className="px-5 py-4 text-slate-300">{row.status}</td>
              <td className="px-5 py-4 text-slate-300">{row.lastEvaluation}</td>
              <td className="px-5 py-4">
                <span
                  className={`inline-flex rounded-full border px-3 py-1 text-xs font-semibold uppercase tracking-[0.18em] ${getTone(
                    row.complianceState,
                  )}`}
                >
                  {row.complianceState}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
