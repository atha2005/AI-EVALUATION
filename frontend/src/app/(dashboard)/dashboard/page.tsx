"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { apiClient, type RunListItem } from "@/lib/api";

function StatusDot({ status }: { status: RunListItem["status"] }) {
  const color =
    status === "complete"
      ? "var(--accent-success)"
      : status === "failed"
        ? "var(--accent-danger)"
        : "var(--accent-warning)";

  return (
    <span
      className="inline-block h-2 w-2 rounded-full"
      style={{ background: color }}
    />
  );
}

function formatDate(iso: string) {
  return new Date(iso).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function DashboardPage() {
  const { data: runs, isLoading } = useQuery<RunListItem[]>({
    queryKey: ["runs", "history"],
    queryFn: () => apiClient.listRuns(),
    staleTime: 30_000,
  });

  const totalRuns = runs?.length ?? 0;
  const completedRuns = runs?.filter((r) => r.status === "complete") ?? [];
  const avgTrust =
    completedRuns.length > 0
      ? completedRuns
          .filter((r) => r.trust_score != null)
          .reduce((sum, r) => sum + (r.trust_score ?? 0), 0) /
        Math.max(
          1,
          completedRuns.filter((r) => r.trust_score != null).length
        )
      : null;

  const lastRun =
    runs && runs.length > 0
      ? [...runs]
          .sort(
            (a, b) =>
              new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
          )[0]
      : null;

  const recentRuns = runs
    ? [...runs]
        .sort(
          (a, b) =>
            new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
        )
        .slice(0, 5)
    : [];

  return (
    <section className="grid gap-6">
      {/* Quick stats */}
      <div className="grid gap-4 sm:grid-cols-3">
        {/* Total Runs */}
        <div
          className="rounded-2xl border p-5"
          style={{
            background: "var(--surface-1)",
            borderColor: "var(--border)",
          }}
        >
          <p className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            Total Runs
          </p>
          {isLoading ? (
            <div className="mt-2 h-8 w-16 animate-pulse rounded bg-white/[0.06]" />
          ) : (
            <p className="mono mt-2 text-3xl font-bold text-[var(--text-primary)]">
              {totalRuns}
            </p>
          )}
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            evaluations run so far
          </p>
        </div>

        {/* Avg Trust Score */}
        <div
          className="rounded-2xl border p-5"
          style={{
            background: "var(--surface-1)",
            borderColor: "var(--border)",
          }}
        >
          <p className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            Avg Trust Score
          </p>
          {isLoading ? (
            <div className="mt-2 h-8 w-16 animate-pulse rounded bg-white/[0.06]" />
          ) : (
            <p
              className="mono mt-2 text-3xl font-bold"
              style={{
                color:
                  avgTrust == null
                    ? "var(--text-secondary)"
                    : avgTrust >= 70
                      ? "var(--accent-success)"
                      : avgTrust >= 40
                        ? "var(--accent-warning)"
                        : "var(--accent-danger)",
              }}
            >
              {avgTrust != null ? avgTrust.toFixed(1) : "—"}
            </p>
          )}
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            across completed runs
          </p>
        </div>

        {/* Last Evaluation */}
        <div
          className="rounded-2xl border p-5"
          style={{
            background: "var(--surface-1)",
            borderColor: "var(--border)",
          }}
        >
          <p className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            Last Evaluation
          </p>
          {isLoading ? (
            <div className="mt-2 h-8 w-24 animate-pulse rounded bg-white/[0.06]" />
          ) : lastRun ? (
            <p className="mt-2 text-base font-medium text-[var(--text-primary)]">
              {formatDate(lastRun.created_at)}
            </p>
          ) : (
            <p className="mt-2 text-base text-[var(--text-secondary)]">
              No runs yet
            </p>
          )}
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            most recent evaluation
          </p>
        </div>
      </div>

      {/* Quick actions */}
      <div
        className="flex flex-wrap items-center gap-3 rounded-2xl border p-5"
        style={{
          background: "var(--surface-1)",
          borderColor: "var(--border)",
        }}
      >
        <Link href="/runs/new" className="btn-primary rounded-xl text-sm">
          + Run New Evaluation
        </Link>
        <Link href="/leaderboard" className="btn-secondary rounded-xl text-sm">
          View Leaderboard
        </Link>
        <Link href="/models" className="btn-secondary rounded-xl text-sm">
          Browse Models
        </Link>
      </div>

      {/* Recent runs */}
      <div
        className="rounded-2xl border"
        style={{
          background: "var(--surface-1)",
          borderColor: "var(--border)",
        }}
      >
        <div
          className="flex items-center justify-between border-b px-5 py-4"
          style={{ borderColor: "var(--border)" }}
        >
          <h2 className="text-sm font-semibold text-[var(--text-primary)]">
            Recent Runs
          </h2>
          <Link
            href="/runs"
            className="text-xs text-[var(--accent)] hover:underline"
          >
            View all →
          </Link>
        </div>

        {isLoading && (
          <div className="p-5">
            {[...Array(3)].map((_, i) => (
              <div
                key={i}
                className="mb-3 h-12 animate-pulse rounded-lg bg-white/[0.04]"
              />
            ))}
          </div>
        )}

        {!isLoading && recentRuns.length === 0 && (
          <div className="p-8 text-center text-sm text-[var(--text-secondary)]">
            No evaluation runs yet.{" "}
            <Link href="/runs/new" className="text-[var(--accent)] hover:underline">
              Start your first evaluation →
            </Link>
          </div>
        )}

        {!isLoading && recentRuns.length > 0 && (
          <ul className="divide-y" style={{ borderColor: "var(--border)" }}>
            {recentRuns.map((run) => (
              <li key={run.run_id}>
                <Link
                  href={`/runs/${run.run_id}`}
                  className="flex items-center justify-between px-5 py-4 transition-colors hover:bg-white/[0.02]"
                >
                  <div className="flex items-center gap-3">
                    <StatusDot status={run.status} />
                    <div>
                      <p className="mono text-sm font-medium text-[var(--text-primary)]">
                        {run.model_name}
                      </p>
                      <p className="text-xs text-[var(--text-secondary)]">
                        {run.domain ?? "general"} · {run.eval_mode ?? "balanced"} ·{" "}
                        {formatDate(run.created_at)}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    {run.trust_score != null && (
                      <span
                        className="mono text-sm font-semibold"
                        style={{
                          color:
                            run.trust_score >= 70
                              ? "var(--accent-success)"
                              : run.trust_score >= 40
                                ? "var(--accent-warning)"
                                : "var(--accent-danger)",
                        }}
                      >
                        {run.trust_score.toFixed(1)}
                      </span>
                    )}
                    <span className="text-xs text-[var(--text-secondary)] capitalize">
                      {run.status}
                    </span>
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
