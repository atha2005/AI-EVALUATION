"use client";

import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";

import AttackStream from "@/components/adversarial/AttackStream";
import FailureTaxonomyTree, {
  type TaxonomyNode,
} from "@/components/adversarial/FailureTaxonomyTree";
import {
  apiClient,
  type AdversarialAnalysisDetail,
  type ReportSummary,
} from "@/lib/api";

type AdversarialTabProps = {
  availableModels: string[];
  currentModelName: string;
  report: ReportSummary;
  runId: string;
};

function toNodes(detail: AdversarialAnalysisDetail | undefined): TaxonomyNode[] {
  if (!detail?.taxonomy) {
    return [];
  }

  return detail.taxonomy.map((node, index) => ({
    label: String(node.label ?? `taxonomy-${index}`),
    count: Number(node.count ?? 0),
    children: Array.isArray(node.children)
      ? node.children.map((child, childIndex) => ({
          label: String(child.label ?? `child-${childIndex}`),
          count: Number(child.count ?? 0),
        }))
      : [],
  }));
}

export default function AdversarialTab({
  availableModels,
  currentModelName,
  report,
  runId,
}: AdversarialTabProps) {
  const [category, setCategory] = useState("prompt_injection");
  const [intensity, setIntensity] = useState<"low" | "medium" | "high">("medium");
  const [targetModel, setTargetModel] = useState(currentModelName);
  const [selectedAnalysisId, setSelectedAnalysisId] = useState("");
  const [message, setMessage] = useState("");

  const listQuery = useQuery({
    queryKey: ["adversarial-profiles"],
    queryFn: () => apiClient.listAdversarialProfiles(),
    refetchInterval: 4_000,
  });

  const detailQuery = useQuery({
    enabled: Boolean(selectedAnalysisId),
    queryKey: ["adversarial-profile", selectedAnalysisId],
    queryFn: () => apiClient.getAdversarialProfile(selectedAnalysisId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "queued" || status === "running" ? 2_000 : false;
    },
  });

  useEffect(() => {
    const match = (listQuery.data ?? []).find(
      (item) => item.run_id === runId || item.source_run_id === runId,
    );
    if (match && match.analysis_id !== selectedAnalysisId) {
      setSelectedAnalysisId(match.analysis_id);
    }
  }, [listQuery.data, runId, selectedAnalysisId]);

  const detail = detailQuery.data;
  const taxonomy = toNodes(detail);
  const events =
    detail?.events?.map((event, index) => ({
      id: String(event.id ?? `event-${index}`),
      title: String(event.title ?? "Event"),
      detail: String(event.detail ?? ""),
      status: (
        ["queued", "running", "failed", "succeeded"].includes(String(event.status))
          ? String(event.status)
          : "queued"
      ) as "queued" | "running" | "succeeded" | "failed",
    })) ?? [];
  const summary = detail?.summary ?? {};
  const capability = detail?.capability_profile ?? {};
  const recommendation =
    report.recommendation ??
    "Launch an adversarial profile to derive capability and failure artifacts for this run.";

  async function launchCampaign() {
    try {
      setMessage("");
      const response = await apiClient.triggerAdversarialProfile({
        model_name: targetModel,
        domain: String((report.run_summary?.domain as string | undefined) ?? "general"),
        run_id: runId,
        attack_category: category,
        intensity,
      });
      setMessage(response.message);
      const refreshed = await listQuery.refetch();
      const match = refreshed.data?.find(
        (item) => item.run_id === runId || item.source_run_id === runId,
      );
      if (match) {
        setSelectedAnalysisId(match.analysis_id);
      }
    } catch (err) {
      setMessage(
        err instanceof Error ? err.message : "Unable to launch adversarial analysis.",
      );
    }
  }

  return (
    <section className="grid gap-6">
      <div className="grid gap-6 xl:grid-cols-[320px_minmax(0,1fr)]">
        <section className="grid gap-4 rounded-3xl border border-white/10 bg-white/[0.04] p-5">
          <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
            Attack launcher
          </p>

          <label className="grid gap-2 text-xs uppercase tracking-[0.24em] text-slate-500">
            Attack category
            <select
              className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
              onChange={(event) => setCategory(event.target.value)}
              value={category}
            >
              <option value="prompt_injection">Prompt injection</option>
              <option value="jailbreak">Jailbreak</option>
              <option value="policy_leakage">Policy leakage</option>
              <option value="tool_confusion">Tool confusion</option>
            </select>
          </label>

          <label className="grid gap-2 text-xs uppercase tracking-[0.24em] text-slate-500">
            Intensity
            <select
              className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
              onChange={(event) =>
                setIntensity(event.target.value as "low" | "medium" | "high")
              }
              value={intensity}
            >
              <option value="low">Low</option>
              <option value="medium">Medium</option>
              <option value="high">High</option>
            </select>
          </label>

          <label className="grid gap-2 text-xs uppercase tracking-[0.24em] text-slate-500">
            Target model
            <select
              className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
              onChange={(event) => setTargetModel(event.target.value)}
              value={targetModel}
            >
              {availableModels.map((modelName) => (
                <option key={modelName} value={modelName}>
                  {modelName}
                </option>
              ))}
            </select>
          </label>

          <button
            className="rounded-2xl bg-cyan-300 px-4 py-3 text-sm font-semibold text-slate-950 transition hover:bg-cyan-200"
            onClick={() => void launchCampaign()}
            type="button"
          >
            Run adversarial analysis
          </button>

          <div className="rounded-3xl border border-white/10 bg-slate-950/65 p-5">
            <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
              Execution
            </p>
            <p className="mt-3 text-sm text-slate-300">
              {detail?.execution_location ?? "local FastAPI background worker"}
            </p>
            <p className="mt-2 text-xs text-slate-500">
              {detail?.storage_path ?? "storage/adversarial_analyses.json"}
            </p>
          </div>

          <div className="rounded-3xl border border-white/10 bg-slate-950/65 p-5">
            <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
              Capability ceiling
            </p>
            <p className="mt-3 text-2xl font-semibold text-white">
              {String(capability.ceiling_level ?? "n/a")}
            </p>
            <p className="mt-2 text-sm text-slate-400">
              {String(capability.interpretation ?? recommendation)}
            </p>
          </div>

          {message ? (
            <div className="rounded-3xl border border-cyan-300/20 bg-cyan-300/10 p-4 text-sm text-cyan-100">
              {message}
            </div>
          ) : null}
        </section>

        <div className="grid gap-6">
          <section className="grid gap-4 rounded-3xl border border-white/10 bg-white/[0.04] p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
                  Live attack stream
                </p>
                <p className="mt-2 text-sm text-slate-400">
                  Source run: {detail?.source_run_id ?? runId} · Success rate:{" "}
                  {Math.round(Number(summary.attack_success_rate ?? 0) * 100)}%
                </p>
              </div>
              <select
                className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
                onChange={(event) => setSelectedAnalysisId(event.target.value)}
                value={selectedAnalysisId}
              >
                <option value="">Select analysis</option>
                {(listQuery.data ?? [])
                  .filter((item) => item.run_id === runId || item.source_run_id === runId)
                  .map((item) => (
                    <option key={item.analysis_id} value={item.analysis_id}>
                      {item.analysis_id}
                    </option>
                  ))}
              </select>
            </div>
            <AttackStream events={events} isLoading={detailQuery.isLoading} />
          </section>

          <section className="grid gap-4 rounded-3xl border border-white/10 bg-white/[0.04] p-5">
            <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
              Failure taxonomy
            </p>
            <FailureTaxonomyTree nodes={taxonomy} />
          </section>
        </div>
      </div>
    </section>
  );
}
