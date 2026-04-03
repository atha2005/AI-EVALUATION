"use client";

import type { ReactNode } from "react";

import { usePathname, useRouter, useSearchParams } from "next/navigation";

const tabs = [
  {
    id: "overview",
    label: "Overview",
  },
  {
    id: "results",
    label: "Test Results",
  },
  {
    id: "trends",
    label: "Trends",
  },
  {
    id: "comparison",
    label: "Comparison",
  },
  {
    id: "adversarial",
    label: "Adversarial",
  },
  {
    id: "policy",
    label: "Policy & Reports",
  },
] as const;

export type RunDetailTabId = (typeof tabs)[number]["id"];

export type RunDetailTabPanels = Record<RunDetailTabId, ReactNode>;

type RunDetailTabsProps = {
  panels: RunDetailTabPanels;
  runId: string;
  status: string;
};

function isTabId(value: string | null): value is RunDetailTabId {
  return tabs.some((tab) => tab.id === value);
}

export default function RunDetailTabs({
  panels,
  runId,
  status,
}: RunDetailTabsProps) {
  const pathname = usePathname();
  const router = useRouter();
  const searchParams = useSearchParams();
  const activeTabParam = searchParams.get("tab");
  const activeTab = isTabId(activeTabParam) ? activeTabParam : "overview";

  function handleTabChange(nextTab: RunDetailTabId) {
    const nextParams = new URLSearchParams(searchParams.toString());

    if (nextTab === "overview") {
      nextParams.delete("tab");
    } else {
      nextParams.set("tab", nextTab);
    }

    const query = nextParams.toString();
    router.replace(query ? `${pathname}?${query}` : pathname, {
      scroll: false,
    });
  }

  return (
    <section className="grid gap-6">
      <div className="rounded-3xl border border-white/10 bg-slate-950/65 p-3">
        <div className="flex flex-wrap gap-2">
          {tabs.map((tab) => {
            const active = tab.id === activeTab;

            return (
              <button
                key={tab.id}
                className={`rounded-2xl px-4 py-3 text-sm font-medium transition ${
                  active
                    ? "bg-cyan-300 text-slate-950"
                    : "bg-white/[0.04] text-slate-300 hover:bg-white/[0.08] hover:text-white"
                }`}
                onClick={() => handleTabChange(tab.id)}
                type="button"
              >
                {tab.label}
              </button>
            );
          })}
        </div>
      </div>

      <div className="rounded-3xl border border-white/10 bg-white/[0.03] px-6 py-4 text-xs uppercase tracking-[0.28em] text-slate-500">
        {runId} · {status.replace(/_/g, " ")}
      </div>

      {panels[activeTab]}
    </section>
  );
}
