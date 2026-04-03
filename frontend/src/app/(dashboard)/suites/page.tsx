"use client";

import SuiteBuilderWizard from "@/components/suites/SuiteBuilderWizard";
import SuiteImportDropzone from "@/components/suites/SuiteImportDropzone";

export default function SuitesPage() {
  return (
    <section className="grid gap-6">
      <div className="rounded-3xl border border-white/10 bg-white/[0.04] p-6">
        <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
          Suite builder
        </p>
        <h1 className="mt-3 text-3xl font-semibold text-white">
          Build and import test suites
        </h1>
        <p className="mt-2 max-w-2xl text-sm text-slate-400">
          Interactive four-step suite building for template and AI-generated
          flows, plus CSV and JSONL import placeholders.
        </p>
      </div>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_360px]">
        <SuiteBuilderWizard />
        <SuiteImportDropzone />
      </div>
    </section>
  );
}
