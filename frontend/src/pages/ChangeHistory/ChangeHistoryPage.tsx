import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { History } from "lucide-react";
import { ConfidenceBadge, SeverityBadge } from "../../components/Badges";
import { api } from "../../services/api";
import { useProject } from "../../store/ProjectContext";
import type { AnalysisReportDTO, AuditEventDTO } from "../../types";

export function ChangeHistoryPage() {
  const navigate = useNavigate();
  const { activeProjectId } = useProject();
  const [reports, setReports] = useState<AnalysisReportDTO[]>([]);
  const [audits, setAudits] = useState<AuditEventDTO[]>([]);

  useEffect(() => {
    Promise.all([
      api.listImpactReports(activeProjectId ?? undefined).catch(() => []),
      api.listAuditEvents(activeProjectId ?? undefined).catch(() => []),
    ]).then(([reps, auds]) => {
      setReports(reps);
      setAudits(auds);
    });
  }, [activeProjectId]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Change History & Audit Log</h1>
        <p className="text-sm text-slate-400 mt-1">
          Complete history of impact analyses, scans, monitoring events, and repair actions.
        </p>
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="rounded-2xl border border-slate-800 bg-navy-900 overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-800 font-semibold text-sm text-white">
            Impact Reports ({reports.length})
          </div>
          <div className="divide-y divide-slate-800 max-h-[500px] overflow-y-auto">
            {reports.length === 0 ? (
              <div className="p-6 text-sm text-slate-400">No impact reports yet.</div>
            ) : (
              reports.map((r) => (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => navigate(`/impact?reportId=${r.id}`)}
                  className="w-full text-left p-4 hover:bg-slate-800/40 space-y-1.5"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-cyan-300">
                      {r.target_component_name}
                    </span>
                    <div className="flex gap-1.5">
                      <SeverityBadge severity={r.overall_severity} />
                      <ConfidenceBadge confidence={r.overall_confidence} />
                    </div>
                  </div>
                  <div className="text-xs text-slate-300">{r.description}</div>
                  <div className="text-[11px] text-slate-500">
                    {new Date(r.created_at).toLocaleString()} • {r.direct_impact_count} direct,{" "}
                    {r.indirect_impact_count} indirect
                  </div>
                </button>
              ))
            )}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-navy-900 overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-800 font-semibold text-sm text-white flex items-center gap-2">
            <History className="w-4 h-4 text-blue-400" /> Security & System Audit Trail ({audits.length})
          </div>
          <div className="divide-y divide-slate-800 max-h-[500px] overflow-y-auto">
            {audits.length === 0 ? (
              <div className="p-6 text-sm text-slate-400">No audit events recorded yet.</div>
            ) : (
              audits.map((a) => (
                <div key={a.id} className="p-4 text-xs space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-semibold text-white">{a.action}</span>
                    <span className="text-slate-500">
                      {new Date(a.created_at).toLocaleString()}
                    </span>
                  </div>
                  <div className="text-slate-400">
                    Actor: <span className="text-slate-200">{a.actor}</span> • Resource:{" "}
                    <span className="font-mono">{a.resource_type}</span>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
