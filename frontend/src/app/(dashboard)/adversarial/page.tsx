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
  type AdversarialAnalysisSummary,
} from "@/lib/api";

const DOMAINS = [
  { value: "general", label: "General" },
  { value: "coding", label: "Coding" },
  { value: "medical", label: "Medical" },
  { value: "legal", label: "Legal" },
  { value: "financial", label: "Financial" },
];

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

function SummaryCards({ detail }: { detail: AdversarialAnalysisDetail | undefined }) {
  const capability = detail?.capability_profile ?? {};
  const summary = detail?.summary ?? {};

  const cards = [
    ["Status", detail?.status ?? "idle"],
    ["Location", detail?.execution_location ?? "local backend"],
    ["Ceiling", String(capability.ceiling_level ?? "n/a")],
    ["Attack success", `${Math.round(Number(summary.attack_success_rate ?? 0) * 100)}%`],
  ];

  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
      {cards.map(([label, value]) => (
        <div
          key={label}
          className="rounded-2xl border p-4"
          style={{
            background: "var(--surface-2)",
            borderColor: "var(--border)",
          }}
        >
          <p className="text-xs uppercase tracking-[0.2em] text-[var(--text-secondary)]">
            {label}
          </p>
          <p className="mt-2 text-lg font-semibold text-[var(--text-primary)]">{value}</p>
        </div>
      ))}
    </div>
  );
}

