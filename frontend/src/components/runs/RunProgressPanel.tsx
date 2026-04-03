"use client";

import type { RunProgress } from "@/lib/api";

type RunProgressPanelProps = {
  connectionState: "idle" | "connecting" | "connected" | "reconnecting" | "error";
  progress: RunProgress;
  retryCount: number;
};

function getTone(status: string) {
  if (status === "complete") {
    return "border-emerald-300/30 bg-emerald-300/10 text-emerald-100";
  }

  if (status === "failed") {
    return "border-rose-300/30 bg-rose-300/10 text-rose-100";
  }

  return "border-cyan-300/30 bg-cyan-300/10 text-cyan-100";
}

export default function RunProgressPanel({
  connectionState,
  progress,
  retryCount,
}: RunProgressPanelProps) {
  return (
    <section className="grid gap-4 rounded-3xl border border-white/10 bg-white/[0.04] p-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
            Live progress
          </p>
          <h2 className="mt-3 text-2xl font-semibold text-white">{progress.run_id}</h2>
          <p className="mt-2 text-sm text-slate-400">
            {progress.current_step ?? "processing"} · ETA{" "}
            {progress.eta_seconds ? `${Math.round(progress.eta_seconds)}s` : "calculating"}
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <span
            className={`inline-flex rounded-full border px-3 py-1 text-xs font-semibold uppercase tracking-[0.18em] ${getTone(
              progress.status,
            )}`}
          >
            {progress.status}
          </span>
          <span className="inline-flex rounded-full border border-white/10 px-3 py-1 text-xs uppercase tracking-[0.18em] text-slate-400">
            {connectionState}
            {retryCount > 0 ? ` · retry ${retryCount}` : ""}
          </span>
        </div>
      </div>

      <div className="h-4 overflow-hidden rounded-full bg-white/[0.08]">
        <div
          className="h-full rounded-full bg-cyan-300 transition-all"
          style={{ width: `${Math.max(progress.progress ?? 0, 4)}%` }}
        />
      </div>

      <div className="grid gap-3 md:grid-cols-3">
        <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-4">
          <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
            Progress
          </p>
          <p className="mt-2 text-2xl font-semibold text-white">
            {(progress.progress ?? 0).toFixed(0)}%
          </p>
        </div>
        <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-4">
          <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
            Latest result
          </p>
          <p className="mt-2 text-sm text-slate-200">
            {progress.message ?? "Awaiting streamed result summary."}
          </p>
        </div>
        <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-4">
          <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
            Completion state
          </p>
          <p className="mt-2 text-sm text-slate-200">
            {progress.status === "complete"
              ? "Redirecting to run detail view."
              : progress.status === "failed"
                ? "Run failed. Review logs and retry."
                : "Streaming live execution updates."}
          </p>
        </div>
      </div>
    </section>
  );
}
