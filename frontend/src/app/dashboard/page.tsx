import Link from "next/link";

export default function DashboardPage() {
  return (
    <section className="rounded-3xl border border-dashed border-cyan-400/40 bg-cyan-400/5 p-10">
      <p className="text-sm uppercase tracking-[0.3em] text-cyan-300">
        Redirect target
      </p>
      <h2 className="mt-4 text-3xl font-semibold text-white">
        Dashboard routes will land here next.
      </h2>
      <p className="mt-4 max-w-2xl text-slate-300">
        Clerk auth, providers, and the shared dashboard shell will replace this
        placeholder in the next tickets.
      </p>
      <Link className="btn-secondary mt-8 inline-flex" href="/">
        Back to scaffold home
      </Link>
    </section>
  );
}
