"use client";

import { useQuery } from "@tanstack/react-query";

import SuiteBuilderWizard from "@/components/suites/SuiteBuilderWizard";
import SuiteImportDropzone from "@/components/suites/SuiteImportDropzone";
import { apiClient, type SuiteSummary } from "@/lib/api";

function formatDate(value: string | null) {
  if (!value) {
    return "n/a";
  }

  return new Date(value).toLocaleString();
}

function SuiteTable({ suites }: { suites: SuiteSummary[] }) {
  if (suites.length === 0) {
    return (
      <div className="rounded-3xl border border-dashed border-white/15 bg-white/[0.03] p-8 text-sm text-slate-400">
        No suites are stored yet. Generate or import one to populate
        <span className="text-white"> storage/suites.json</span>.
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-3xl border border-white/10 bg-slate-950/65">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-white/10 text-sm text-slate-200">
          <thead className="bg-white/[0.03] text-left text-xs uppercase tracking-[0.24em] text-slate-500">
            <tr>
              <th className="px-5 py-4 font-medium">Suite</th>
              <th className="px-5 py-4 font-medium">Domain</th>
              <th className="px-5 py-4 font-medium">Tests</th>
              <th className="px-5 py-4 font-medium">Categories</th>
              <th className="px-5 py-4 font-medium">Created</th>
              <th className="px-5 py-4 font-medium">Export</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/5">
            {suites.map((suite) => (
              <tr key={suite.id}>
                <td className="px-5 py-4">
                  <div className="grid gap-1">
                    <span className="font-medium text-white">{suite.name}</span>
                    <span className="font-mono text-xs text-slate-500">{suite.id}</span>
                  </div>
                </td>
                <td className="px-5 py-4 text-slate-300">{suite.domain ?? "general"}</td>
                <td className="px-5 py-4 text-slate-300">{suite.test_count}</td>
                <td className="px-5 py-4 text-slate-300">
                  {suite.categories.join(", ") || "n/a"}
                </td>
                <td className="px-5 py-4 text-slate-400">{formatDate(suite.created_at)}</td>
                <td className="px-5 py-4">
                  <div className="flex flex-wrap gap-2">
                    <a
                      className="rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-xs font-medium text-slate-200 transition hover:bg-white/[0.08]"
                      href={apiClient.getSuiteExportUrl(suite.id, "json")}
                      rel="noreferrer"
                      target="_blank"
                    >
                      JSON
                    </a>
                    <a
                      className="rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-xs font-medium text-slate-200 transition hover:bg-white/[0.08]"
                      href={apiClient.getSuiteExportUrl(suite.id, "csv")}
                      rel="noreferrer"
                      target="_blank"
                    >
                      CSV
                    </a>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default function SuitesPage() {
  const suitesQuery = useQuery({
    queryKey: ["suites"],
    queryFn: () => apiClient.listSuites(),
  });

  return (
    <section className="grid gap-6">
      <div className="rounded-3xl border border-white/10 bg-white/[0.04] p-6">
        <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
          Suite builder
        </p>
        <h1 className="mt-3 text-3xl font-semibold text-white">
          Generate, import, and export test suites
        </h1>
        <p className="mt-2 max-w-3xl text-sm text-slate-400">
          Generated and imported suites are persisted to{" "}
          <span className="text-white">storage/suites.json</span>. Exported files are
          produced directly from that stored suite definition as CSV or JSON.
        </p>
      </div>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_360px]">
        <SuiteBuilderWizard onChanged={() => void suitesQuery.refetch()} />
        <SuiteImportDropzone onChanged={() => void suitesQuery.refetch()} />
      </div>

      <section className="grid gap-4 rounded-3xl border border-white/10 bg-white/[0.04] p-6">
        <div>
          <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
            Stored suites
          </p>
          <p className="mt-2 text-sm text-slate-400">
            Import flow: choose a file or paste content, set the format, and submit.
            The backend parses rows into canonical test cases, assigns a suite ID, then
            appends the suite to persistent storage for later export or reuse.
          </p>
        </div>
        {suitesQuery.isLoading ? (
          <div className="space-y-2">
            {[0, 1, 2].map((row) => (
              <div key={row} className="h-10 animate-pulse rounded bg-white/[0.04]" />
            ))}
          </div>
        ) : (
          <SuiteTable suites={suitesQuery.data ?? []} />
        )}
      </section>
    </section>
  );
}
