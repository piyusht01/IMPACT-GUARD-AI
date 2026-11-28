import React from "react";
import type { EvidenceConfidence, ImpactSeverity, VerificationStatus } from "../types";

export function ConfidenceBadge({ confidence }: { confidence: EvidenceConfidence | string }) {
  const styles: Record<string, string> = {
    CONFIRMED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
    INFERRED: "bg-amber-500/15 text-amber-300 border-amber-500/30",
    UNKNOWN: "bg-purple-500/15 text-purple-300 border-purple-500/30",
  };
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border ${
        styles[confidence] ?? "bg-slate-700/40 text-slate-300 border-slate-600"
      }`}
    >
      {confidence}
    </span>
  );
}

export function SeverityBadge({ severity }: { severity: ImpactSeverity | string }) {
  const styles: Record<string, string> = {
    CRITICAL: "bg-red-500/15 text-red-300 border-red-500/40",
    HIGH: "bg-orange-500/15 text-orange-300 border-orange-500/40",
    MEDIUM: "bg-amber-500/15 text-amber-300 border-amber-500/30",
    LOW: "bg-blue-500/15 text-blue-300 border-blue-500/30",
  };
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold border ${
        styles[severity] ?? "bg-slate-700/40 text-slate-300 border-slate-600"
      }`}
    >
      {severity}
    </span>
  );
}

export function StatusBadge({ status }: { status: VerificationStatus | string }) {
  const styles: Record<string, string> = {
    PASSED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
    VERIFIED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
    APPROVED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
    APPLIED: "bg-cyan-500/15 text-cyan-300 border-cyan-500/30",
    COMPLETED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
    FAILED: "bg-red-500/15 text-red-300 border-red-500/40",
    VERIFICATION_FAILED: "bg-red-500/15 text-red-300 border-red-500/40",
    REJECTED: "bg-slate-600/25 text-slate-300 border-slate-500/40",
    PROPOSED: "bg-blue-500/15 text-blue-300 border-blue-500/30",
    PARTIALLY_VERIFIED: "bg-amber-500/15 text-amber-300 border-amber-500/30",
    NOT_RUN: "bg-slate-700/40 text-slate-400 border-slate-600",
    RUNNING: "bg-cyan-500/15 text-cyan-300 border-cyan-500/30",
    NEW: "bg-red-500/15 text-red-300 border-red-500/40",
    REPAIR_PROPOSED: "bg-blue-500/15 text-blue-300 border-blue-500/30",
    RESOLVED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
    MANUAL_REQUIRED: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  };
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border ${
        styles[status] ?? "bg-slate-700/40 text-slate-300 border-slate-600"
      }`}
    >
      {status}
    </span>
  );
}
