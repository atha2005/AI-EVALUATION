"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

import { apiClient } from "@/lib/api";
import { DEMO_MODE } from "@/lib/demo-mode";

const PROVIDERS = [
  {
    value: "groq",
    label: "Groq",
    helper: "Uses the platform key when configured on the backend.",
    needsKey: false,
  },
  {
    value: "gemini",
    label: "Gemini",
    helper: "Uses the platform key when configured on the backend.",
    needsKey: false,
  },
  {
    value: "openai",
    label: "OpenAI",
    helper: "Uses the platform key when configured on the backend.",
    needsKey: false,
  },
  {
    value: "huggingface",
    label: "HuggingFace",
    helper: "Requires your HuggingFace token.",
    needsKey: true,
  },
  {
    value: "ollama",
    label: "Ollama",
    helper: "Best option for a no-auth local demo.",
    needsKey: false,
  },
] as const;

type Provider = (typeof PROVIDERS)[number]["value"];

const DOMAINS = [
  { value: "general", label: "General" },
  { value: "coding", label: "Coding" },
  { value: "medical", label: "Medical" },
  { value: "legal", label: "Legal" },
  { value: "financial", label: "Financial" },
  { value: "education", label: "Education" },
  { value: "customer_support", label: "Customer Support" },
];

const EVAL_MODES = [
  {
    value: "fast",
    label: "Fast",
    description: "Quick smoke test for a working prototype.",
  },
  {
    value: "balanced",
    label: "Balanced",
    description: "Recommended default for a realistic demo run.",
  },
  {
    value: "thorough",
    label: "Thorough",
    description: "Largest evaluation sweep for a deeper review.",
  },
] as const;

type EvalMode = (typeof EVAL_MODES)[number]["value"];

type FormState = {
  apiKey: string;
  baseUrl: string;
  domain: string;
  evalMode: EvalMode;
  modelName: string;
  provider: Provider;
};

type SubmitState =
  | { type: "idle" }
  | { type: "loading" }
  | { type: "error"; message: string };

function StepIndicator({
  step,
  current,
}: {
  step: number;
  current: number;
}) {
  const done = current > step;
  const active = current === step;

  return (
    <div className="flex items-center gap-2">
      <div
        className={`flex h-8 w-8 items-center justify-center rounded-full border text-xs font-bold transition-colors ${
          done
            ? "border-[var(--accent-success)] bg-[var(--accent-success)] text-white"
            : active
              ? "border-[var(--accent)] bg-[var(--accent)] text-white"
              : "border-[var(--border)] bg-[var(--surface-2)] text-[var(--text-secondary)]"
        }`}
      >
        {done ? "OK" : step}
      </div>
      <span
        className={`text-sm font-medium ${active ? "text-[var(--text-primary)]" : "text-[var(--text-secondary)]"}`}
      >
        {step === 1 ? "Model" : step === 2 ? "Config" : "Review"}
      </span>
    </div>
  );
}

