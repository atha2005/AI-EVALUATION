"use client";

import { useState } from "react";

export default function SuiteImportDropzone() {
  const [message, setMessage] = useState("Drop a CSV or JSONL suite file to inspect its mapping.");

  async function handleFile(file: File) {
    const text = await file.text();
    const extension = file.name.split(".").pop()?.toLowerCase();

    if (extension !== "csv" && extension !== "jsonl") {
      setMessage("Unsupported format. Use CSV or JSONL.");
      return;
    }

    const preview =
      extension === "csv"
        ? text.split("\n").slice(0, 2).join("\n")
        : text.split("\n").filter(Boolean).slice(0, 2).join("\n");

    setMessage(
      `${file.name} parsed as ${extension.toUpperCase()}. Mapping and validation placeholders are ready.\n\n${preview}`,
    );
  }

  return (
    <section className="grid gap-4 rounded-3xl border border-white/10 bg-white/[0.04] p-6">
      <div>
        <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
          Import suite
        </p>
        <p className="mt-2 text-sm text-slate-400">
          CSV and JSONL import with mapping and validation placeholders for
          future ingestion flows.
        </p>
      </div>

      <label className="grid cursor-pointer place-items-center rounded-3xl border border-dashed border-white/15 bg-white/[0.03] px-6 py-12 text-center text-sm text-slate-400 transition hover:border-cyan-300/30 hover:text-slate-200">
        Select or drop a CSV/JSONL file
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

      <pre className="whitespace-pre-wrap rounded-3xl border border-white/10 bg-slate-950/65 p-4 text-sm text-slate-300">
        {message}
      </pre>
    </section>
  );
}
