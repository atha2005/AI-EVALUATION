"use client";

import { useQuery } from "@tanstack/react-query";
import { apiClient, type LeaderboardEntry } from "@/lib/api";

function TrustScoreBadge({ score }: { score: number }) {
  let colorClass = "text-red-400 bg-red-400/10 border-red-400/30";
  if (score >= 70) {
    colorClass = "text-green-400 bg-green-400/10 border-green-400/30";
  } else if (score >= 40) {
    colorClass = "text-amber-400 bg-amber-400/10 border-amber-400/30";
  }

  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-sm font-semibold mono ${colorClass}`}
    >
      {score.toFixed(1)}
    </span>
  );
}

function RankBadge({ rank }: { rank: number }) {
  if (rank === 1) {
    return (
      <span className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-yellow-400/50 bg-yellow-400/15 text-sm font-bold text-yellow-300">
        1
      </span>
    );
  }
  return (
    <span className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-[var(--border)] bg-[var(--surface-2)] text-sm font-medium text-[var(--text-secondary)]">
      {rank}
    </span>
  );
}

function SkeletonRow() {
  return (
    <tr className="border-b border-[var(--border)]">
      {[...Array(6)].map((_, i) => (
        <td key={i} className="px-4 py-4">
          <div className="h-4 animate-pulse rounded bg-white/[0.06]" />
        </td>
      ))}
    </tr>
  );
}

export default function LeaderboardPage() {
  const { data, isLoading, isError, refetch } = useQuery<LeaderboardEntry[]>({
    queryKey: ["leaderboard"],
    queryFn: () => apiClient.getLeaderboard(),
    staleTime: 60_000,
  });

  const sorted = data
    ? [...data].sort((a, b) => b.trust_score - a.trust_score)
    : [];

  return (
    <section className="grid gap-6">
      {/* Header */}
      <div
        className="rounded-2xl border p-6"
        style={{
          background: "var(--surface-1)",
          borderColor: "var(--border)",
        }}
      >
        <p className="text-xs font-semibold uppercase tracking-[0.35em] text-[var(--accent)]">
          Model Rankings
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-[var(--text-primary)]">
          Leaderboard
        </h1>
        <p className="mt-2 max-w-2xl text-sm text-[var(--text-secondary)]">
          All evaluated models ranked by trust score. Green ≥ 70, amber 40–69,
          red below 40.
        </p>
      </div>

      {/* Table card */}
      <div
        className="overflow-hidden rounded-2xl border"
        style={{
          background: "var(--surface-1)",
          borderColor: "var(--border)",
        }}
      >
        {isError && (
          <div className="p-8 text-sm text-[var(--accent-danger)]">
            Unable to load leaderboard data.{" "}
            <button
              onClick={() => refetch()}
              className="underline underline-offset-2 hover:opacity-80"
            >
              Retry
            </button>
          </div>
        )}

        {!isError && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr
                  className="border-b text-left text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]"
                  style={{ borderColor: "var(--border)", background: "var(--surface-2)" }}
                >
                  <th className="px-4 py-3">Rank</th>
                  <th className="px-4 py-3">Model</th>
                  <th className="px-4 py-3">Provider</th>
                  <th className="px-4 py-3">Trust Score</th>
                  <th className="px-4 py-3">Pass Rate</th>
                  <th className="px-4 py-3">Eval Runs</th>
                </tr>
              </thead>
              <tbody>
                {isLoading &&
                  [...Array(5)].map((_, i) => <SkeletonRow key={i} />)}

                {!isLoading && sorted.length === 0 && (
                  <tr>
                    <td
                      colSpan={6}
                      className="px-4 py-12 text-center text-[var(--text-secondary)]"
                    >
                      No models have been evaluated yet. Run an evaluation to
                      see results here.
                    </td>
                  </tr>
                )}

                {sorted.map((entry, idx) => {
                  const rank = idx + 1;
                  const isFirst = rank === 1;
                  return (
                    <tr
                      key={entry.model_name}
                      className="border-b transition-colors hover:bg-white/[0.02]"
                      style={{
                        borderColor: "var(--border)",
                        background: isFirst
                          ? "rgba(234,179,8,0.04)"
                          : undefined,
                        outline: isFirst
                          ? "1px solid rgba(234,179,8,0.2)"
                          : undefined,
                      }}
                    >
                      <td className="px-4 py-4">
                        <RankBadge rank={rank} />
                      </td>
                      <td className="px-4 py-4 font-medium text-[var(--text-primary)]">
                        <span className="mono">{entry.model_name}</span>
                        {isFirst && (
                          <span className="ml-2 text-xs text-yellow-400">
                            ★ Top
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-4 text-[var(--text-secondary)]">
                        {entry.provider ?? "—"}
                      </td>
                      <td className="px-4 py-4">
                        <TrustScoreBadge score={entry.trust_score} />
                      </td>
                      <td className="px-4 py-4 text-[var(--text-secondary)]">
                        {entry.pass_rate != null
                          ? `${(entry.pass_rate * 100).toFixed(1)}%`
                          : "—"}
                      </td>
                      <td className="px-4 py-4 text-[var(--text-secondary)]">
                        {entry.eval_runs}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