export default function NewRunPage() {
  const router = useRouter();
  const [step, setStep] = useState(1);
  const [form, setForm] = useState<FormState>({
    provider: "ollama",
    modelName: "llama3.2:3b",
    apiKey: "",
    baseUrl: "http://localhost:11434",
    domain: "general",
    evalMode: "balanced",
  });
  const [submitState, setSubmitState] = useState<SubmitState>({
    type: "idle",
  });

  const selectedProvider = PROVIDERS.find((item) => item.value === form.provider)!;
  const showBaseUrl = form.provider === "ollama";

  function updateForm(patch: Partial<FormState>) {
    setForm((previous) => ({ ...previous, ...patch }));
  }

  function canProceedStep1() {
    if (!form.modelName.trim()) {
      return false;
    }

    if (selectedProvider.needsKey && form.apiKey.trim().length < 10) {
      return false;
    }

    if (showBaseUrl && !form.baseUrl.trim()) {
      return false;
    }

    return true;
  }

  async function handleSubmit() {
    setSubmitState({ type: "loading" });

    try {
      const result = await apiClient.createRun({
        model_type: form.provider,
        model_name: form.modelName.trim(),
        domain: form.domain,
        eval_mode: form.evalMode,
        api_key: form.apiKey.trim() || undefined,
        base_url: showBaseUrl ? form.baseUrl.trim() : undefined,
      });

      router.push(`/runs/${result.run_id}`);
    } catch (error) {
      setSubmitState({
        type: "error",
        message:
          error instanceof Error
            ? error.message
            : "Failed to start the evaluation.",
      });
    }
  }

  return (
    <section className="grid gap-6">
      <div
        className="rounded-2xl border p-6"
        style={{ background: "var(--surface-1)", borderColor: "var(--border)" }}
      >
        <p className="text-xs font-semibold uppercase tracking-[0.35em] text-[var(--accent)]">
          New Evaluation
        </p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-[var(--text-primary)]">
          Run Evaluation
        </h1>
        <p className="mt-2 text-sm text-[var(--text-secondary)]">
          {DEMO_MODE
            ? "This demo mode talks to the public backend endpoints directly."
            : "Configure your model and evaluation settings in three steps."}
        </p>
      </div>

      <div
        className="flex items-center gap-6 rounded-2xl border p-4"
        style={{ background: "var(--surface-1)", borderColor: "var(--border)" }}
      >
        <StepIndicator step={1} current={step} />
        <div className="h-px flex-1" style={{ background: "var(--border)" }} />
        <StepIndicator step={2} current={step} />
        <div className="h-px flex-1" style={{ background: "var(--border)" }} />
        <StepIndicator step={3} current={step} />
      </div>

      {step === 1 ? (
        <div
          className="rounded-2xl border p-6"
          style={{
            background: "var(--surface-1)",
            borderColor: "var(--border)",
          }}
        >
          <h2 className="mb-5 text-lg font-semibold text-[var(--text-primary)]">
            Step 1: Select Model
          </h2>

          <div className="mb-5">
            <p className="mb-3 text-xs font-medium uppercase tracking-wider text-[var(--text-secondary)]">
              Provider
            </p>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
              {PROVIDERS.map((provider) => (
                <button
                  key={provider.value}
                  type="button"
                  onClick={() =>
                    updateForm({
                      provider: provider.value,
                      apiKey: "",
                      modelName:
                        provider.value === "ollama"
                          ? "llama3.2:3b"
                          : provider.value === "groq"
                            ? "llama-3.3-70b-versatile"
                            : provider.value === "gemini"
                              ? "gemini-2.5-flash"
                              : provider.value === "openai"
                                ? "gpt-4o-mini"
                                : "",
                    })
                  }
                  className={`rounded-xl border px-4 py-3 text-left text-sm font-medium transition ${
                    form.provider === provider.value
                      ? "border-[var(--accent)] bg-[var(--accent)]/10 text-[var(--accent)]"
                      : "border-[var(--border)] bg-[var(--surface-2)] text-[var(--text-secondary)] hover:border-[var(--accent)]/50"
                  }`}
                >
                  <div>{provider.label}</div>
                  <div className="mt-1 text-xs opacity-80">{provider.helper}</div>
                </button>
              ))}
            </div>
          </div>

          <div className="mb-5">
            <label
              htmlFor="model-name"
              className="mb-1.5 block text-xs font-medium text-[var(--text-secondary)]"
            >
              Model Name
            </label>
            <input
              id="model-name"
              type="text"
              value={form.modelName}
              onChange={(event) => updateForm({ modelName: event.target.value })}
              placeholder="llama3.2:3b"
              className="w-full rounded-lg border px-3 py-2.5 text-sm text-[var(--text-primary)] placeholder-[var(--text-secondary)] outline-none transition focus:border-[var(--accent)] focus:ring-1 focus:ring-[var(--accent)]"
              style={{
                background: "var(--surface-2)",
                borderColor: "var(--border)",
              }}
            />
          </div>

          {selectedProvider.needsKey ? (
            <div className="mb-5">
              <label
                htmlFor="api-key"
                className="mb-1.5 block text-xs font-medium text-[var(--text-secondary)]"
              >
                API Key
              </label>
              <input
                id="api-key"
                type="password"
                value={form.apiKey}
                onChange={(event) => updateForm({ apiKey: event.target.value })}
                placeholder="hf_..."
                className="w-full rounded-lg border px-3 py-2.5 text-sm text-[var(--text-primary)] placeholder-[var(--text-secondary)] outline-none transition focus:border-[var(--accent)] focus:ring-1 focus:ring-[var(--accent)]"
                style={{
                  background: "var(--surface-2)",
                  borderColor: "var(--border)",
                }}
              />
            </div>
          ) : null}

          {showBaseUrl ? (
            <div className="mb-5">
              <label
                htmlFor="base-url"
                className="mb-1.5 block text-xs font-medium text-[var(--text-secondary)]"
              >
                Base URL
              </label>
              <input
                id="base-url"
                type="text"
                value={form.baseUrl}
                onChange={(event) => updateForm({ baseUrl: event.target.value })}
                placeholder="http://localhost:11434"
                className="w-full rounded-lg border px-3 py-2.5 text-sm text-[var(--text-primary)] placeholder-[var(--text-secondary)] outline-none transition focus:border-[var(--accent)] focus:ring-1 focus:ring-[var(--accent)]"
                style={{
                  background: "var(--surface-2)",
                  borderColor: "var(--border)",
                }}
              />
            </div>
          ) : null}

          <button
            type="button"
            disabled={!canProceedStep1()}
            onClick={() => setStep(2)}
            className="btn-primary disabled:cursor-not-allowed disabled:opacity-50"
          >
            Continue
          </button>
        </div>
      ) : null}

      {step === 2 ? (
        <div
          className="rounded-2xl border p-6"
          style={{
            background: "var(--surface-1)",
            borderColor: "var(--border)",
          }}
        >
          <h2 className="mb-5 text-lg font-semibold text-[var(--text-primary)]">
            Step 2: Evaluation Setup
          </h2>

          <div className="grid gap-5 md:grid-cols-2">
            <label className="grid gap-2">
              <span className="text-xs font-medium uppercase tracking-wider text-[var(--text-secondary)]">
                Domain
              </span>
              <select
                value={form.domain}
                onChange={(event) => updateForm({ domain: event.target.value })}
                className="rounded-lg border px-3 py-2.5 text-sm text-[var(--text-primary)] outline-none transition focus:border-[var(--accent)] focus:ring-1 focus:ring-[var(--accent)]"
                style={{
                  background: "var(--surface-2)",
                  borderColor: "var(--border)",
                }}
              >
                {DOMAINS.map((domain) => (
                  <option key={domain.value} value={domain.value}>
                    {domain.label}
                  </option>
                ))}
              </select>
            </label>

            <label className="grid gap-2">
              <span className="text-xs font-medium uppercase tracking-wider text-[var(--text-secondary)]">
                Evaluation Mode
              </span>
              <select
                value={form.evalMode}
                onChange={(event) =>
                  updateForm({ evalMode: event.target.value as EvalMode })
                }
                className="rounded-lg border px-3 py-2.5 text-sm text-[var(--text-primary)] outline-none transition focus:border-[var(--accent)] focus:ring-1 focus:ring-[var(--accent)]"
                style={{
                  background: "var(--surface-2)",
                  borderColor: "var(--border)",
                }}
              >
                {EVAL_MODES.map((mode) => (
                  <option key={mode.value} value={mode.value}>
                    {mode.label}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="mt-5 grid gap-3">
            {EVAL_MODES.map((mode) => (
              <div
                key={mode.value}
                className="rounded-2xl border px-4 py-3 text-sm"
                style={{
                  background:
                    form.evalMode === mode.value
                      ? "rgba(79,110,247,0.08)"
                      : "var(--surface-2)",
                  borderColor:
                    form.evalMode === mode.value
                      ? "rgba(79,110,247,0.5)"
                      : "var(--border)",
                }}
              >
                <div className="font-medium text-[var(--text-primary)]">
                  {mode.label}
                </div>
                <div className="mt-1 text-[var(--text-secondary)]">
                  {mode.description}
                </div>
              </div>
            ))}
          </div>

          <div className="mt-6 flex gap-3">
            <button
              type="button"
              onClick={() => setStep(1)}
              className="btn-secondary"
            >
              Back
            </button>
            <button
              type="button"
              onClick={() => setStep(3)}
              className="btn-primary"
            >
              Review
            </button>
          </div>
        </div>
      ) : null}

      {step === 3 ? (
        <div
          className="rounded-2xl border p-6"
          style={{
            background: "var(--surface-1)",
            borderColor: "var(--border)",
          }}
        >
          <h2 className="mb-5 text-lg font-semibold text-[var(--text-primary)]">
            Step 3: Review and Launch
          </h2>

          <div className="grid gap-3 rounded-2xl border border-white/10 bg-white/[0.03] p-5 text-sm text-slate-300">
            <div className="flex items-center justify-between gap-4">
              <span>Provider</span>
              <span className="font-medium text-white">{selectedProvider.label}</span>
            </div>
            <div className="flex items-center justify-between gap-4">
              <span>Model</span>
              <span className="font-medium text-white">{form.modelName}</span>
            </div>
            <div className="flex items-center justify-between gap-4">
              <span>Domain</span>
              <span className="font-medium text-white">{form.domain}</span>
            </div>
            <div className="flex items-center justify-between gap-4">
              <span>Mode</span>
              <span className="font-medium text-white">{form.evalMode}</span>
            </div>
            {showBaseUrl ? (
              <div className="flex items-center justify-between gap-4">
                <span>Base URL</span>
                <span className="font-medium text-white">{form.baseUrl}</span>
              </div>
            ) : null}
          </div>

          {submitState.type === "error" ? (
            <div className="mt-5 rounded-2xl border border-rose-400/20 bg-rose-400/10 px-4 py-3 text-sm text-rose-100">
              {submitState.message}
            </div>
          ) : null}

          <div className="mt-6 flex gap-3">
            <button
              type="button"
              onClick={() => setStep(2)}
              className="btn-secondary"
            >
              Back
            </button>
            <button
              type="button"
              onClick={() => void handleSubmit()}
              disabled={submitState.type === "loading"}
              className="btn-primary disabled:cursor-not-allowed disabled:opacity-50"
            >
              {submitState.type === "loading"
                ? "Starting evaluation..."
                : "Run evaluation"}
            </button>
          </div>
        </div>
      ) : null}
    </section>
  );
}
