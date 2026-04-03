"use client";

type GateResultRow = {
  actual: string;
  name: string;
  notes: string;
  status: "pass" | "warning" | "block";
  threshold: string;
};

type GateResultsTableProps = {
  rows: GateResultRow[];
};

function getTone(status: GateResultRow["status"]) {
  if (status === "pass") {
    return "border-emerald-300/30 bg-emerald-300/10 text-emerald-100";
  }

  if (status === "block") {
    return "border-rose-300/30 bg-rose-300/10 text-rose-100";
  }

  return "border-amber-300/30 bg-amber-300/10 text-amber-100";
}

export type { GateResultRow };

export default function GateResultsTable({ rows }: GateResultsTableProps) {
  if (rows.length === 0) {
    return (
      <div className="rounded-3xl border border-dashed border-white/15 bg-white/[0.03] p-8 text-center text-sm text-slate-400">
        No gate results were recorded for this run.
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-3xl border border-white/10 bg-slate-950/65">
      <table className="min-w-full divide-y divide-white/10 text-sm text-slate-200">
        <thead className="bg-white/[0.03] text-left text-xs uppercase tracking-[0.24em] text-slate-500">
          <tr>
            <th className="px-5 py-4 font-medium">Gate</th>
            <th className="px-5 py-4 font-medium">Status</th>
            <th className="px-5 py-4 font-medium">Threshold</th>
            <th className="px-5 py-4 font-medium">Actual</th>
            <th className="px-5 py-4 font-medium">Notes</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/5">
          {rows.map((row) => (
            <tr key={row.name}>
              <td className="px-5 py-4 text-white">{row.name}</td>
              <td className="px-5 py-4">
                <span
                  className={`inline-flex rounded-full border px-3 py-1 text-xs font-semibold uppercase tracking-[0.18em] ${getTone(
                    row.status,
                  )}`}
                >
                  {row.status}
                </span>
              </td>
              <td className="px-5 py-4">{row.threshold}</td>
              <td className="px-5 py-4">{row.actual}</td>
              <td className="px-5 py-4 text-slate-400">{row.notes}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
