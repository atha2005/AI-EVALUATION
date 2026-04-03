"use client";

type AuditEntry = {
  action: string;
  actor: string;
  timestamp: string;
};

type AuditLogPanelProps = {
  canApprove: boolean;
  entries: AuditEntry[];
};

function downloadAudit(entries: AuditEntry[]) {
  const blob = new Blob([JSON.stringify(entries, null, 2)], {
    type: "application/json",
  });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");

  anchor.href = url;
  anchor.download = "audit-log.json";
  anchor.click();
  URL.revokeObjectURL(url);
}

export type { AuditEntry };

export default function AuditLogPanel({
  canApprove,
  entries,
}: AuditLogPanelProps) {
  return (
    <section className="grid gap-4 rounded-3xl border border-white/10 bg-white/[0.04] p-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
            Audit log
          </p>
          <p className="mt-2 text-sm text-slate-400">
            Governance actions, exports, and approval checkpoints for this run.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <button
            className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm font-medium text-slate-200 transition hover:bg-white/[0.08]"
            onClick={() => downloadAudit(entries)}
            type="button"
          >
            Export log
          </button>
          {canApprove ? (
            <button
              className="rounded-2xl border border-cyan-300/30 bg-cyan-300/10 px-4 py-3 text-sm font-medium text-cyan-100 transition hover:bg-cyan-300/20"
              type="button"
            >
              Approval action
            </button>
          ) : null}
        </div>
      </div>

      {entries.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-white/15 bg-white/[0.03] p-8 text-center text-sm text-slate-400">
          No audit events have been recorded yet.
        </div>
      ) : (
        <div className="grid gap-3">
          {entries.map((entry) => (
            <article
              key={`${entry.timestamp}-${entry.action}`}
              className="rounded-2xl border border-white/10 bg-white/[0.03] p-4"
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="text-sm font-medium text-white">{entry.action}</p>
                  <p className="mt-1 text-sm text-slate-400">{entry.actor}</p>
                </div>
                <span className="text-xs uppercase tracking-[0.18em] text-slate-500">
                  {entry.timestamp}
                </span>
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
