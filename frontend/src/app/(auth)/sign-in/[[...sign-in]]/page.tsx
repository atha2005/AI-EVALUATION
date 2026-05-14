import Link from "next/link";
import { SignIn } from "@clerk/nextjs";

import { DEMO_MODE } from "@/lib/demo-mode";

export default function SignInPage() {
  if (DEMO_MODE) {
    return (
      <section className="mx-auto flex min-h-[60vh] max-w-xl items-center justify-center px-6">
        <div className="w-full rounded-3xl border border-white/10 bg-slate-950/70 p-8 text-center shadow-2xl shadow-cyan-950/20">
          <p className="text-sm uppercase tracking-[0.3em] text-cyan-300">
            Demo mode
          </p>
          <h1 className="mt-4 text-3xl font-semibold text-white">
            Authentication is disabled
          </h1>
          <p className="mt-3 text-sm text-slate-400">
            This prototype runs without Clerk so you can open the dashboard and
            exercise the evaluation flow immediately.
          </p>
          <Link href="/dashboard" className="btn-primary mt-6">
            Open dashboard
          </Link>
        </div>
      </section>
    );
  }

  return (
    <section className="mx-auto flex min-h-[60vh] max-w-md items-center justify-center">
      <div className="w-full rounded-3xl border border-white/10 bg-slate-950/70 p-6 shadow-2xl shadow-cyan-950/20">
        <p className="mb-4 text-sm uppercase tracking-[0.3em] text-cyan-300">
          Secure access
        </p>
        <SignIn
          fallbackRedirectUrl="/dashboard"
          path="/sign-in"
          routing="path"
          signUpUrl="/sign-up"
        />
      </div>
    </section>
  );
}
