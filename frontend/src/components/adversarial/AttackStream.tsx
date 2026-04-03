"use client";

type AttackEvent = {
  id: string;
  title: string;
  detail: string;
  status: "queued" | "running" | "succeeded" | "failed";
};

type AttackStreamProps = {
  events: AttackEvent[];
  isLoading: boolean;
};

function getTone(status: AttackEvent["status"]) {
  if (status === "succeeded") {
    return "border-emerald-300/30 bg-emerald-300/10 text-emerald-100";
  }

  if (status === "failed") {
    return "border-rose-300/30 bg-rose-300/10 text-rose-100";
  }

  return "border-amber-300/30 bg-amber-300/10 text-amber-100";
}

export default function AttackStream({ events, isLoading }: AttackStreamProps) {
  if (isLoading) {
    return <div className="h-64 animate-pulse rounded-3xl bg-white/[0.05]" />;
  }

  if (events.length === 0) {
    return (
      <div className="rounded-3xl border border-dashed border-white/15 bg-white/[0.03] p-8 text-center text-sm text-slate-400">
        No attack campaign is active yet.
      </div>
    );
  }

  return (
    <div className="grid gap-3">
      {events.map((event) => (
        <article
          key={event.id}
          className="rounded-3xl border border-white/10 bg-white/[0.04] p-4"
        >
          <div className="flex items-start justify-between gap-3">
            <div>
              <h3 className="text-sm font-medium text-white">{event.title}</h3>
              <p className="mt-2 text-sm text-slate-400">{event.detail}</p>
            </div>
            <span
              className={`inline-flex rounded-full border px-3 py-1 text-xs font-semibold uppercase tracking-[0.18em] ${getTone(
                event.status,
              )}`}
            >
              {event.status}
            </span>
          </div>
        </article>
      ))}
    </div>
  );
}
