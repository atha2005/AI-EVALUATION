"use client";

import { useOrganization } from "@clerk/nextjs";

import ApprovalForm from "@/components/runs/ApprovalForm";
import AuditLogPanel from "@/components/runs/AuditLogPanel";
import GateResultsTable from "@/components/tables/GateResultsTable";
import type { ReportSummary } from "@/lib/api";

type PolicyReportsTabProps = {
  runId: string;
  report: ReportSummary;
};

type GateRecord = {
  actual?: unknown;
  name?: unknown;
  passed?: unknown;
  reason?: unknown;
  threshold?: unknown;
};

function asString(value: unknown, fallback = "") {
  return typeof value === "string" ? value : fallback;
}

function asBoolean(value: unknown, fallback = false) {
  return typeof value === "boolean" ? value : fallback;
}

function downloadReport(runId: string) {
  window.open(`/api/v1/runs/${runId}/report`, "_blank", "noopener,noreferrer");
}

export default function PolicyReportsTab({
  runId,
  report,
}: PolicyReportsTabProps) {
  const { membership } = useOrganization();
  const decision = asString(
    (report.policy_gates as Record<string, unknown>).decision,
    "warning",
  ).toUpperCase();
  const gateRecords =
    ((report.policy_gates as Record<string, unknown>).gates as GateRecord[] | undefined) ??
    [];
  const gateRows = gateRecords.map((gate, index) => ({
    actual: asString(gate.actual, "n/a"),
    name: asString(gate.name, `Gate ${index + 1}`),
    notes: asString(gate.reason, "No note recorded."),
    status: asBoolean(gate.passed)
      ? ("pass" as const)
      : decision === "BLOCK"
        ? ("block" as const)
        : ("warning" as const),
    threshold: asString(gate.threshold, "n/a"),
  }));
  const auditEntries = [
    {
      action: `Policy decision ${decision}`,
      actor: "system",
      timestamp: report.run_id,
    },
    ...gateRows.map((gate) => ({
      action: `${gate.name} ${gate.status}`,
      actor: "policy-engine",
      timestamp: gate.threshold,
    })),
  ];
  const role = asString(membership?.role).toLowerCase();
  const canApprove =
    decision === "WARNING" &&
    ["org:admin", "org:owner", "admin", "owner"].some((allowed) =>
      role.includes(allowed),
    );

  return (
    <section className="grid gap-6">
      <div className="flex flex-wrap items-start justify-between gap-4 rounded-3xl border border-white/10 bg-white/[0.04] p-5">
        <div>
          <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
            Policy & reports
          </p>
          <p className="mt-2 text-sm text-slate-400">
            Governance gates, warning approval workflow, and audit export
            surfaces for this run.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <button
            className="rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm font-medium text-slate-200 transition hover:bg-white/[0.08]"
            onClick={() => downloadReport(runId)}
            type="button"
          >
            Download PDF surface
          </button>
        </div>
      </div>

      <GateResultsTable rows={gateRows} />
      <ApprovalForm canApprove={canApprove} visible={decision === "WARNING"} />
      <AuditLogPanel canApprove={canApprove} entries={auditEntries} />
    </section>
  );
}
