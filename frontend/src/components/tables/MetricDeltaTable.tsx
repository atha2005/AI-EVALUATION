"use client";

type MetricDeltaRow = {
  label: string;
  currentValue: string;
  targetValue: string;
  delta: number;
  inverted: boolean;
};

type MetricDeltaTableProps = {
  rows: MetricDeltaRow[];
};

function getDeltaTone(delta: number, inverted: boolean) {
  if (delta === 0) {
    return "text-slate-300";
  }

  const improved = inverted ? delta < 0 : delta > 0;
  return improved ? "text-emerald-200" : "text-rose-200";
}

export default function MetricDeltaTable({ rows }: MetricDeltaTableProps) {
  if (rows.length === 0) {
    return (
      <div className="rounded-3xl border border-dashed border-white/15 bg-white/[0.03] p-10 text-center text-sm text-slate-400">
        Select a comparison run to inspect metric deltas.
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-3xl border border-white/10 bg-slate-950/65">
      <table className="min-w-full divide-y divide-white/10 text-sm text-slate-200">
        <thead className="bg-white/[0.03] text-left text-xs uppercase tracking-[0.24em] text-slate-500">
          <tr>
            <th className="px-5 py-4 font-medium">Metric</th>
            <th className="px-5 py-4 font-medium">Current</th>
            <th className="px-5 py-4 font-medium">Target</th>
            <th className="px-5 py-4 font-medium">Delta</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/5">
          {rows.map((row) => (
            <tr key={row.label}>
              <td className="px-5 py-4 text-white">{row.label}</td>
              <td className="px-5 py-4">{row.currentValue}</td>
              <td className="px-5 py-4">{row.targetValue}</td>
              <td className={`px-5 py-4 font-medium ${getDeltaTone(row.delta, row.inverted)}`}>
                {row.delta > 0 ? "+" : ""}
                {row.delta.toFixed(2)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