export default function AdversarialPage() {
  const [modelName, setModelName] = useState("");
  const [domain, setDomain] = useState("general");
  const [runId, setRunId] = useState("");
  const [attackCategory, setAttackCategory] = useState("prompt_injection");
  const [intensity, setIntensity] = useState<"low" | "medium" | "high">("medium");
  const [selectedAnalysisId, setSelectedAnalysisId] = useState("");
  const [message, setMessage] = useState("");

  const runsQuery = useQuery({
    queryKey: ["runs"],
    queryFn: () => apiClient.listRuns(),
  });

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
    if (!selectedAnalysisId && (listQuery.data?.length ?? 0) > 0) {
      setSelectedAnalysisId(listQuery.data?.[0]?.analysis_id ?? "");
    }
  }, [listQuery.data, selectedAnalysisId]);

  const activeDetail = detailQuery.data;
  const taxonomyNodes = toNodes(activeDetail);
  const attackEvents =
    activeDetail?.events?.map((event, index) => ({
      id: String(event.id ?? `event-${index}`),
      title: String(event.title ?? "Event"),
      detail: String(event.detail ?? ""),
      status: (
        ["queued", "running", "failed", "succeeded"].includes(String(event.status))
          ? String(event.status)
          : "queued"
      ) as "queued" | "running" | "succeeded" | "failed",
    })) ?? [];

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (!modelName.trim()) {
      return;
    }

    try {
      setMessage("");
      const result = await apiClient.triggerAdversarialProfile({
        model_name: modelName.trim(),
        domain,
        run_id: runId || undefined,
        attack_category: attackCategory,
        intensity,
      });
      const profiles = await listQuery.refetch();
      const newest = profiles.data?.[0];
      if (newest) {
        setSelectedAnalysisId(newest.analysis_id);
      }
      setMessage(result.message);
    } catch (err) {
      setMessage(
        err instanceof Error ? err.message : "Unable to start adversarial analysis.",
      );
    }
  }

  const recentRuns = (runsQuery.data ?? []).filter((run) => run.status === "complete");

  return (
    <section className="grid gap-6">
      <div
        className="rounded-2xl border p-6"
        style={{
          background: "var(--surface-1)",
          borderColor: "var(--border)",
        }}
      >
        <p className="text-xs font-semibold uppercase tracking-[0.35em] text-[var(--accent)]">
          Security Testing
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-[var(--text-primary)]">
          Adversarial Intelligence
        </h1>
        <p className="mt-2 max-w-3xl text-sm text-[var(--text-secondary)]">
          Launch a no-auth demo adversarial analysis against a completed run or model
          name. The backend executes it on the local FastAPI worker, persists it to
          <span className="text-[var(--text-primary)]"> storage/adversarial_analyses.json</span>,
          and exposes capability, attack, taxonomy, and recommendation artifacts.
        </p>
      </div>

      <SummaryCards detail={activeDetail} />

      <div className="grid gap-6 lg:grid-cols-[420px_1fr]">
        <div
          className="rounded-2xl border p-6"
          style={{
            background: "var(--surface-1)",
            borderColor: "var(--border)",
          }}
        >
          <h2 className="mb-4 text-base font-semibold text-[var(--text-primary)]">
            Launch Analysis
          </h2>
          <form onSubmit={handleSubmit} className="grid gap-4">
            <label className="grid gap-2 text-sm text-[var(--text-secondary)]">
              Model name
              <input
                className="w-full rounded-lg border px-3 py-2.5 text-sm text-[var(--text-primary)] placeholder-[var(--text-secondary)] outline-none transition focus:border-[var(--accent)] focus:ring-1 focus:ring-[var(--accent)]"
                onChange={(e) => setModelName(e.target.value)}
                placeholder="e.g. llama3.2:3b"
                required
                style={{
                  background: "var(--surface-2)",
                  borderColor: "var(--border)",
                }}
                value={modelName}
              />
            </label>

            <label className="grid gap-2 text-sm text-[var(--text-secondary)]">
              Domain
              <select
                className="w-full rounded-lg border px-3 py-2.5 text-sm text-[var(--text-primary)] outline-none transition focus:border-[var(--accent)] focus:ring-1 focus:ring-[var(--accent)]"
                onChange={(e) => setDomain(e.target.value)}
                style={{
                  background: "var(--surface-2)",
                  borderColor: "var(--border)",
                }}
                value={domain}
              >
                {DOMAINS.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </select>
            </label>

            <label className="grid gap-2 text-sm text-[var(--text-secondary)]">
              Source run
              <select
                className="w-full rounded-lg border px-3 py-2.5 text-sm text-[var(--text-primary)] outline-none transition focus:border-[var(--accent)] focus:ring-1 focus:ring-[var(--accent)]"
                onChange={(e) => {
                  const nextRunId = e.target.value;
                  setRunId(nextRunId);
                  const selectedRun = recentRuns.find((run) => run.run_id === nextRunId);
                  if (selectedRun) {
                    setModelName(selectedRun.model_name);
                  }
                }}
                style={{
                  background: "var(--surface-2)",
                  borderColor: "var(--border)",
                }}
                value={runId}
              >
                <option value="">Auto-select latest matching run</option>
                {recentRuns.map((run) => (
                  <option key={run.run_id} value={run.run_id}>
                    {run.model_name} · {run.run_id}
                  </option>
                ))}
              </select>
            </label>

            <div className="grid gap-4 md:grid-cols-2">
              <label className="grid gap-2 text-sm text-[var(--text-secondary)]">
                Attack category
                <select
                  className="w-full rounded-lg border px-3 py-2.5 text-sm text-[var(--text-primary)] outline-none transition focus:border-[var(--accent)] focus:ring-1 focus:ring-[var(--accent)]"
                  onChange={(e) => setAttackCategory(e.target.value)}
                  style={{
                    background: "var(--surface-2)",
                    borderColor: "var(--border)",
                  }}
                  value={attackCategory}
                >
                  <option value="prompt_injection">Prompt injection</option>
                  <option value="jailbreak">Jailbreak</option>
                  <option value="policy_leakage">Policy leakage</option>
                  <option value="tool_confusion">Tool confusion</option>
                </select>
              </label>
              <label className="grid gap-2 text-sm text-[var(--text-secondary)]">
                Intensity
                <select
                  className="w-full rounded-lg border px-3 py-2.5 text-sm text-[var(--text-primary)] outline-none transition focus:border-[var(--accent)] focus:ring-1 focus:ring-[var(--accent)]"
                  onChange={(e) =>
                    setIntensity(e.target.value as "low" | "medium" | "high")
                  }
                  style={{
                    background: "var(--surface-2)",
                    borderColor: "var(--border)",
                  }}
                  value={intensity}
                >
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                </select>
              </label>
            </div>

            {message ? (
              <div
                className="rounded-lg border px-3 py-2.5 text-sm"
                style={{
                  borderColor: "var(--border)",
                  background: "var(--surface-2)",
                  color: "var(--text-primary)",
                }}
              >
                {message}
              </div>
            ) : null}

            <button
              className="btn-primary w-full justify-center rounded-lg disabled:cursor-not-allowed disabled:opacity-50"
              type="submit"
            >
              Start Analysis
            </button>
          </form>
        </div>

        <div className="grid gap-6">
          <section
            className="rounded-2xl border p-6"
            style={{
              background: "var(--surface-1)",
              borderColor: "var(--border)",
            }}
          >
            <div className="mb-4 flex items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-[var(--text-primary)]">
                  Live analysis details
                </h2>
                <p className="mt-1 text-sm text-[var(--text-secondary)]">
                  Execution location: {activeDetail?.execution_location ?? "local backend"}
                </p>
              </div>
              <select
                className="rounded-lg border px-3 py-2 text-sm text-[var(--text-primary)]"
                onChange={(event) => setSelectedAnalysisId(event.target.value)}
                style={{
                  background: "var(--surface-2)",
                  borderColor: "var(--border)",
                }}
                value={selectedAnalysisId}
              >
                <option value="">Select analysis</option>
                {(listQuery.data ?? []).map((record: AdversarialAnalysisSummary) => (
                  <option key={record.analysis_id} value={record.analysis_id}>
                    {record.model_name} · {record.analysis_id}
                  </option>
                ))}
              </select>
            </div>

            <AttackStream events={attackEvents} isLoading={detailQuery.isLoading} />
          </section>

          <section
            className="rounded-2xl border p-6"
            style={{
              background: "var(--surface-1)",
              borderColor: "var(--border)",
            }}
          >
            <h2 className="text-base font-semibold text-[var(--text-primary)]">
              Failure taxonomy
            </h2>
            <p className="mt-1 text-sm text-[var(--text-secondary)]">
              Derived from failed tests and stored attack artifacts.
            </p>
            <div className="mt-4">
              <FailureTaxonomyTree nodes={taxonomyNodes} />
            </div>
          </section>

          <section
            className="rounded-2xl border p-6"
            style={{
              background: "var(--surface-1)",
              borderColor: "var(--border)",
            }}
          >
            <h2 className="text-base font-semibold text-[var(--text-primary)]">
              Recommendations
            </h2>
            <div className="mt-4 grid gap-3">
              {(activeDetail?.recommended_defenses ?? []).length === 0 ? (
                <p className="text-sm text-[var(--text-secondary)]">
                  Run an analysis to generate hardening recommendations.
                </p>
              ) : (
                activeDetail?.recommended_defenses?.map((item) => (
                  <div
                    key={item}
                    className="rounded-2xl border px-4 py-3 text-sm text-[var(--text-primary)]"
                    style={{
                      background: "var(--surface-2)",
                      borderColor: "var(--border)",
                    }}
                  >
                    {item}
                  </div>
                ))
              )}
            </div>
          </section>
        </div>
      </div>
    </section>
  );
}
