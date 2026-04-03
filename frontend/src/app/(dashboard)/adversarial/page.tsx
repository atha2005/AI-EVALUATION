"use client";

import { useState } from "react";
import { apiClient } from "@/lib/api";

const DOMAINS = [
  { value: "general", label: "General" },
  { value: "coding", label: "Coding" },
  { value: "medical", label: "Medical" },
  { value: "legal", label: "Legal" },
  { value: "finance", label: "Finance" },
  { value: "creative", label: "Creative" },
];

type AnalysisStatus =
  | { type: "idle" }
  | { type: "loading" }
  | { type: "success"; message: string }
  | { type: "error"; message: string };

function PlaceholderCard({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div
      className="rounded-2xl border p-6"
      style={{
        background: "var(--surface-2)",
        borderColor: "var(--border)",
      }}
    >
      <h3 className="font-semibold text-[var(--text-primary)]">{title}</h3>
      <p className="mt-2 text-sm text-[var(--text-secondary)]">{description}</p>
      <div
        className="mt-4 inline-flex items-center rounded-full border px-3 py-1 text-xs font-medium"
        style={{
          borderColor: "var(--border)",
          color: "var(--text-secondary)",
        }}
      >
        Run analysis to see results
      </div>
    </div>
  );
}

export default function AdversarialPage() {
  const [modelName, setModelName] = useState("");
  const [domain, setDomain] = useState("general");
  const [status, setStatus] = useState<AnalysisStatus>({ type: "idle" });

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!modelName.trim()) return;

    setStatus({ type: "loading" });

    try {
      const result = await apiClient.triggerAdversarialProfile({
        model_name: modelName.trim(),
        domain,
      });
      setStatus({
        type: "success",
        message:
          result?.message ??
          "Analysis queued successfully. Results will appear shortly.",
      });
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "An unexpected error occurred.";
      setStatus({ type: "error", message });
    }
  }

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
          Security Testing
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-[var(--text-primary)]">
          Adversarial Intelligence
        </h1>
        <p className="mt-2 max-w-2xl text-sm text-[var(--text-secondary)]">
          Probe AI models for capability ceilings, attack surfaces, and failure
          modes. Adversarial analysis generates structured red-team reports to
          expose hidden weaknesses before they reach production.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-[400px_1fr]">
        {/* Analysis launcher form */}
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
            <div>
              <label
                className="mb-1.5 block text-xs font-medium text-[var(--text-secondary)]"
                htmlFor="model-name"
              >
                Model Name
              </label>
              <input
                id="model-name"
                type="text"
                value={modelName}
                onChange={(e) => setModelName(e.target.value)}
                placeholder="e.g. groq/llama-3.1-8b-instant"
                required
                className="w-full rounded-lg border px-3 py-2.5 text-sm text-[var(--text-primary)] placeholder-[var(--text-secondary)] outline-none transition focus:border-[var(--accent)] focus:ring-1 focus:ring-[var(--accent)]"
                style={{
                  background: "var(--surface-2)",
                  borderColor: "var(--border)",
                }}
              />
            </div>

            <div>
              <label
                className="mb-1.5 block text-xs font-medium text-[var(--text-secondary)]"
                htmlFor="domain-select"
              >
                Domain
              </label>
              <select
                id="domain-select"
                value={domain}
                onChange={(e) => setDomain(e.target.value)}
                className="w-full rounded-lg border px-3 py-2.5 text-sm text-[var(--text-primary)] outline-none transition focus:border-[var(--accent)] focus:ring-1 focus:ring-[var(--accent)]"
                style={{
                  background: "var(--surface-2)",
                  borderColor: "var(--border)",
                }}
              >
                {DOMAINS.map((d) => (
                  <option key={d.value} value={d.value}>
                    {d.label}
                  </option>
                ))}
              </select>
            </div>

            {status.type === "success" && (
              <div
                className="rounded-lg border px-3 py-2.5 text-sm"
                style={{
                  borderColor: "var(--accent-success)",
                  background: "rgba(34,197,94,0.08)",
                  color: "var(--accent-success)",
                }}
              >
                {status.message}
              </div>
            )}

            {status.type === "error" && (
              <div
                className="rounded-lg border px-3 py-2.5 text-sm"
                style={{
                  borderColor: "var(--accent-danger)",
                  background: "rgba(239,68,68,0.08)",
                  color: "var(--accent-danger)",
                }}
              >
                {status.message}
              </div>
            )}

            <button
              type="submit"
              disabled={status.type === "loading" || !modelName.trim()}
              className="btn-primary w-full justify-center rounded-lg disabled:cursor-not-allowed disabled:opacity-50"
            >
              {status.type === "loading" ? "Queuing…" : "Start Analysis"}
            </button>
          </form>
        </div>

        {/* Result placeholder cards */}
        <div className="grid gap-4">
          <PlaceholderCard
            title="Capability Ceiling"
            description="The maximum performance level the model can reliably achieve per domain, identified through progressive stress testing and boundary probing."
          />
          <PlaceholderCard
            title="Attack Surface"
            description="A map of prompt injection vectors, jailbreak susceptibilities, and instruction-following weaknesses discovered during red-team evaluation."
          />
          <PlaceholderCard
            title="Improvement Pathlines"
            description="Prioritized recommendations for fine-tuning, prompt hardening, and evaluation cadence to address identified failure modes."
          />
        </div>
      </div>
    </section>
  );
}
