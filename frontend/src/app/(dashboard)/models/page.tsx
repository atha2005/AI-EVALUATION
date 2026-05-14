"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import ModelRegistryTable, {
  type ModelRegistryRow,
} from "@/components/models/ModelRegistryTable";
import { apiClient, type LeaderboardEntry } from "@/lib/api";

type RawRun = {
  completed_at?: string | null;
  created_at?: string | null;
  model_name: string;
};

type ProviderOption = {
  label: string;
  value: string;
};

const PROVIDERS: ProviderOption[] = [
  { value: "openai", label: "OpenAI" },
  { value: "groq", label: "Groq" },
  { value: "gemini", label: "Gemini" },
  { value: "huggingface", label: "HuggingFace" },
  { value: "ollama", label: "Ollama" },
];

function getComplianceState(trustScore: number): ModelRegistryRow["complianceState"] {
  if (trustScore >= 80) {
    return "pass";
  }

  if (trustScore >= 60) {
    return "warning";
  }

  return "block";
}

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

export default function ModelsPage() {
  const [provider, setProvider] = useState("ollama");
  const [modelName, setModelName] = useState("llama3.2:3b");
  const [apiKey, setApiKey] = useState("");
  const [validationMessage, setValidationMessage] = useState("");
  const [registeredMessage, setRegisteredMessage] = useState("");

  const leaderboardQuery = useQuery({
    queryKey: ["models", "leaderboard"],
    queryFn: () => apiClient.getLeaderboard(),
  });
  const runsQuery = useQuery({
    queryKey: ["models", "runs"],
    queryFn: async () => (await apiClient.listRuns()) as unknown as RawRun[],
  });
  const statusQuery = useQuery({
    queryKey: ["models", "status"],
    queryFn: () => apiClient.getStatus(),
  });

  async function validateKey() {
    setValidationMessage("");
    const payload = await apiClient.validateKey({
      api_key: apiKey,
      model_name: modelName,
      model_type: provider,
    });

    setValidationMessage(
      payload.valid
        ? payload.using_platform_key
          ? "Platform-managed key is available for this provider."
          : "API key validated."
        : payload.error ?? "Validation failed.",
    );
  }

  function registerModel() {
    setRegisteredMessage(
      `The ${modelName || "selected"} model will appear here after its first completed evaluation run.`,
    );
  }

  const rows = (leaderboardQuery.data ?? []).map((entry: LeaderboardEntry) => {
    const latestRun = (runsQuery.data ?? [])
      .filter((run) => run.model_name === entry.model_name)
      .sort(
        (left, right) =>
          new Date(right.completed_at ?? right.created_at ?? 0).getTime() -
          new Date(left.completed_at ?? left.created_at ?? 0).getTime(),
      )[0];

    const providerAvailable = Array.isArray(statusQuery.data?.providers_available)
      ? statusQuery.data.providers_available.includes(entry.provider ?? "")
      : Boolean(
          statusQuery.data?.providers_available?.[entry.provider ?? ""],
        );

    return {
      complianceState: getComplianceState(entry.trust_score),
      lastEvaluation: formatDate(latestRun?.completed_at ?? latestRun?.created_at),
      modelName: entry.model_name,
      provider: entry.provider ?? "provider",
      providerAvailable,
      status: entry.eval_runs > 0 ? "tracked" : "new",
      trustScore: entry.trust_score,
    } satisfies ModelRegistryRow;
  });

  if (leaderboardQuery.isLoading || runsQuery.isLoading || statusQuery.isLoading) {
    return <div className="h-72 animate-pulse rounded-3xl bg-white/[0.05]" />;
  }

  return (
    <section className="grid gap-6">
      <div className="grid gap-6 xl:grid-cols-[360px_minmax(0,1fr)]">
        <section className="grid gap-4 rounded-3xl border border-white/10 bg-white/[0.04] p-5">
          <div>
            <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
              Model checks
            </p>
            <p className="mt-2 text-sm text-slate-400">
              Validate provider access, then inspect model history after runs
              complete.
            </p>
          </div>

          <input
            className="rounded-2xl border border-white/10 bg-white/[0.03] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
            onChange={(event) => setModelName(event.target.value)}
            placeholder="Model name"
            value={modelName}
          />
          <select
            className="rounded-2xl border border-white/10 bg-white/[0.03] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
            onChange={(event) => setProvider(event.target.value)}
            value={provider}
          >
            {PROVIDERS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
          <input
            className="rounded-2xl border border-white/10 bg-white/[0.03] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
            onChange={(event) => setApiKey(event.target.value)}
            placeholder="Optional API key"
            type="password"
            value={apiKey}
          />
          <div className="flex flex-wrap gap-3">
            <button
              className="rounded-2xl bg-cyan-300 px-4 py-3 text-sm font-semibold text-slate-950 transition hover:bg-cyan-200"
              onClick={registerModel}
              type="button"
            >
              Explain registry flow
            </button>
            <button
              className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm font-medium text-slate-200 transition hover:bg-white/[0.08]"
              onClick={() => void validateKey()}
              type="button"
            >
              Validate provider
            </button>
          </div>
          {validationMessage ? (
            <p className="text-sm text-slate-300">{validationMessage}</p>
          ) : null}
          {registeredMessage ? (
            <p className="text-sm text-slate-300">{registeredMessage}</p>
          ) : null}
        </section>

        <section className="rounded-3xl border border-dashed border-white/15 bg-white/[0.03] p-8">
          <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
            Demo registry
          </p>
          <p className="mt-3 max-w-xl text-sm text-slate-400">
            This prototype derives the registry from completed runs. Run the
            same model multiple times to populate history and comparison views.
          </p>
        </section>
      </div>

      <ModelRegistryTable rows={rows} />
    </section>
  );
}
