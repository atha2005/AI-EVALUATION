"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const navItems = [
  { href: "/dashboard", label: "Overview" },
  { href: "/runs/new", label: "+ New Evaluation", highlight: true },
  { href: "/runs", label: "Runs" },
  { href: "/leaderboard", label: "Leaderboard" },
  { href: "/models", label: "Models" },
  { href: "/suites", label: "Suites" },
  { href: "/adversarial", label: "Adversarial" },
  { href: "/reports", label: "Reports" },
];

export default function Sidebar() {
  const pathname = usePathname();

  return (
    <aside
      className="rounded-2xl border p-5"
      style={{
        background: "var(--surface-1)",
        borderColor: "var(--border)",
      }}
    >
      <div className="mb-6">
        <p className="text-xs font-semibold uppercase tracking-[0.35em] text-[var(--accent)]">
          Navigation
        </p>
        <h2 className="mt-3 text-xl font-semibold text-[var(--text-primary)]">
          EvalPlatform
        </h2>
      </div>
      <nav className="grid gap-1.5 sm:grid-cols-2 lg:grid-cols-1">
        {navItems.map((item) => {
          const isActive =
            item.href === "/runs"
              ? pathname === "/runs" || (pathname.startsWith("/runs/") && !pathname.startsWith("/runs/new"))
              : pathname === item.href || pathname.startsWith(`${item.href}/`);

          if (item.highlight) {
            return (
              <Link
                key={item.href}
                href={item.href}
                className="rounded-xl border px-4 py-3 text-sm font-semibold text-center transition"
                style={{
                  borderColor: isActive
                    ? "var(--accent)"
                    : "rgba(79,110,247,0.4)",
                  background: isActive
                    ? "var(--accent)"
                    : "rgba(79,110,247,0.1)",
                  color: isActive ? "#ffffff" : "var(--accent)",
                }}
              >
                {item.label}
              </Link>
            );
          }

          return (
            <Link
              key={item.href}
              className="rounded-xl border px-4 py-3 text-sm font-medium transition"
              style={{
                borderColor: isActive ? "var(--accent)" : "transparent",
                background: isActive
                  ? "rgba(79,110,247,0.1)"
                  : "transparent",
                color: isActive
                  ? "var(--accent)"
                  : "var(--text-secondary)",
              }}
              href={item.href}
              onMouseEnter={(e) => {
                if (!isActive) {
                  (e.currentTarget as HTMLElement).style.background =
                    "var(--surface-2)";
                  (e.currentTarget as HTMLElement).style.color =
                    "var(--text-primary)";
                }
              }}
              onMouseLeave={(e) => {
                if (!isActive) {
                  (e.currentTarget as HTMLElement).style.background =
                    "transparent";
                  (e.currentTarget as HTMLElement).style.color =
                    "var(--text-secondary)";
                }
              }}
            >
              {item.label}
            </Link>
          );
        })}
      </nav>
    </aside>
  );
}
