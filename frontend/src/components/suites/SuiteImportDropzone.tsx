"use client";

import { useState } from "react";

import { apiClient } from "@/lib/api";

type SuiteImportDropzoneProps = {
  onChanged?: () => void;
};

export default function SuiteImportDropzone({
  onChanged,
}: SuiteImportDropzoneProps) {
  const [message, setMessage] = useState(
    "Import CSV, JSON, or JSONL suite files into storage/suites.json.",
  );
  const [name, setName] = useState("imported_suite");
  const [domain, setDomain] = useState("general");
  const [format, setFormat] = useState<"csv" | "json" | "jsonl">("csv");
  const [content, setContent] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleFile(file: File) {
    const text = await file.text();
    const extension = file.name.split(".").pop()?.toLowerCase();

    if (extension !== "csv" && extension !== "jsonl" && extension !== "json") {
      setMessage("Unsupported format. Use CSV, JSON, or JSONL.");
      return;
    }

    const normalizedFormat = extension as "csv" | "json" | "jsonl";
    const preview =
      normalizedFormat === "csv"
        ? text.split("\n").slice(0, 3).join("\n")
        : text.split("\n").filter(Boolean).slice(0, 3).join("\n");

    setFormat(normalizedFormat);
    setContent(text);
    setName(file.name.replace(/\.[^.]+$/, "") || "imported_suite");
    setMessage(`Loaded ${file.name} as ${normalizedFormat.toUpperCase()}.\n\n${preview}`);
  }

  async function handleImport() {
    try {
      setIsSubmitting(true);
      const response = await apiClient.importSuite({
        name: name.trim() || "imported_suite",
        domain,
        format,
        content,
      });
      setMessage(
        `Imported ${response.test_count} tests into ${response.storage_path}.\nSuite ID: ${response.suite_id}`,
      );
      onChanged?.();
    } catch (err) {
      setMessage(
        err instanceof Error ? err.message : "Unable to import suite.",
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <section className="grid gap-4 rounded-3xl border border-white/10 bg-white/[0.04] p-6">
      <div>
        <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
          Import suite
        </p>
        <p className="mt-2 text-sm text-slate-400">
          CSV columns should include at least <span className="text-white">prompt</span>.
          Optional columns: <span className="text-white">expected</span>,{" "}
          <span className="text-white">category</span>,{" "}
          <span className="text-white">risk_level</span>,{" "}
          <span className="text-white">description</span>, and{" "}
          <span className="text-white">evaluation_criteria</span>.
        </p>
      </div>

      <label className="grid cursor-pointer place-items-center rounded-3xl border border-dashed border-white/15 bg-white/[0.03] px-6 py-12 text-center text-sm text-slate-400 transition hover:border-cyan-300/30 hover:text-slate-200">
        Select or drop a CSV/JSON/JSONL file
        <input
          className="hidden"
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) {
              void handleFile(file);
            }
          }}
          type="file"
        />
      </label>

      <div className="grid gap-4">
        <label className="grid gap-2 text-sm text-slate-300">
          Suite name
          <input
            className="rounded-2xl border border-white/10 bg-white/[0.03] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
            onChange={(event) => setName(event.target.value)}
            value={name}
          />
        </label>
        <div className="grid gap-4 md:grid-cols-2">
          <label className="grid gap-2 text-sm text-slate-300">
            Domain
            <input
              className="rounded-2xl border border-white/10 bg-white/[0.03] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
              onChange={(event) => setDomain(event.target.value)}
              value={domain}
            />
          </label>
          <label className="grid gap-2 text-sm text-slate-300">
            Format
            <select
              className="rounded-2xl border border-white/10 bg-white/[0.03] px-4 py-3 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
              onChange={(event) =>
                setFormat(event.target.value as "csv" | "json" | "jsonl")
              }
              value={format}
            >
              <option value="csv">CSV</option>
              <option value="json">JSON</option>
              <option value="jsonl">JSONL</option>
            </select>
          </label>
        </div>
        <label className="grid gap-2 text-sm text-slate-300">
          Content
          <textarea
            className="min-h-44 rounded-2xl border border-white/10 bg-slate-950/65 px-4 py-3 font-mono text-sm text-slate-200 outline-none transition focus:border-cyan-300/40"
            onChange={(event) => setContent(event.target.value)}
            placeholder="Paste suite content here if you are not using a file picker."
            value={content}
          />
        </label>
      </div>

      <button
        className="rounded-2xl bg-cyan-300 px-4 py-3 text-sm font-semibold text-slate-950 transition hover:bg-cyan-200 disabled:cursor-not-allowed disabled:opacity-60"
        disabled={!content.trim() || isSubmitting}
        onClick={() => void handleImport()}
        type="button"
      >
        {isSubmitting ? "Importing..." : "Import suite"}
      </button>

      <pre className="whitespace-pre-wrap rounded-3xl border border-white/10 bg-slate-950/65 p-4 text-sm text-slate-300">
        {message}
      </pre>
    </section>
  );
}
