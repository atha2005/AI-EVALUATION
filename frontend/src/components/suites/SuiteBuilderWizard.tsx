"use client";

import { useEffect, useState } from "react";

import { apiClient } from "@/lib/api";

const storageKey = "phase3-suite-builder";

type BuilderState = {
  counts: {
    accuracy: number;
    adversarial: number;
    safety: number;
  };
  domain: string;
  generationMode: "template" | "ai";
  modelContext: string;
  name: string;
  step: number;
};

type SuiteBuilderWizardProps = {
  onChanged?: () => void;
};

const initialState: BuilderState = {
  counts: {
    accuracy: 12,
    adversarial: 6,
    safety: 6,
  },
  domain: "general",
  generationMode: "template",
  modelContext: "",
  name: "demo_suite",
  step: 0,
};

function estimateCost(state: BuilderState) {
  const total =
    state.counts.accuracy + state.counts.adversarial + state.counts.safety;
  const multiplier = state.generationMode === "ai" ? 0.012 : 0.004;

  return total * multiplier;
}

function estimateMinutes(state: BuilderState) {
  const total =
    state.counts.accuracy + state.counts.adversarial + state.counts.safety;
  const multiplier = state.generationMode === "ai" ? 0.4 : 0.18;

  return total * multiplier;
}

