"use client";

import { useState } from "react";

type ApprovalFormProps = {
  canApprove: boolean;
  visible: boolean;
};

export default function ApprovalForm({
  canApprove,
  visible,
}: ApprovalFormProps) {
  const [reason, setReason] = useState("");
  const [submitted, setSubmitted] = useState(false);

  if (!visible) {
    return null;
  }

  if (!canApprove) {
    return (
      <div className="rounded-3xl border border-amber-300/20 bg-amber-300/10 p-5 text-sm text-amber-100">
        Approval requests appear only for warning decisions and only for
        approvers with admin-level organization roles.
      </div>
    );
  }

  return (
    <section className="grid gap-4 rounded-3xl border border-white/10 bg-white/[0.04] p-5">
      <div>
        <p className="text-xs uppercase tracking-[0.35em] text-cyan-300">
          Approval request
        </p>
        <p className="mt-2 text-sm text-slate-400">
          Record the justification that should accompany a warning-state
          override.
        </p>
      </div>

      <textarea
        className="min-h-32 rounded-3xl border border-white/10 bg-white/[0.03] px-4 py-4 text-sm text-slate-100 outline-none transition focus:border-cyan-300/40"
        onChange={(event) => setReason(event.target.value)}
        placeholder="Describe the mitigation, reviewer, and approval rationale."
        value={reason}
      />

      <div className="flex flex-wrap items-center gap-3">
        <button
          className="rounded-2xl bg-cyan-300 px-4 py-3 text-sm font-semibold text-slate-950 transition hover:bg-cyan-200"
          onClick={() => setSubmitted(true)}
          type="button"
        >
          Submit request
        </button>
        {submitted ? (
          <span className="text-sm text-emerald-200">
            Approval request captured in the UI shell.
          </span>
        ) : null}
      </div>
    </section>
  );
}
