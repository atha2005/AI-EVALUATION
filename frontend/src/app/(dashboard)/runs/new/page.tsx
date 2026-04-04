"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { apiClient } from "@/lib/api";

const PROVIDERS = [
  { value: "groq", label: "Groq", needsKey: true },
  { value: "gemini", label: "Gemini", needsKey: true },
  { value: "openai", label: "OpenAI", needsKey: true },
  { value: "huggingface", label: "HuggingFace", needsKey: true },
  { value: "ollama", label: "Ollama", needsKey: false },
] as const;

type Provider = (typeof PROVIDERS)[number]["value"];

const DOMAINS = [
  { value: "general", label: "General" },
  { value: "coding", label: "Coding" },
  { value: "medical", label: "Medical" },
  { value: "legal", label: "Legal" },
  { value: "finance", label: "Finance" },
  { value: "creative", label: "Creative" },
];

const EVAL_MODES = [
  {
    value: "fast",
    label: "Fast",
    description: "Quick evaluation, ~5 tests. Best for rapid iteration.",
    tests: "~5 tests",
  },
  {
    value: "balanced",
    label: "Balanced",
    description: "Recommended default. Coverage across key categories.",
    tests: "~15 tests",
  },
  {
    value: "thorough",
    label: "Thorough",
    description: "Comprehensive evaluation. Best for production sign-off.",
    tests: "~30 tests",
  },
] as const;

type EvalMode = (typeof EVAL_MODES)[number]["value"];

