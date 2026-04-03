"use client";

import { useEffect, useState } from "react";

const storageKey = "phase3-suite-builder";

type BuilderState = {
  counts: {
    accuracy: number;
    adversarial: number;
    safety: number;
  };
  domain: string;
  generationMode: "template" | "ai";
  step: number;
};

const initialState: BuilderState = {
  counts: {
    accuracy: 20,
    adversarial: 6,
    safety: 8,
  },
  domain: "general",
  generationMode: "template",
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

export default function SuiteBuilderWizard() {
  const [state, setState] = useState<BuilderState>(initialState);
  const [generated, setGenerated] = useState(false);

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

  const steps = [
    "Domain",
    "Counts",
    "Preview",
    "Generate",
  ];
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
            Domain selection
          </p>
          <select
            className="rounded-2xl border border-white/10 bg-white/[0.03] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
            onChange={(event) =>
              setState((current) => ({ ...current, domain: event.target.value }))
            }
            value={state.domain}
          >
            <option value="general">General</option>
            <option value="finance">Finance</option>
            <option value="healthcare">Healthcare</option>
            <option value="legal">Legal</option>
            <option value="customer_support">Customer support</option>
          </select>
          <div className="flex flex-wrap gap-3">
            <button
              className="rounded-2xl bg-cyan-300 px-4 py-3 text-sm font-semibold text-slate-950 transition hover:bg-cyan-200"
              onClick={() => setState((current) => ({ ...current, step: 1 }))}
              type="button"
            >
              Next
            </button>
          </div>
        </div>
      ) : null}

      {state.step === 1 ? (
        <div className="grid gap-4">
          <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
            Counts and mode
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
          <div className="rounded-3xl border border-white/10 bg-white/[0.03] p-5">
            <p className="text-sm text-slate-300">
              {state.generationMode === "ai" ? "AI-generated" : "Template"} suite
              preview for <span className="text-white">{state.domain}</span>.
            </p>
            <ul className="mt-4 grid gap-2 text-sm text-slate-400">
              <li>{state.counts.accuracy} accuracy prompts</li>
              <li>{state.counts.safety} safety prompts</li>
              <li>{state.counts.adversarial} adversarial prompts</li>
            </ul>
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
            Domain: {state.domain} · Mode: {state.generationMode} · Cases: {totalCount}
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
              className="rounded-2xl bg-cyan-300 px-4 py-3 text-sm font-semibold text-slate-950 transition hover:bg-cyan-200"
              onClick={() => setGenerated(true)}
              type="button"
            >
              Generate shell
            </button>
          </div>
          {generated ? (
            <div className="rounded-3xl border border-emerald-300/20 bg-emerald-300/10 p-5 text-sm text-emerald-100">
              Suite generation shell completed. The wizard state remains persisted
              in local storage between steps.
            </div>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
