import Link from "next/link";

import { DEMO_MODE } from "@/lib/demo-mode";

export default function HomePage() {
  const primaryHref = DEMO_MODE ? "/dashboard" : "/sign-up";
  const secondaryHref = DEMO_MODE ? "/runs/new" : "/dashboard";

  return (
    <div
      className="flex min-h-screen flex-col"
      style={{ background: "var(--bg)" }}
    >
      <nav className="flex items-center justify-between px-8 py-5">
        <span className="text-sm font-semibold tracking-wide text-[var(--text-primary)]">
          EvalPlatform
        </span>
        <div className="flex items-center gap-3">
          {DEMO_MODE ? (
            <span className="text-sm text-[var(--text-secondary)]">
              No-auth demo mode
            </span>
          ) : (
            <Link
              href="/sign-in"
              className="text-sm text-[var(--text-secondary)] transition hover:text-[var(--text-primary)]"
            >
              Sign in
            </Link>
          )}
          <Link href={primaryHref} className="btn-primary text-sm">
            {DEMO_MODE ? "Open Demo Dashboard" : "Get started"}
          </Link>
        </div>
      </nav>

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
          scoring, regression detection, and compliance-ready reports in one
          platform.
        </p>

        <div className="mt-10 flex flex-wrap items-center justify-center gap-4">
          <Link href={secondaryHref} className="btn-primary">
            {DEMO_MODE ? "Run Demo Evaluation" : "View Dashboard"}
          </Link>
          <Link href="/leaderboard" className="btn-secondary">
            View Leaderboard
          </Link>
        </div>
      </main>

      <section className="mx-auto w-full max-w-5xl px-6 pb-20">
        <div className="grid gap-6 md:grid-cols-3">
          {[
            {
              accent: "rgba(79,110,247,0.12)",
              title: "Trust Scoring",
              body:
                "Compare models with a single trust score built from accuracy, safety, and consistency metrics.",
            },
            {
              accent: "rgba(34,197,94,0.12)",
              title: "Regression Detection",
              body:
                "Track whether a newer model version performs worse on the same evaluation suite.",
            },
            {
              accent: "rgba(245,158,11,0.12)",
              title: "Compliance Reports",
              body:
                "Review policy gates, risk analysis, and recommendations for each recorded run.",
            },
          ].map((item) => (
            <div
              key={item.title}
              className="rounded-2xl border p-6"
              style={{
                background: "var(--surface-1)",
                borderColor: "var(--border)",
              }}
            >
              <div
                className="mb-4 inline-flex h-10 w-10 items-center justify-center rounded-xl"
                style={{ background: item.accent }}
              />
              <h3 className="text-base font-semibold text-[var(--text-primary)]">
                {item.title}
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
                {item.body}
              </p>
            </div>
          ))}
        </div>
      </section>

      <footer
        className="border-t px-8 py-6 text-center text-xs text-[var(--text-secondary)]"
        style={{ borderColor: "var(--border)" }}
      >
        AI Evaluation Platform demo workspace
      </footer>
    </div>
  );
}
