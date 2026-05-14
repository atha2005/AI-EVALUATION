"use client";

import { OrganizationSwitcher, SignedIn, UserButton } from "@clerk/nextjs";
import { usePathname } from "next/navigation";

import { DEMO_MODE } from "@/lib/demo-mode";

const PAGE_TITLES: Record<string, string> = {
  "/dashboard": "Overview",
  "/runs": "Evaluation Runs",
  "/runs/new": "New Evaluation",
  "/leaderboard": "Leaderboard",
  "/models": "Models",
  "/suites": "Test Suites",
  "/adversarial": "Adversarial Intelligence",
  "/reports": "Reports",
};

function usePageTitle(): string {
  const pathname = usePathname();

  if (PAGE_TITLES[pathname]) return PAGE_TITLES[pathname];

  if (pathname.startsWith("/runs/") && pathname !== "/runs/new") {
    return "Run Detail";
  }
  if (pathname.startsWith("/models/")) {
    return "Model Detail";
  }

  return "Dashboard";
}

export default function Topbar() {
  const title = usePageTitle();

  return (
    <header
      className="flex items-center justify-between rounded-2xl border px-5 py-4"
      style={{
        background: "var(--surface-1)",
        borderColor: "var(--border)",
      }}
    >
      <h1 className="text-base font-semibold text-[var(--text-primary)]">
        {title}
      </h1>

      {DEMO_MODE ? (
        <div className="rounded-xl border border-cyan-300/30 bg-cyan-300/10 px-3 py-2 text-xs font-semibold uppercase tracking-[0.24em] text-cyan-100">
          Demo mode
        </div>
      ) : (
        <SignedIn>
          <div className="flex items-center gap-2">
            <div
              className="rounded-xl border px-2 py-1.5"
              style={{
                background: "var(--surface-2)",
                borderColor: "var(--border)",
              }}
            >
              <OrganizationSwitcher
                afterCreateOrganizationUrl="/dashboard"
                afterLeaveOrganizationUrl="/"
                afterSelectOrganizationUrl="/dashboard"
                hidePersonal
              />
            </div>
            <div
              className="rounded-xl border px-2 py-1.5"
              style={{
                background: "var(--surface-2)",
                borderColor: "var(--border)",
              }}
            >
              <UserButton afterSignOutUrl="/" />
            </div>
          </div>
        </SignedIn>
      )}
    </header>
  );
}
