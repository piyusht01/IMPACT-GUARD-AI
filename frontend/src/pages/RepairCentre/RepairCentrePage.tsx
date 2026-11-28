import React, { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  AlertTriangle,
  CheckCircle2,
  Eye,
  GitBranch,
  Play,
  RefreshCw,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { StatusBadge } from "../../components/Badges";
import { api } from "../../services/api";
import { useProject } from "../../store/ProjectContext";
import type { MonitoringEventDTO, RepairAttemptDTO } from "../../types";

export function RepairCentrePage() {
  const { repairId } = useParams<{ repairId?: string }>();
  const navigate = useNavigate();
  const { activeProjectId } = useProject();

  const [repairs, setRepairs] = useState<RepairAttemptDTO[]>([]);
  const [selected, setSelected] = useState<RepairAttemptDTO | null>(null);
  const [eventDetail, setEventDetail] = useState<MonitoringEventDTO | null>(null);
  const [comment, setComment] = useState("");
  const [reviewer, setReviewer] = useState("Lead Engineer");
  const [targetBranch, setTargetBranch] = useState("");
  const [intendedAction, setIntendedAction] = useState<
    "APPLY_TO_REPAIR_BRANCH" | "RECORD_APPROVAL_ONLY"
  >("APPLY_TO_REPAIR_BRANCH");
  const [approveModalOpen, setApproveModalOpen] = useState(false);
  const [confirmChecked, setConfirmChecked] = useState(false);
  const [diffModalOpen, setDiffModalOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const loadRepairs = useCallback(async () => {
    try {
      const list = await api.listRepairs(activeProjectId ?? undefined);
      setRepairs(list);
      const target =
        (repairId ? list.find((r) => r.id === repairId) : null) ?? list[0] ?? null;
      if (target) {
        setSelected(target);
        setTargetBranch(`impactguard/repair-${target.id.slice(0, 8)}`);
        const evs = await api.listMonitoringEvents(target.project_id).catch(() => []);
        setEventDetail(
          evs.find((e) => e.id === target.monitoring_event_id) ?? null
        );
      } else {
        setSelected(null);
        setEventDetail(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load repairs.");
    }
  }, [activeProjectId, repairId]);

  useEffect(() => {
    loadRepairs();
  }, [loadRepairs]);

  const handleVerify = async () => {
    if (!selected) return;
    setBusy(true);
    setError(null);
    setBanner(null);
    try {
      await api.verifyRepair(selected.id);
      const fresh = await api.getRepair(selected.id);
      setSelected(fresh);
      await loadRepairs();
      setBanner("Verification checks finished.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Verification failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleRetry = async () => {
    if (!selected) return;
    setBusy(true);
    setError(null);
    setBanner(null);
    try {
      const next = await api.retryRepair(selected.id);
      navigate(`/repairs/${next.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Retry failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleReject = async () => {
    if (!selected) return;
    setBusy(true);
    setError(null);
    setBanner(null);
    try {
      await api.decideRepair(selected.id, {
        reviewer: reviewer.trim() || "Reviewer",
        decision: "REJECT",
        comment: comment.trim() || "Rejected during side-by-side review.",
      });
      await loadRepairs();
      setBanner(
        "Repair rejected and isolated workspace discarded. Original project files remain completely unchanged."
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Rejection failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleApproveSubmit = async () => {
    if (!selected) return;
    setBusy(true);
    setError(null);
    try {
      const record = await api.decideRepair(selected.id, {
        reviewer: reviewer.trim() || "Reviewer",
        decision: "APPROVE",
        comment: comment.trim() || undefined,
        confirmed: confirmChecked,
        intended_action: intendedAction,
        target_branch:
          intendedAction === "APPLY_TO_REPAIR_BRANCH"
            ? targetBranch.trim()
            : undefined,
      });
      setApproveModalOpen(false);
      setConfirmChecked(false);
      await loadRepairs();
      setBanner(record.operation_detail || "Repair approved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approval failed.");
    } finally {
      setBusy(false);
    }
  };

  const latestVer = selected?.latest_verification;
  const canApprove =
    selected &&
    selected.patches.length > 0 &&
    latestVer &&
    (latestVer.status === "PASSED" || latestVer.status === "PARTIALLY_VERIFIED") &&
    !["APPROVED", "APPLIED", "REJECTED"].includes(selected.status);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Repair Centre</h1>
          <p className="text-sm text-slate-400 mt-1">
            Side-by-side error investigation, isolated diff review, real verification logs, and human approval.
          </p>
        </div>

        {repairs.length > 0 && (
          <select
            aria-label="Select repair attempt"
            value={selected?.id ?? ""}
            onChange={(e) => navigate(`/repairs/${e.target.value}`)}
            className="rounded-lg border border-slate-700 bg-navy-900 px-3 py-2 text-xs text-white font-mono"
          >
            {repairs.map((r) => (
              <option key={r.id} value={r.id}>
                {r.affected_file} • {r.status} ({r.id.slice(0, 8)})
              </option>
            ))}
          </select>
        )}
      </div>

      {error && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200">
          {error}
        </div>
      )}

      {banner && (
        <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-200">
          {banner}
        </div>
      )}

      {!selected ? (
        <div className="rounded-2xl border border-slate-800 bg-navy-900/70 p-10 text-center space-y-3">
          <p className="text-sm text-slate-400">
            No repair proposals exist yet. Capture a runtime error in Live Monitoring and click
            “Investigate & Propose Repair”.
          </p>
          <button
            type="button"
            onClick={() => navigate("/monitoring")}
            className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-xs font-semibold text-white"
          >
            Go to Live Monitoring
          </button>
        </div>
      ) : (
        <>
          {/* Metadata strip */}
          <div className="rounded-xl border border-slate-800 bg-navy-900 px-4 py-3 flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="flex flex-wrap items-center gap-3">
              <StatusBadge status={selected.status} />
              <span className="px-2 py-0.5 rounded bg-slate-800 text-cyan-300 font-mono">
                {selected.generation_method}
              </span>
              <span className="px-2 py-0.5 rounded bg-slate-800 text-purple-300 font-mono">
                {selected.workspace_strategy}
              </span>
              <span className="text-slate-400 font-mono">
                Base: {selected.base_commit_or_snapshot.slice(0, 14)}
              </span>
            </div>
            <span className="text-emerald-300 flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4" /> Original project untouched during review
            </span>
          </div>

          {/* Side-by-Side Panels */}
          <div className="grid lg:grid-cols-2 gap-5">
            {/* LEFT PANEL: Original Error */}
            <div className="rounded-2xl border border-red-500/30 bg-navy-900 overflow-hidden flex flex-col">
              <div className="px-5 py-3.5 border-b border-slate-800 bg-red-950/20 flex items-center justify-between">
                <span className="text-sm font-semibold text-red-300">
                  Original Runtime Error & Source
                </span>
                <span className="text-xs font-mono text-slate-400">
                  {selected.affected_file}
                  {selected.affected_line ? `:${selected.affected_line}` : ""}
                </span>
              </div>
              <div className="p-5 space-y-4 text-xs flex-1">
                {eventDetail && (
                  <div className="space-y-1">
                    <div className="font-mono text-sm font-bold text-red-300">
                      {eventDetail.error_type}: {eventDetail.message}
                    </div>
                    <pre className="rounded-xl bg-navy-950 border border-slate-800 p-3 font-mono text-[11px] text-slate-300 overflow-x-auto max-h-40">
                      {eventDetail.stack_trace}
                    </pre>
                  </div>
                )}

                <div>
                  <div className="text-slate-400 font-semibold mb-1">Probable Cause</div>
                  <p className="text-slate-200 leading-relaxed">{selected.probable_cause}</p>
                </div>

                <div>
                  <div className="text-slate-400 font-semibold mb-1">
                    Original Source Context
                  </div>
                  <pre className="rounded-xl bg-navy-950 border border-slate-800 p-3 font-mono text-slate-200 overflow-x-auto">
                    {selected.original_code_context || "(Source excerpt unavailable)"}
                  </pre>
                </div>
              </div>
            </div>

            {/* RIGHT PANEL: Proposed Repair */}
            <div className="rounded-2xl border border-blue-500/30 bg-navy-900 overflow-hidden flex flex-col">
              <div className="px-5 py-3.5 border-b border-slate-800 bg-blue-950/20 flex items-center justify-between">
                <span className="text-sm font-semibold text-blue-300">
                  Proposed Isolated Repair & Diff
                </span>
                {selected.patches.length > 0 && (
                  <button
                    type="button"
                    onClick={() => setDiffModalOpen(true)}
                    className="inline-flex items-center gap-1 text-xs text-cyan-300 hover:underline"
                  >
                    <Eye className="w-3.5 h-3.5" /> Open Full Diff
                  </button>
                )}
              </div>
              <div className="p-5 space-y-4 text-xs flex-1">
                <div>
                  <div className="text-slate-400 font-semibold mb-1">
                    Why This Repair Was Proposed
                  </div>
                  <p className="text-slate-200 leading-relaxed">{selected.explanation}</p>
                </div>

                {selected.patches.length === 0 ? (
                  <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-amber-200">
                    No automated patch was created. Review the diagnosis and apply a manual fix safely.
                  </div>
                ) : (
                  selected.patches.map((p) => (
                    <div key={p.id} className="space-y-2">
                      <div className="font-mono text-cyan-300 font-semibold">
                        Changed File: {p.file_path}
                      </div>
                      <pre className="rounded-xl bg-navy-950 border border-slate-800 p-3 font-mono text-[11px] overflow-x-auto max-h-64">
                        {p.unified_diff.split("\n").map((line, i) => {
                          const cls = line.startsWith("+") && !line.startsWith("+++")
                            ? "text-emerald-300 bg-emerald-500/10 block"
                            : line.startsWith("-") && !line.startsWith("---")
                            ? "text-red-300 bg-red-500/10 block"
                            : "text-slate-300 block";
                          return (
                            <span key={i} className={cls}>
                              {line}
                            </span>
                          );
                        })}
                      </pre>
                    </div>
                  ))
                )}

                {selected.safety_warnings.length > 0 && (
                  <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-3 space-y-1 text-amber-200">
                    <div className="font-semibold flex items-center gap-1.5">
                      <AlertTriangle className="w-3.5 h-3.5" /> Safety Notes
                    </div>
                    <ul className="list-disc pl-4 space-y-0.5">
                      {selected.safety_warnings.map((w, i) => (
                        <li key={i}>{w}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* BOTTOM SECTION: Verification & Actions */}
          <div className="rounded-2xl border border-slate-800 bg-navy-900 p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <h2 className="text-sm font-semibold text-white">
                  Verification Results
                </h2>
                <StatusBadge status={latestVer?.status ?? "NOT_RUN"} />
              </div>

              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className="px-2.5 py-1 rounded bg-emerald-500/10 text-emerald-300 border border-emerald-500/20">
                  Passed: {latestVer?.tests_passed ?? 0}
                </span>
                <span className="px-2.5 py-1 rounded bg-red-500/10 text-red-300 border border-red-500/20">
                  Failed: {latestVer?.tests_failed ?? 0}
                </span>
                <span className="px-2.5 py-1 rounded bg-slate-800 text-slate-300">
                  Skipped: {latestVer?.tests_not_run ?? 0}
                </span>
                <span className="px-2.5 py-1 rounded bg-slate-800 text-slate-300">
                  Build: {latestVer?.build_status ?? "NOT_RUN"}
                </span>
              </div>
            </div>

            {latestVer?.unresolved_issues && latestVer.unresolved_issues.length > 0 && (
              <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-200">
                {latestVer.unresolved_issues.map((iss, i) => (
                  <div key={i}>• {iss}</div>
                ))}
              </div>
            )}

            <pre className="rounded-xl bg-navy-950 border border-slate-800 p-3 text-xs font-mono text-slate-300 overflow-x-auto max-h-48">
              {latestVer?.logs || "No verification output recorded yet."}
            </pre>

            <div className="grid md:grid-cols-2 gap-3">
              <input
                type="text"
                placeholder="Reviewer Name"
                value={reviewer}
                onChange={(e) => setReviewer(e.target.value)}
                className="rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-white"
              />
              <input
                type="text"
                placeholder="Reviewer comments (optional)"
                value={comment}
                onChange={(e) => setComment(e.target.value)}
                className="rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-white"
              />
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-800">
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={busy}
                  onClick={handleVerify}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-slate-700 bg-navy-950 hover:bg-slate-800 text-xs font-semibold text-white"
                >
                  <Play className="w-3.5 h-3.5 text-cyan-400" /> Run Verification
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={handleRetry}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-slate-700 bg-navy-950 hover:bg-slate-800 text-xs font-semibold text-white"
                >
                  <RefreshCw className="w-3.5 h-3.5 text-blue-400" /> Request Another Repair
                </button>
              </div>

              <div className="flex flex-wrap gap-3">
                <button
                  type="button"
                  disabled={busy || selected.status === "REJECTED"}
                  onClick={handleReject}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-red-500/40 bg-red-500/10 hover:bg-red-500/20 disabled:opacity-40 text-xs font-semibold text-red-200"
                >
                  <XCircle className="w-4 h-4" /> Reject Repair
                </button>
                <button
                  type="button"
                  disabled={busy || !canApprove}
                  onClick={() => setApproveModalOpen(true)}
                  className="inline-flex items-center gap-1.5 px-5 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-40 text-xs font-bold text-white"
                >
                  <CheckCircle2 className="w-4 h-4" /> Approve Repair
                </button>
              </div>
            </div>
          </div>
        </>
      )}

      {/* Full Diff Modal */}
      {diffModalOpen && selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4">
          <div className="w-full max-w-3xl rounded-2xl border border-slate-700 bg-navy-900 p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-white">Full Unified Patch Diff</h3>
              <button
                type="button"
                onClick={() => setDiffModalOpen(false)}
                className="text-xs text-slate-400 hover:text-white"
              >
                Close
              </button>
            </div>
            <pre className="rounded-xl bg-navy-950 border border-slate-800 p-4 text-xs font-mono text-slate-200 overflow-auto max-h-[65vh]">
              {selected.patches.map((p) => p.unified_diff).join("\n\n")}
            </pre>
          </div>
        </div>
      )}

      {/* Explicit Approval Confirmation Modal */}
      {approveModalOpen && selected && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4">
          <div className="w-full max-w-lg rounded-2xl border border-slate-700 bg-navy-900 p-6 space-y-4">
            <div className="flex items-center gap-2 text-emerald-300 font-bold text-base">
              <GitBranch className="w-5 h-5" /> Confirm Human Repair Approval
            </div>
            <p className="text-xs text-slate-300 leading-relaxed">
              ImpactGuard AI never auto-merges into <code>main</code> or pushes to remotes.
              Choose the authorized local action below:
            </p>

            <div className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-400 mb-1">Intended Operation</label>
                <select
                  value={intendedAction}
                  onChange={(e) =>
                    setIntendedAction(
                      e.target.value as "APPLY_TO_REPAIR_BRANCH" | "RECORD_APPROVAL_ONLY"
                    )
                  }
                  className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-white"
                >
                  <option value="APPLY_TO_REPAIR_BRANCH">
                    Commit patch to isolated local repair branch (never main)
                  </option>
                  <option value="RECORD_APPROVAL_ONLY">
                    Record human approval only (no Git commit)
                  </option>
                </select>
              </div>

              {intendedAction === "APPLY_TO_REPAIR_BRANCH" && (
                <div>
                  <label className="block text-slate-400 mb-1">Target Repair Branch</label>
                  <input
                    type="text"
                    value={targetBranch}
                    onChange={(e) => setTargetBranch(e.target.value)}
                    className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 font-mono text-white"
                  />
                </div>
              )}

              <label className="flex items-start gap-2 pt-1 cursor-pointer text-slate-200">
                <input
                  type="checkbox"
                  checked={confirmChecked}
                  onChange={(e) => setConfirmChecked(e.target.checked)}
                  className="mt-0.5 rounded border-slate-600 bg-navy-950"
                />
                <span>
                  I have reviewed the side-by-side diff and verification results, and
                  authorize this action as <strong>{reviewer}</strong>.
                </span>
              </label>
            </div>

            <div className="flex justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => setApproveModalOpen(false)}
                className="px-4 py-2 rounded-lg text-xs text-slate-300 hover:bg-slate-800"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={busy || !confirmChecked}
                onClick={handleApproveSubmit}
                className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-40 text-xs font-bold text-white"
              >
                {busy ? "Applying..." : "Confirm & Approve"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
