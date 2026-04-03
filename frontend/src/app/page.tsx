import Link from "next/link";

export default function HomePage() {
  return (
    <div
      className="flex min-h-screen flex-col"
      style={{ background: "var(--bg)" }}
    >
      {/* Nav */}
      <nav className="flex items-center justify-between px-8 py-5">
        <span className="text-sm font-semibold tracking-wide text-[var(--text-primary)]">
          EvalPlatform
        </span>
        <div className="flex items-center gap-3">
          <Link
            href="/sign-in"
            className="text-sm text-[var(--text-secondary)] transition hover:text-[var(--text-primary)]"
          >
            Sign in
          </Link>
          <Link href="/sign-up" className="btn-primary text-sm">
            Get started
          </Link>
        </div>
      </nav>

      {/* Hero */}
      <main className="flex flex-1 flex-col items-center justify-center px-6 py-20 text-center">
        <div
          className="mb-4 inline-flex items-center rounded-full border px-3 py-1 text-xs font-medium"
          style={{
            borderColor: "rgba(79,110,247,0.4)",
            background: "rgba(79,110,247,0.1)",
            color: "var(--accent)",
          }}
        >
          Production-grade AI evaluation
        </div>

        <h1 className="mx-auto max-w-3xl text-5xl font-bold leading-tight tracking-tight text-[var(--text-primary)] md:text-6xl">
          Evaluate AI Models{" "}
          <span style={{ color: "var(--accent)" }}>with Confidence</span>
        </h1>

        <p className="mx-auto mt-6 max-w-xl text-lg leading-relaxed text-[var(--text-secondary)]">
          Benchmark language models with automated test suites, LLM-as-judge
          scoring, regression detection, and compliance-ready reports — all in
          one platform.
        </p>

        <div className="mt-10 flex flex-wrap items-center justify-center gap-4">
          <Link href="/runs/new" className="btn-primary">
            Start Evaluation
          </Link>
          <Link href="/dashboard" className="btn-secondary">
            View Dashboard →
          </Link>
        </div>
      </main>

      {/* Value props */}
      <section className="mx-auto w-full max-w-5xl px-6 pb-20">
        <div className="grid gap-6 md:grid-cols-3">
          <div
            className="rounded-2xl border p-6"
            style={{
              background: "var(--surface-1)",
              borderColor: "var(--border)",
            }}
          >
            <div
              className="mb-4 inline-flex h-10 w-10 items-center justify-center rounded-xl text-xl"
              style={{
                background: "rgba(79,110,247,0.12)",
              }}
            >
              🎯
            </div>
            <h3 className="text-base font-semibold text-[var(--text-primary)]">
              Trust Scoring
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
              Composite trust scores from accuracy, safety, and consistency
              metrics — giving you a single number to compare models.
            </p>
          </div>

          <div
            className="rounded-2xl border p-6"
            style={{
              background: "var(--surface-1)",
              borderColor: "var(--border)",
            }}
          >
            <div
              className="mb-4 inline-flex h-10 w-10 items-center justify-center rounded-xl text-xl"
              style={{
                background: "rgba(34,197,94,0.12)",
              }}
            >
              📊
            </div>
            <h3 className="text-base font-semibold text-[var(--text-primary)]">
              Regression Detection
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
              Automatically detect when model updates degrade performance on
              your test suite. Catch regressions before they reach users.
            </p>
          </div>

          <div
            className="rounded-2xl border p-6"
            style={{
              background: "var(--surface-1)",
              borderColor: "var(--border)",
            }}
          >
            <div
              className="mb-4 inline-flex h-10 w-10 items-center justify-center rounded-xl text-xl"
              style={{
                background: "rgba(245,158,11,0.12)",
              }}
            >
              📋
            </div>
            <h3 className="text-base font-semibold text-[var(--text-primary)]">
              Compliance Reports
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
              Generate audit-ready compliance reports with policy gate results,
              risk analysis, and recommendations for every evaluation run.
            </p>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer
        className="border-t px-8 py-6 text-center text-xs text-[var(--text-secondary)]"
        style={{ borderColor: "var(--border)" }}
      >
        AI Evaluation Platform — Phase 3
      </footer>
    </div>
  );
}
