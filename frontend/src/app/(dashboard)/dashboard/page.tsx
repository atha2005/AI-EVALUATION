import Link from "next/link";

export default function DashboardPage() {
  return (
    <section className="rounded-3xl border border-dashed border-cyan-400/40 bg-cyan-400/5 p-10">
      <p className="text-sm uppercase tracking-[0.3em] text-cyan-300">
        Dashboard shell
      </p>
      <h2 className="mt-4 text-3xl font-semibold text-white">
        Authenticated pages now render inside the shared shell.
      </h2>
      <p className="mt-4 max-w-2xl text-slate-300">
        The next tickets will replace this placeholder with run history, run
        detail, models, suites, and leaderboard screens.
      </p>
      <div className="mt-8 flex flex-wrap gap-3">
        <Link className="btn-primary" href="/runs">
          Open runs area
        </Link>
        <Link className="btn-secondary" href="/">
          Back to scaffold home
        </Link>
      </div>
    </section>
  );
}
