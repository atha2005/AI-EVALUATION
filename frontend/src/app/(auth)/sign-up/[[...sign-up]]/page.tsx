import Link from "next/link";
import { SignUp } from "@clerk/nextjs";

import { DEMO_MODE } from "@/lib/demo-mode";

export default function SignUpPage() {
  if (DEMO_MODE) {
    return (
      <section className="mx-auto flex min-h-[60vh] max-w-xl items-center justify-center px-6">
        <div className="w-full rounded-3xl border border-white/10 bg-slate-950/70 p-8 text-center shadow-2xl shadow-cyan-950/20">
          <p className="text-sm uppercase tracking-[0.3em] text-cyan-300">
            Demo mode
          </p>
          <h1 className="mt-4 text-3xl font-semibold text-white">
            Workspace signup is not required
          </h1>
          <p className="mt-3 text-sm text-slate-400">
            The demo keeps the dashboard public so you can test the product
            flow without tenant setup or identity configuration.
          </p>
          <Link href="/runs/new" className="btn-primary mt-6">
            Start an evaluation
          </Link>
        </div>
      </section>
    );
  }

  return (
    <section className="mx-auto flex min-h-[60vh] max-w-md items-center justify-center">
      <div className="w-full rounded-3xl border border-white/10 bg-slate-950/70 p-6 shadow-2xl shadow-cyan-950/20">
        <p className="mb-4 text-sm uppercase tracking-[0.3em] text-cyan-300">
          Create workspace access
        </p>
        <SignUp
          fallbackRedirectUrl="/dashboard"
          path="/sign-up"
          routing="path"
          signInUrl="/sign-in"
        />
      </div>
    </section>
  );
}