type FormState = {
  provider: Provider;
  modelName: string;
  apiKey: string;
  domain: string;
  evalMode: EvalMode;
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
        {done ? "✓" : step}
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
    provider: "groq",
    modelName: "",
    apiKey: "",
    domain: "general",
    evalMode: "balanced",
  });
  const [submitState, setSubmitState] = useState<SubmitState>({
    type: "idle",
  });

  const selectedProvider = PROVIDERS.find((p) => p.value === form.provider)!;
  const needsKey = selectedProvider.needsKey;

  function updateForm(patch: Partial<FormState>) {
    setForm((prev) => ({ ...prev, ...patch }));
  }

  function canProceedStep1() {
    if (!form.modelName.trim()) return false;
    if (needsKey && form.apiKey.length < 10) return false;
    return true;
  }

  function canProceedStep2() {
    return !!form.domain && !!form.evalMode;
  }

  async function handleSubmit() {
    setSubmitState({ type: "loading" });

    const modelNameFull = `${form.provider}/${form.modelName.trim()}`;

    try {
      const result = await apiClient.createRun({
        model_name: modelNameFull,
        domain: form.domain,
        eval_mode: form.evalMode,
        ...(needsKey && form.apiKey ? { api_key: form.apiKey } : {}),
      });

      const runId = result.run_id ?? result.id;
      router.push(`/runs/${runId}`);
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Failed to start evaluation.";
      setSubmitState({ type: "error", message });
    }
  }

  return (
    <section className="grid gap-6">
      {/* Header */}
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
          Configure your model and evaluation settings in three steps.
        </p>
      </div>

      {/* Step indicators */}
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

      {/* Step 1 — Model Selection */}
      {step === 1 && (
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
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
              {PROVIDERS.map((p) => (
                <button
                  key={p.value}
                  type="button"
                  onClick={() =>
                    updateForm({ provider: p.value as Provider, apiKey: "" })
                  }
                  className={`rounded-xl border px-4 py-3 text-sm font-medium transition ${
                    form.provider === p.value
                      ? "border-[var(--accent)] bg-[var(--accent)]/10 text-[var(--accent)]"
                      : "border-[var(--border)] bg-[var(--surface-2)] text-[var(--text-secondary)] hover:border-[var(--accent)]/50"
                  }`}
                >
                  {p.label}
                </button>
              ))}
            </div>
          </div>

          <div className="mb-5">
            <label
              htmlFor="model-name"
              className="mb-1.5 block text-xs font-medium text-[var(--text-secondary)]"
            >
              Model Name <span className="text-[var(--accent-danger)]">*</span>
            </label>
            <input
              id="model-name"
              type="text"
              value={form.modelName}
              onChange={(e) => updateForm({ modelName: e.target.value })}
              placeholder={
                form.provider === "groq"
                  ? "llama-3.1-8b-instant"
                  : form.provider === "openai"
                    ? "gpt-4o-mini"
                    : form.provider === "gemini"
                      ? "gemini-1.5-flash"
                      : form.provider === "ollama"
                        ? "llama3"
                        : "model-name"
              }
              required
              className="w-full rounded-lg border px-3 py-2.5 text-sm text-[var(--text-primary)] placeholder-[var(--text-secondary)] outline-none transition focus:border-[var(--accent)] focus:ring-1 focus:ring-[var(--accent)]"
              style={{
                background: "var(--surface-2)",
                borderColor: "var(--border)",
              }}
            />
            <p className="mt-1.5 text-xs text-[var(--text-secondary)]">
              Will be prefixed with provider:{" "}
              <span className="mono text-[var(--text-primary)]">
                {form.provider}/{form.modelName || "…"}
              </span>
            </p>
          </div>

          {needsKey && (
            <div className="mb-5">
              <label
                htmlFor="api-key"
                className="mb-1.5 block text-xs font-medium text-[var(--text-secondary)]"
              >
                API Key{" "}
                <span className="text-[var(--accent-danger)]">*</span>
              </label>
              <input
                id="api-key"
                type="password"
                value={form.apiKey}
                onChange={(e) => updateForm({ apiKey: e.target.value })}
                placeholder="sk-…"
                required
                minLength={10}
                className="w-full rounded-lg border px-3 py-2.5 text-sm text-[var(--text-primary)] placeholder-[var(--text-secondary)] outline-none transition focus:border-[var(--accent)] focus:ring-1 focus:ring-[var(--accent)]"
                style={{
                  background: "var(--surface-2)",
                  borderColor: "var(--border)",
                }}
              />
              <p className="mt-1.5 text-xs text-[var(--text-secondary)]">
                Required for this provider to authenticate requests.
              </p>
            </div>
          )}

          <button
            type="button"
            onClick={() => setStep(2)}
            disabled={!canProceedStep1()}
            className="btn-primary rounded-xl disabled:cursor-not-allowed disabled:opacity-50"
          >
            Next: Configuration →
          </button>
        </div>
      )}

      {/* Step 2 — Configuration */}
      {step === 2 && (
        <div
          className="rounded-2xl border p-6"
          style={{
            background: "var(--surface-1)",
            borderColor: "var(--border)",
          }}
        >
          <h2 className="mb-5 text-lg font-semibold text-[var(--text-primary)]">
            Step 2: Configuration
          </h2>

          <div className="mb-6">
            <p className="mb-3 text-xs font-medium uppercase tracking-wider text-[var(--text-secondary)]">
              Domain
            </p>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
              {DOMAINS.map((d) => (
                <button
                  key={d.value}
                  type="button"
                  onClick={() => updateForm({ domain: d.value })}
                  className={`rounded-xl border px-4 py-3 text-sm font-medium transition ${
                    form.domain === d.value
                      ? "border-[var(--accent)] bg-[var(--accent)]/10 text-[var(--accent)]"
                      : "border-[var(--border)] bg-[var(--surface-2)] text-[var(--text-secondary)] hover:border-[var(--accent)]/50"
                  }`}
                >
                  {d.label}
                </button>
              ))}
            </div>
          </div>

          <div className="mb-6">
            <p className="mb-3 text-xs font-medium uppercase tracking-wider text-[var(--text-secondary)]">
              Evaluation Mode
            </p>
            <div className="grid gap-3">
              {EVAL_MODES.map((mode) => (
                <button
                  key={mode.value}
                  type="button"
                  onClick={() => updateForm({ evalMode: mode.value })}
                  className={`flex items-start gap-3 rounded-xl border p-4 text-left transition ${
                    form.evalMode === mode.value
                      ? "border-[var(--accent)] bg-[var(--accent)]/10"
                      : "border-[var(--border)] bg-[var(--surface-2)] hover:border-[var(--accent)]/50"
                  }`}
                >
                  <div
                    className={`mt-0.5 h-4 w-4 flex-shrink-0 rounded-full border-2 transition ${
                      form.evalMode === mode.value
                        ? "border-[var(--accent)] bg-[var(--accent)]"
                        : "border-[var(--border)]"
                    }`}
                  />
                  <div>
                    <p className="text-sm font-semibold text-[var(--text-primary)]">
                      {mode.label}{" "}
                      <span className="mono ml-1 text-xs font-normal text-[var(--text-secondary)]">
                        {mode.tests}
                      </span>
                    </p>
                    <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
                      {mode.description}
                    </p>
                  </div>
                </button>
              ))}
            </div>
          </div>

          <div className="flex gap-3">
            <button
              type="button"
              onClick={() => setStep(1)}
              className="btn-secondary rounded-xl"
            >
              ← Back
            </button>
            <button
              type="button"
              onClick={() => setStep(3)}
              disabled={!canProceedStep2()}
              className="btn-primary rounded-xl disabled:cursor-not-allowed disabled:opacity-50"
            >
              Next: Review →
            </button>
          </div>
        </div>
      )}

      {/* Step 3 — Review + Submit */}
      {step === 3 && (
        <div
          className="rounded-2xl border p-6"
          style={{
            background: "var(--surface-1)",
            borderColor: "var(--border)",
          }}
        >
          <h2 className="mb-5 text-lg font-semibold text-[var(--text-primary)]">
            Step 3: Review &amp; Submit
          </h2>

          {/* Summary card */}
          <div
            className="mb-6 rounded-xl border p-5"
            style={{
              background: "var(--surface-2)",
              borderColor: "var(--border)",
            }}
          >
            <h3 className="mb-4 text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
              Evaluation Summary
            </h3>
            <dl className="grid gap-3 text-sm sm:grid-cols-2">
              <div>
                <dt className="text-[var(--text-secondary)]">Provider</dt>
                <dd className="mt-0.5 font-medium capitalize text-[var(--text-primary)]">
                  {form.provider}
                </dd>
              </div>
              <div>
                <dt className="text-[var(--text-secondary)]">Model</dt>
                <dd className="mono mt-0.5 font-medium text-[var(--text-primary)]">
                  {form.provider}/{form.modelName}
                </dd>
              </div>
              <div>
                <dt className="text-[var(--text-secondary)]">Domain</dt>
                <dd className="mt-0.5 capitalize text-[var(--text-primary)]">
                  {form.domain}
                </dd>
              </div>
              <div>
                <dt className="text-[var(--text-secondary)]">Eval Mode</dt>
                <dd className="mt-0.5 capitalize text-[var(--text-primary)]">
                  {form.evalMode} (
                  {
                    EVAL_MODES.find((m) => m.value === form.evalMode)?.tests
                  }
                  )
                </dd>
              </div>
              {needsKey && (
                <div>
                  <dt className="text-[var(--text-secondary)]">API Key</dt>
                  <dd className="mono mt-0.5 text-[var(--text-primary)]">
                    {form.apiKey.slice(0, 6)}••••••••
                  </dd>
                </div>
              )}
            </dl>
          </div>

          {submitState.type === "error" && (
            <div
              className="mb-4 rounded-xl border px-4 py-3 text-sm"
              style={{
                borderColor: "var(--accent-danger)",
                background: "rgba(239,68,68,0.08)",
                color: "var(--accent-danger)",
              }}
            >
              {submitState.message}
              <button
                type="button"
                onClick={() => setSubmitState({ type: "idle" })}
                className="ml-2 underline underline-offset-2 hover:opacity-80"
              >
                Retry
              </button>
            </div>
          )}

          <div className="flex gap-3">
            <button
              type="button"
              onClick={() => setStep(2)}
              className="btn-secondary rounded-xl"
              disabled={submitState.type === "loading"}
            >
              ← Back
            </button>
            <button
              type="button"
              onClick={handleSubmit}
              disabled={submitState.type === "loading"}
              className="btn-primary rounded-xl disabled:cursor-not-allowed disabled:opacity-70"
            >
              {submitState.type === "loading" ? (
                <span className="flex items-center gap-2">
                  <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white" />
                  Starting…
                </span>
              ) : (
                "Run Evaluation"
              )}
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
