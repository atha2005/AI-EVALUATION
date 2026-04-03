"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const navItems = [
  { href: "/dashboard", label: "Overview" },
  { href: "/runs", label: "Runs" },
  { href: "/models", label: "Models" },
  { href: "/suites", label: "Suites" },
  { href: "/leaderboard", label: "Leaderboard" },
  { href: "/adversarial", label: "Adversarial" },
  { href: "/reports", label: "Reports" },
];

export default function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="rounded-3xl border border-white/10 bg-slate-950/70 p-5 shadow-2xl shadow-cyan-950/20">
      <div className="mb-6">
        <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
          Navigation
        </p>
        <h2 className="mt-3 text-2xl font-semibold text-white">Phase 3 Shell</h2>
      </div>
      <nav className="grid gap-2 sm:grid-cols-2 lg:grid-cols-1">
        {navItems.map((item) => {
          const isActive =
            pathname === item.href || pathname.startsWith(`${item.href}/`);

          return (
            <Link
              key={item.href}
              className={`rounded-2xl border px-4 py-3 text-sm font-medium transition ${
                isActive
                  ? "border-cyan-400/40 bg-cyan-400/10 text-cyan-100"
                  : "border-white/5 bg-white/[0.02] text-slate-300 hover:border-white/10 hover:bg-white/[0.04]"
              }`}
              href={item.href}
            >
              {item.label}
            </Link>
          );
        })}
      </nav>
    </aside>
  );
}
