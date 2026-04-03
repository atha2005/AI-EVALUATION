import Link from "next/link";

export default function HomePage() {
  return (
    <section className="grid gap-6 lg:grid-cols-[1.4fr_0.9fr]">
      <div className="rounded-3xl border border-white/10 bg-white/5 p-8 shadow-2xl shadow-cyan-950/20 backdrop-blur">
        <p className="text-sm uppercase tracking-[0.3em] text-cyan-300">
          Frontend scaffold
        </p>
        <h2 className="mt-4 text-4xl font-semibold tracking-tight text-white">
          The static frontend has been preserved and the App Router shell is live.
        </h2>
        <p className="mt-4 max-w-2xl text-base leading-7 text-slate-300">
          Continue with authenticated dashboard tickets under the new
          TypeScript and Tailwind frontend scaffold.
        </p>
        <div className="mt-8 flex flex-wrap gap-3">
          <Link className="btn-primary" href="/dashboard">
            Open placeholder dashboard
          </Link>
          <Link className="btn-secondary" href="/legacy-static/index.html">
            View preserved legacy frontend
          </Link>
        </div>
      </div>
      <aside className="rounded-3xl border border-white/10 bg-slate-950/60 p-8">
        <p className="text-sm uppercase tracking-[0.3em] text-slate-400">
          Scaffold status
        </p>
        <ul className="mt-6 space-y-4 text-sm text-slate-300">
          <li className="rounded-2xl border border-white/5 bg-white/[0.03] p-4">
            Next.js 14 App Router with `src/`
          </li>
          <li className="rounded-2xl border border-white/5 bg-white/[0.03] p-4">
            TypeScript typecheck script
          </li>
          <li className="rounded-2xl border border-white/5 bg-white/[0.03] p-4">
            Tailwind-ready global styles
          </li>
        </ul>
      </aside>
    </section>
  );
}
