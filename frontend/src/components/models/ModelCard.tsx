"use client";

type ModelCardProps = {
  costLabel: string;
  historyCount: number;
  lastEvaluation: string;
  modelName: string;
  provider: string;
  providerAvailable: boolean;
  status: string;
  trustScore: number;
};

export default function ModelCard({
  costLabel,
  historyCount,
  lastEvaluation,
  modelName,
  provider,
  providerAvailable,
  status,
  trustScore,
}: ModelCardProps) {
  return (
    <section className="grid gap-4 rounded-3xl border border-white/10 bg-white/[0.04] p-6">
      <div>
        <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
          Model profile
        </p>
        <h1 className="mt-3 text-3xl font-semibold text-white">{modelName}</h1>
        <p className="mt-2 text-sm text-slate-400">
          {provider} · {status} · {providerAvailable ? "available" : "offline"}
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-4">
        <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-4">
          <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
            Trust score
          </p>
          <p className="mt-2 text-2xl font-semibold text-white">
            {trustScore.toFixed(1)}%
          </p>
        </div>
        <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-4">
          <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
            Last evaluation
          </p>
          <p className="mt-2 text-sm text-white">{lastEvaluation}</p>
        </div>
        <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-4">
          <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
            History runs
          </p>
          <p className="mt-2 text-2xl font-semibold text-white">{historyCount}</p>
        </div>
        <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-4">
          <p className="text-xs uppercase tracking-[0.24em] text-slate-500">
            Cost metadata
          </p>
          <p className="mt-2 text-sm text-white">{costLabel}</p>
        </div>
      </div>
    </section>
  );
}
