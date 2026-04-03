"use client";

import { useEffect } from "react";

import { useQuery } from "@tanstack/react-query";
import { useOrganization } from "@clerk/nextjs";
import { useRouter } from "next/navigation";

import RunHistoryTable from "@/components/runs/RunHistoryTable";
import RunProgressPanel from "@/components/runs/RunProgressPanel";
import useRunProgress from "@/hooks/useRunProgress";
import { apiClient } from "@/lib/api";

export default function RunsPage() {
  const router = useRouter();
  const { organization } = useOrganization();
  const runsQuery = useQuery({
    queryKey: ["runs", "history"],
    queryFn: () => apiClient.listRuns(),
  });
  const activeRun =
    runsQuery.data?.find(
      (run) => run.status !== "complete" && run.status !== "failed",
    ) ?? null;
  const progressState = useRunProgress(activeRun?.run_id, organization?.id);

  useEffect(() => {
    if (progressState.progress?.status === "complete") {
      router.replace(`/runs/${progressState.progress.run_id}`);
    }
  }, [progressState.progress, router]);

  return (
    <section className="grid gap-6">
      <div className="rounded-3xl border border-white/10 bg-white/[0.04] p-6">
        <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
          Run history
        </p>
        <h1 className="mt-3 text-3xl font-semibold text-white">
          Evaluation runs
        </h1>
        <p className="mt-2 max-w-2xl text-sm text-slate-400">
          Review prior evaluations, narrow them by outcome, and jump into the
          detailed run views.
        </p>
      </div>

      {runsQuery.isLoading ? (
        <div className="grid gap-4">
          <div className="h-20 animate-pulse rounded-3xl bg-white/[0.05]" />
          <div className="h-96 animate-pulse rounded-3xl bg-white/[0.05]" />
        </div>
      ) : null}

      {runsQuery.isError ? (
        <div className="rounded-3xl border border-rose-400/20 bg-rose-400/10 p-8 text-sm text-rose-100">
          Unable to load the run history. Refresh once the API is reachable.
        </div>
      ) : null}

      {progressState.progress ? (
        <RunProgressPanel
          connectionState={progressState.connectionState}
          progress={progressState.progress}
          retryCount={progressState.retryCount}
        />
      ) : null}

      {runsQuery.data ? <RunHistoryTable runs={runsQuery.data} /> : null}
    </section>
  );
}
