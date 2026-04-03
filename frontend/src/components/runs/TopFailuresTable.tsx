type FailureRow = {
  label: string;
  severity: string;
  reason: string;
};

type TopFailuresTableProps = {
  rows: FailureRow[];
};

export default function TopFailuresTable({ rows }: TopFailuresTableProps) {
  return (
    <article className="rounded-3xl border border-white/10 bg-white/[0.04] p-6">
      <div className="flex items-center justify-between gap-3">
        <div>
          <p className="text-xs uppercase tracking-[0.3em] text-cyan-300">
            Top failures
          </p>
          <h3 className="mt-3 text-2xl font-semibold text-white">
            Highest-risk breakdown
          </h3>
        </div>
      </div>
      {rows.length === 0 ? (
        <p className="mt-6 text-sm text-slate-400">
          No critical failures were reported for this run.
        </p>
      ) : (
        <div className="mt-6 overflow-hidden rounded-2xl border border-white/10">
          <table className="min-w-full divide-y divide-white/10 text-left text-sm">
            <thead className="bg-slate-950/50 text-slate-400">
              <tr>
                <th className="px-4 py-3 font-medium">Failure</th>
                <th className="px-4 py-3 font-medium">Severity</th>
                <th className="px-4 py-3 font-medium">Reason</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5">
              {rows.map((row) => (
                <tr key={`${row.severity}-${row.label}`}>
                  <td className="px-4 py-4 text-slate-100">{row.label}</td>
                  <td className="px-4 py-4">
                    <span className="rounded-full border border-rose-400/30 bg-rose-400/10 px-3 py-1 text-xs font-semibold uppercase tracking-[0.2em] text-rose-100">
                      {row.severity}
                    </span>
                  </td>
                  <td className="px-4 py-4 text-slate-300">{row.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </article>
  );
}
