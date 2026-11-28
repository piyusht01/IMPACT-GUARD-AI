import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Cpu,
  GitBranch,
  Link2,
  ShieldAlert,
  Terminal,
  Wrench,
  Zap,
} from "lucide-react";
import { ConfidenceBadge, SeverityBadge, StatusBadge } from "../../components/Badges";
import { api } from "../../services/api";
import { useProject } from "../../store/ProjectContext";
import type { DashboardSummaryDTO } from "../../types";

export function DashboardPage() {
  const navigate = useNavigate();
  const { activeProjectId } = useProject();
  const [summary, setSummary] = useState<DashboardSummaryDTO | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    api
      .getDashboard(activeProjectId ?? undefined)
      .then((data) => {
        setSummary(data);
        setError(null);
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : "Failed to load dashboard.");
      })
      .finally(() => setLoading(false));
  }, [activeProjectId]);

  const metrics = [
    {
      label: "Components Analysed",
      value: summary?.components_analysed ?? 0,
      icon: Cpu,
      color: "text-blue-400",
    },
    {
      label: "Analyses Completed",
      value: summary?.analyses_completed ?? 0,
      icon: Zap,
      color: "text-cyan-400",
    },
    {
      label: "High-Risk Dependencies",
      value: summary?.high_risk_dependencies ?? 0,
      icon: ShieldAlert,
      color: "text-orange-400",
    },
    {
      label: "Open Runtime Issues",
      value: summary?.open_runtime_issues ?? 0,
      icon: AlertTriangle,
      color: "text-red-400",
    },
    {
      label: "Repairs Awaiting Approval",
      value: summary?.repairs_awaiting_approval ?? 0,
      icon: Wrench,
      color: "text-amber-400",
    },
    {
      label: "Verified Repairs",
      value: summary?.verified_repairs ?? 0,
      icon: CheckCircle2,
      color: "text-emerald-400",
    },
  ];

  return (
    <div className="space-y-6">
      {/* Welcome & Action Panel */}
      <div className="rounded-2xl border border-slate-800/90 bg-gradient-to-r from-navy-900 via-navy-900 to-blue-950/40 p-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Good morning</h1>
          <p className="text-sm text-slate-300 mt-1">
            Understand the impact of system changes before they become incidents.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={() => navigate("/dependencies")}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-slate-700 bg-navy-950 hover:bg-slate-800 text-sm font-medium text-slate-200 transition"
          >
            <GitBranch className="w-4 h-4 text-cyan-400" /> View Dependency Map
          </button>
          <button
            type="button"
            onClick={() => navigate("/impact")}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-sm font-semibold text-white transition"
          >
            <Zap className="w-4 h-4" /> Analyse a Change
          </button>
          <button
            type="button"
            onClick={() => navigate("/connect")}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-blue-500/40 bg-blue-600/15 hover:bg-blue-600/25 text-sm font-medium text-blue-300 transition"
          >
            <Terminal className="w-4 h-4" /> Connect VS Code
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-4 text-sm text-red-200">
          {error}
        </div>
      )}

      {/* Metric Cards (100% from DB) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        {metrics.map((m) => {
          const Icon = m.icon;
          return (
            <div
              key={m.label}
              className="rounded-xl border border-slate-800 bg-navy-900/90 p-4 flex flex-col justify-between"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-400">{m.label}</span>
                <Icon className={`w-4 h-4 ${m.color}`} />
              </div>
              <div className="text-2xl font-bold text-white mt-3">
                {loading ? "—" : m.value}
              </div>
            </div>
          );
        })}
      </div>

      {/* Empty State vs Recent Activity Table */}
      {!loading && summary && summary.project_count === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-700 bg-navy-900/50 p-10 text-center space-y-4">
          <Link2 className="w-10 h-10 text-blue-400 mx-auto" />
          <h2 className="text-lg font-semibold text-white">
            No project connected yet
          </h2>
          <p className="text-sm text-slate-400 max-w-md mx-auto">
            Connect a local workspace, VS Code project, GitHub repository, ZIP archive,
            or the bundled PulseLedger demo project to generate real dependency metrics.
          </p>
          <button
            type="button"
            onClick={() => navigate("/connect")}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-sm font-semibold text-white"
          >
            Connect Your First Project
          </button>
        </div>
      ) : (
        <div className="rounded-2xl border border-slate-800 bg-navy-900/90 overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-800 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Activity className="w-4 h-4 text-cyan-400" />
              <h2 className="text-sm font-semibold text-white">Recent Risk Activity</h2>
            </div>
            <span className="text-xs text-slate-400">
              {summary?.active_project
                ? `Active Project: ${summary.active_project.name}`
                : "All Projects"}
            </span>
          </div>

          {!summary || summary.recent_activity.length === 0 ? (
            <div className="p-8 text-center text-sm text-slate-400">
              No change-impact analyses or repair proposals recorded yet for this project.
              Run a{" "}
              <button
                type="button"
                onClick={() => navigate("/impact")}
                className="text-blue-400 hover:underline"
              >
                Change Impact Analysis
              </button>{" "}
              to populate real findings.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-navy-950/70 text-xs uppercase text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="px-4 py-3">Change / Analysis</th>
                    <th className="px-4 py-3">Target Component</th>
                    <th className="px-4 py-3">Date</th>
                    <th className="px-4 py-3">Affected</th>
                    <th className="px-4 py-3">Impact Severity</th>
                    <th className="px-4 py-3">Confidence</th>
                    <th className="px-4 py-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {summary.recent_activity.map((row) => (
                    <tr
                      key={`${row.kind}-${row.id}`}
                      onClick={() => navigate(row.route)}
                      className="hover:bg-slate-800/40 cursor-pointer transition"
                    >
                      <td className="px-4 py-3 font-medium text-white">{row.title}</td>
                      <td className="px-4 py-3 font-mono text-xs text-cyan-300">
                        {row.target_component}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-400">
                        {new Date(row.date).toLocaleString()}
                      </td>
                      <td className="px-4 py-3 text-slate-200">{row.affected_count}</td>
                      <td className="px-4 py-3">
                        <SeverityBadge severity={row.severity} />
                      </td>
                      <td className="px-4 py-3">
                        <ConfidenceBadge confidence={row.confidence} />
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge status={row.status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
