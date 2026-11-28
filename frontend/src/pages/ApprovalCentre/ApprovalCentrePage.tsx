import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { CheckSquare } from "lucide-react";
import { StatusBadge } from "../../components/Badges";
import { api } from "../../services/api";
import { useProject } from "../../store/ProjectContext";
import type { ApprovalRecordDTO } from "../../types";

export function ApprovalCentrePage() {
  const navigate = useNavigate();
  const { activeProjectId } = useProject();
  const [approvals, setApprovals] = useState<ApprovalRecordDTO[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listApprovals(activeProjectId ?? undefined)
      .then(setApprovals)
      .catch((e) => setError(e.message));
  }, [activeProjectId]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Approval & Audit Centre</h1>
        <p className="text-sm text-slate-400 mt-1">
          Immutable log of human review decisions, target branches, and repository operation status.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200">
          {error}
        </div>
      )}

      <div className="rounded-2xl border border-slate-800 bg-navy-900 overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-800 flex items-center gap-2">
          <CheckSquare className="w-4 h-4 text-emerald-400" />
          <h2 className="text-sm font-semibold text-white">
            Approval Decisions ({approvals.length})
          </h2>
        </div>

        {approvals.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-400">
            No repair approvals or rejections recorded yet.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-navy-950/70 text-xs uppercase text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="px-4 py-3">Repair</th>
                  <th className="px-4 py-3">Reviewer</th>
                  <th className="px-4 py-3">Decision</th>
                  <th className="px-4 py-3">Action / Branch</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {approvals.map((a) => (
                  <tr
                    key={a.id}
                    onClick={() => navigate(`/repairs/${a.repair_id}`)}
                    className="hover:bg-slate-800/40 cursor-pointer"
                  >
                    <td className="px-4 py-3 font-mono text-xs text-cyan-300">
                      {a.repair_id.slice(0, 8)}
                    </td>
                    <td className="px-4 py-3 text-white">{a.reviewer}</td>
                    <td className="px-4 py-3">
                      <StatusBadge
                        status={a.decision === "APPROVE" ? "APPROVED" : "REJECTED"}
                      />
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-300">
                      <div>{a.intended_action}</div>
                      {a.target_branch && (
                        <div className="font-mono text-cyan-300">{a.target_branch}</div>
                      )}
                      {a.operation_detail && (
                        <div className="text-slate-400 mt-0.5">{a.operation_detail}</div>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={a.operation_status} />
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-400">
                      {new Date(a.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
