"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";

import ModelCard from "@/components/models/ModelCard";
import { apiClient, type LeaderboardEntry } from "@/lib/api";

type RawRun = {
  completed_at?: string | null;
  created_at?: string | null;
  model_name: string;
  summary_metrics?: Record<string, unknown>;
  run_id: string;
};

type ModelDetailPageProps = {
  params: {
    model_id: string;
  };
};

function formatDate(value: string | null | undefined) {
  if (!value) {
    return "No runs yet";
  }

  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(new Date(value));
}

export default function ModelDetailPage({ params }: ModelDetailPageProps) {
  const modelName = decodeURIComponent(params.model_id);
  const leaderboardQuery = useQuery({
    queryKey: ["models", "leaderboard", modelName],
    queryFn: () => apiClient.getLeaderboard(),
  });
  const runsQuery = useQuery({
    queryKey: ["models", "runs", modelName],
    queryFn: async () => (await apiClient.listRuns()) as unknown as RawRun[],
  });

  if (leaderboardQuery.isLoading || runsQuery.isLoading) {
    return <div className="h-72 animate-pulse rounded-3xl bg-white/[0.05]" />;
  }

  const entry = (leaderboardQuery.data ?? []).find(
    (item: LeaderboardEntry) => item.model_name === modelName,
  );
  const runs = (runsQuery.data ?? [])
    .filter((run) => run.model_name === modelName)
    .sort(
      (left, right) =>
        new Date(right.completed_at ?? right.created_at ?? 0).getTime() -
        new Date(left.completed_at ?? left.created_at ?? 0).getTime(),
    );
  const latestRun = runs[0];
  const latestMetrics = latestRun?.summary_metrics ?? {};

  return (
    <section className="grid gap-6">
      <ModelCard
        costLabel={`${Math.round((latestMetrics.avg_latency_ms as number | undefined) ?? 0)} ms avg latency proxy`}
        historyCount={runs.length}
        lastEvaluation={formatDate(latestRun?.completed_at ?? latestRun?.created_at)}
        modelName={modelName}
        provider={entry?.provider ?? "provider"}
        providerAvailable={true}
        status={runs.length > 0 ? "tracked" : "new"}
        trustScore={entry?.trust_score ?? 0}
      />

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
        <section className="grid gap-4 rounded-3xl border border-white/10 bg-white/[0.04] p-5">
          <div>
            <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
              History
            </p>
            <p className="mt-2 text-sm text-slate-400">
              Recent evaluations and version-comparison hooks for this model.
            </p>
          </div>
          <div className="grid gap-3">
            {runs.map((run) => (
              <article
                key={run.run_id}
                className="rounded-2xl border border-white/10 bg-white/[0.03] p-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="text-sm font-medium text-white">{run.run_id}</p>
                    <p className="mt-1 text-sm text-slate-400">
                      {formatDate(run.completed_at ?? run.created_at)}
                    </p>
                  </div>
                  <Link
                    className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-2 text-sm font-medium text-slate-200 transition hover:bg-white/[0.08]"
                    href={`/runs/${run.run_id}`}
                  >
                    Open run
                  </Link>
                </div>
              </article>
            ))}
          </div>
        </section>

        <div className="grid gap-6">
          <section className="rounded-3xl border border-white/10 bg-white/[0.04] p-5">
            <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
              Version comparison hooks
            </p>
            <p className="mt-2 text-sm text-slate-400">
              Compare recent runs, provider revisions, and deployment variants
              once the backend diff endpoints land.
            </p>
            <div className="mt-4 flex flex-wrap gap-3">
              <button
                className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm font-medium text-slate-200 transition hover:bg-white/[0.08]"
                type="button"
              >
                Compare latest two
              </button>
              <button
                className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm font-medium text-slate-200 transition hover:bg-white/[0.08]"
                type="button"
              >
                View version diff
              </button>
            </div>
          </section>

          <section className="rounded-3xl border border-dashed border-white/15 bg-white/[0.03] p-8">
            <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
              Artifact upload placeholder
            </p>
            <p className="mt-3 text-sm text-slate-400">
              Model cards, benchmark bundles, and release attachments will plug
              into MinIO or S3 later in the track.
            </p>
          </section>
        </div>
      </div>
    </section>
  );
}