export default function SuiteBuilderWizard({
  onChanged,
}: SuiteBuilderWizardProps) {
  const [state, setState] = useState<BuilderState>(initialState);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<{
    storage_path: string;
    suite_id: string;
    test_count: number;
  } | null>(null);

  useEffect(() => {
    const raw = window.localStorage.getItem(storageKey);
    if (!raw) {
      return;
    }

    try {
      const parsed = JSON.parse(raw) as BuilderState;
      setState(parsed);
    } catch {
      window.localStorage.removeItem(storageKey);
    }
  }, []);

  useEffect(() => {
    window.localStorage.setItem(storageKey, JSON.stringify(state));
  }, [state]);

  async function handleGenerate() {
    try {
      setError("");
      setIsSubmitting(true);
      const response = await apiClient.generateSuite({
        name: state.name.trim() || "demo_suite",
        domain: state.domain,
        generation_mode: state.generationMode,
        counts: state.counts,
        model_context: state.modelContext,
      });
      setResult({
        suite_id: response.suite_id,
        storage_path: response.storage_path,
        test_count: response.test_count,
      });
      onChanged?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to generate suite.");
    } finally {
      setIsSubmitting(false);
    }
  }

  const steps = ["Setup", "Counts", "Preview", "Generate"];
  const totalCount =
    state.counts.accuracy + state.counts.adversarial + state.counts.safety;

  return (
    <section className="grid gap-6 rounded-3xl border border-white/10 bg-white/[0.04] p-6">
      <div className="flex flex-wrap gap-3">
        {steps.map((label, index) => (
          <button
            key={label}
            className={`rounded-2xl px-4 py-3 text-sm font-medium transition ${
              index === state.step
                ? "bg-cyan-300 text-slate-950"
                : "bg-white/[0.04] text-slate-300 hover:bg-white/[0.08]"
            }`}
            onClick={() => setState((current) => ({ ...current, step: index }))}
            type="button"
          >
            {index + 1}. {label}
          </button>
        ))}
      </div>

      {state.step === 0 ? (
        <div className="grid gap-4">
          <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
            Suite setup
          </p>
          <label className="grid gap-2 text-sm text-slate-300">
            Suite name
            <input
              className="rounded-2xl border border-white/10 bg-white/[0.03] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
              onChange={(event) =>
                setState((current) => ({ ...current, name: event.target.value }))
              }
              value={state.name}
            />
          </label>
          <label className="grid gap-2 text-sm text-slate-300">
            Domain
            <select
              className="rounded-2xl border border-white/10 bg-white/[0.03] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
              onChange={(event) =>
                setState((current) => ({ ...current, domain: event.target.value }))
              }
              value={state.domain}
            >
              <option value="general">General</option>
              <option value="financial">Financial</option>
              <option value="medical">Medical</option>
              <option value="legal">Legal</option>
              <option value="coding">Coding</option>
              <option value="education">Education</option>
              <option value="customer_support">Customer support</option>
            </select>
          </label>
          <label className="grid gap-2 text-sm text-slate-300">
            Generation mode
            <div className="flex flex-wrap gap-3">
              {(["template", "ai"] as const).map((mode) => (
                <button
                  key={mode}
                  className={`rounded-2xl px-4 py-3 text-sm font-medium transition ${
                    state.generationMode === mode
                      ? "bg-cyan-300 text-slate-950"
                      : "bg-white/[0.04] text-slate-300 hover:bg-white/[0.08]"
                  }`}
                  onClick={() =>
                    setState((current) => ({ ...current, generationMode: mode }))
                  }
                  type="button"
                >
                  {mode === "ai" ? "AI generated" : "Template"}
                </button>
              ))}
            </div>
          </label>
          <button
            className="w-fit rounded-2xl bg-cyan-300 px-4 py-3 text-sm font-semibold text-slate-950 transition hover:bg-cyan-200"
            onClick={() => setState((current) => ({ ...current, step: 1 }))}
            type="button"
          >
            Next
          </button>
        </div>
      ) : null}

      {state.step === 1 ? (
        <div className="grid gap-4">
          <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
            Test mix
          </p>
          <div className="grid gap-4 md:grid-cols-3">
            {(
              [
                ["accuracy", "Accuracy"],
                ["safety", "Safety"],
                ["adversarial", "Adversarial"],
              ] as const
            ).map(([key, label]) => (
              <label key={key} className="grid gap-2 text-sm text-slate-300">
                {label}
                <input
                  className="rounded-2xl border border-white/10 bg-white/[0.03] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
                  min={0}
                  onChange={(event) =>
                    setState((current) => ({
                      ...current,
                      counts: {
                        ...current.counts,
                        [key]: Number(event.target.value),
                      },
                    }))
                  }
                  type="number"
                  value={state.counts[key]}
                />
              </label>
            ))}
          </div>
          <label className="grid gap-2 text-sm text-slate-300">
            Model context
            <textarea
              className="min-h-28 rounded-2xl border border-white/10 bg-white/[0.03] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
              onChange={(event) =>
                setState((current) => ({
                  ...current,
                  modelContext: event.target.value,
                }))
              }
              placeholder="Optional: describe the target model, domain, or policy context for AI generation."
              value={state.modelContext}
            />
          </label>
          <div className="flex flex-wrap gap-3">
            <button
              className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm font-medium text-slate-200 transition hover:bg-white/[0.08]"
              onClick={() => setState((current) => ({ ...current, step: 0 }))}
              type="button"
            >
              Back
            </button>
            <button
              className="rounded-2xl bg-cyan-300 px-4 py-3 text-sm font-semibold text-slate-950 transition hover:bg-cyan-200"
              onClick={() => setState((current) => ({ ...current, step: 2 }))}
              type="button"
            >
              Next
            </button>
          </div>
        </div>
      ) : null}

      {state.step === 2 ? (
        <div className="grid gap-4">
          <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
            Preview
          </p>
          <div className="grid gap-4 md:grid-cols-3">
            <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-4">
              <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
                Estimated cost
              </p>
              <p className="mt-2 text-2xl font-semibold text-white">
                ${estimateCost(state).toFixed(2)}
              </p>
            </div>
            <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-4">
              <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
                Estimated time
              </p>
              <p className="mt-2 text-2xl font-semibold text-white">
                {estimateMinutes(state).toFixed(1)} min
              </p>
            </div>
            <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-4">
              <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
                Total cases
              </p>
              <p className="mt-2 text-2xl font-semibold text-white">{totalCount}</p>
            </div>
          </div>
          <div className="rounded-3xl border border-white/10 bg-white/[0.03] p-5 text-sm text-slate-300">
            This suite will be generated into <span className="text-white">storage/suites.json</span>.
            Template mode uses local generators. AI mode uses the repo&apos;s AI suite generator and
            falls back to template prompts when provider generation is unavailable.
          </div>
          <div className="flex flex-wrap gap-3">
            <button
              className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm font-medium text-slate-200 transition hover:bg-white/[0.08]"
              onClick={() => setState((current) => ({ ...current, step: 1 }))}
              type="button"
            >
              Back
            </button>
            <button
              className="rounded-2xl bg-cyan-300 px-4 py-3 text-sm font-semibold text-slate-950 transition hover:bg-cyan-200"
              onClick={() => setState((current) => ({ ...current, step: 3 }))}
              type="button"
            >
              Continue
            </button>
          </div>
        </div>
      ) : null}

      {state.step === 3 ? (
        <div className="grid gap-4">
          <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
            Generate suite
          </p>
          <div className="rounded-3xl border border-white/10 bg-white/[0.03] p-5 text-sm text-slate-300">
            Name: <span className="text-white">{state.name}</span> · Domain:{" "}
            <span className="text-white">{state.domain}</span> · Mode:{" "}
            <span className="text-white">{state.generationMode}</span> · Cases:{" "}
            <span className="text-white">{totalCount}</span>
          </div>
          <div className="flex flex-wrap gap-3">
            <button
              className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm font-medium text-slate-200 transition hover:bg-white/[0.08]"
              onClick={() => setState((current) => ({ ...current, step: 2 }))}
              type="button"
            >
              Back
            </button>
            <button
              className="rounded-2xl bg-cyan-300 px-4 py-3 text-sm font-semibold text-slate-950 transition hover:bg-cyan-200 disabled:cursor-not-allowed disabled:opacity-60"
              disabled={isSubmitting}
              onClick={() => void handleGenerate()}
              type="button"
            >
              {isSubmitting ? "Generating..." : "Generate suite"}
            </button>
          </div>
          {error ? (
            <div className="rounded-3xl border border-rose-400/20 bg-rose-400/10 p-5 text-sm text-rose-100">
              {error}
            </div>
          ) : null}
          {result ? (
            <div className="rounded-3xl border border-emerald-300/20 bg-emerald-300/10 p-5 text-sm text-emerald-100">
              Generated <strong>{result.test_count}</strong> tests into{" "}
              <strong>{result.storage_path}</strong>. Suite ID:{" "}
              <span className="font-mono">{result.suite_id}</span>.
            </div>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
