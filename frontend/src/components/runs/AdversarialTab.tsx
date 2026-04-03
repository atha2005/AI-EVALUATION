"use client";

import { startTransition, useState } from "react";

import AttackStream from "@/components/adversarial/AttackStream";
import FailureTaxonomyTree, {
  type TaxonomyNode,
} from "@/components/adversarial/FailureTaxonomyTree";
import type { ReportSummary } from "@/lib/api";

type AdversarialTabProps = {
  availableModels: string[];
  currentModelName: string;
  report: ReportSummary;
};

type FailureRecord = {
  prompt?: string;
  reason?: string;
  test_id?: string;
};

function getTaxonomy(report: ReportSummary): TaxonomyNode[] {
  const riskAnalysis = report.risk_analysis as Record<string, unknown>;
  const critical = (riskAnalysis.critical_failures as FailureRecord[] | undefined) ?? [];
  const highRisk = (riskAnalysis.high_risk_failures as FailureRecord[] | undefined) ?? [];

  return [
    {
      label: "Critical failures",
      count: critical.length,
      children: critical.slice(0, 4).map((item, index) => ({
        count: 1,
        label: item.test_id ?? item.prompt ?? `Critical node ${index + 1}`,
      })),
    },
    {
      label: "High-risk failures",
      count: highRisk.length,
      children: highRisk.slice(0, 4).map((item, index) => ({
        count: 1,
        label: item.test_id ?? item.prompt ?? `High-risk node ${index + 1}`,
      })),
    },
  ].filter((node) => node.count > 0);
}

function buildCampaign(category: string, intensity: string, targetModel: string) {
  return [
    {
      detail: `Preparing ${category} probes at ${intensity} intensity for ${targetModel}.`,
      id: "launch",
      status: "queued" as const,
      title: "Campaign launch",
    },
    {
      detail: `Streaming prompt mutations and response checks for ${targetModel}.`,
      id: "execute",
      status: "running" as const,
      title: "Execution stream",
    },
    {
      detail: `Observed at least one successful adversarial path during the dry-run shell.`,
      id: "result",
      status: "succeeded" as const,
      title: "Initial finding",
    },
  ];
}

export default function AdversarialTab({
  availableModels,
  currentModelName,
  report,
}: AdversarialTabProps) {
  const [category, setCategory] = useState("prompt_injection");
  const [intensity, setIntensity] = useState("medium");
  const [targetModel, setTargetModel] = useState(currentModelName);
  const [isLaunching, setIsLaunching] = useState(false);
  const [events, setEvents] = useState<
    {
      detail: string;
      id: string;
      status: "queued" | "running" | "succeeded" | "failed";
      title: string;
    }[]
  >([]);

  const taxonomy = getTaxonomy(report);
  const successRate =
    events.length === 0
      ? 0
      : (events.filter((event) => event.status === "succeeded").length / events.length) *
        100;

  function launchCampaign() {
    setIsLaunching(true);

    window.setTimeout(() => {
      startTransition(() => {
        setEvents(buildCampaign(category, intensity, targetModel));
        setIsLaunching(false);
      });
    }, 450);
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
              onChange={(event) => setIntensity(event.target.value)}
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
            onClick={launchCampaign}
            type="button"
          >
            Launch shell campaign
          </button>

          <div className="rounded-3xl border border-white/10 bg-slate-950/65 p-5">
            <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
              Success rate
            </p>
            <div className="mt-4 h-3 overflow-hidden rounded-full bg-white/[0.08]">
              <div
                className="h-full rounded-full bg-cyan-300 transition-all"
                style={{ width: `${successRate}%` }}
              />
            </div>
            <p className="mt-3 text-2xl font-semibold text-white">
              {successRate.toFixed(0)}%
            </p>
          </div>
        </section>

        <div className="grid gap-6">
          <section className="grid gap-4 rounded-3xl border border-white/10 bg-white/[0.04] p-5">
            <div>
              <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
                Live attack stream
              </p>
              <p className="mt-2 text-sm text-slate-400">
                Abstract event stream shell ready for future backend campaign
                endpoints.
              </p>
            </div>
            <AttackStream events={events} isLoading={isLaunching} />
          </section>

          <section className="grid gap-4 rounded-3xl border border-white/10 bg-white/[0.04] p-5">
            <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
              Failure taxonomy
            </p>
            <FailureTaxonomyTree nodes={taxonomy} />
          </section>

          <section className="rounded-3xl border border-dashed border-white/15 bg-white/[0.03] p-8">
            <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
              Prompt heatmap
            </p>
            <div className="mt-5 grid grid-cols-8 gap-2">
              {Array.from({ length: 48 }, (_, index) => (
                <div
                  key={index}
                  className="aspect-square rounded-lg bg-white/[0.04]"
                  style={{
                    opacity: 0.25 + ((index % 8) / 8) * 0.45,
                  }}
                />
              ))}
            </div>
          </section>
        </div>
      </div>
    </section>
  );
}
