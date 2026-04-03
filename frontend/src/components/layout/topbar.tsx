"use client";

import { OrganizationSwitcher, SignedIn, UserButton } from "@clerk/nextjs";

export default function Topbar() {
  return (
    <header className="flex flex-col gap-4 rounded-3xl border border-white/10 bg-white/[0.04] p-5 lg:flex-row lg:items-center lg:justify-between">
      <div>
        <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
          Authenticated workspace
        </p>
        <h2 className="mt-3 text-2xl font-semibold text-white">
          Shared dashboard shell
        </h2>
        <p className="mt-2 text-sm text-slate-400">
          Org-aware navigation, auth controls, and route-level shell scaffolding.
        </p>
      </div>
      <SignedIn>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <div className="rounded-2xl border border-white/10 bg-slate-950/50 px-3 py-2">
            <OrganizationSwitcher
              afterCreateOrganizationUrl="/dashboard"
              afterLeaveOrganizationUrl="/"
              afterSelectOrganizationUrl="/dashboard"
              hidePersonal
            />
          </div>
          <div className="rounded-2xl border border-white/10 bg-slate-950/50 px-3 py-2">
            <UserButton afterSignOutUrl="/" />
          </div>
        </div>
      </SignedIn>
    </header>
  );
}
