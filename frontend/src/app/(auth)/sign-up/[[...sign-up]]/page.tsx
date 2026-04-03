import { SignUp } from "@clerk/nextjs";

export default function SignUpPage() {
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
