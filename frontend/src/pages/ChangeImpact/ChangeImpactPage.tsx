import React, { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Background, Controls, Edge, MarkerType, Node, ReactFlow } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { AlertCircle, CheckCircle2, Info, Zap } from "lucide-react";
import { ConfidenceBadge, SeverityBadge } from "../../components/Badges";
import { api } from "../../services/api";
import { useProject } from "../../store/ProjectContext";
import type { AnalysisReportDTO, ChangeCategory, ComponentDTO } from "../../types";

const CATEGORIES: Array<{ value: ChangeCategory; label: string }> = [
  { value: "API_CONTRACT_CHANGE", label: "API Contract Change" },
  { value: "DATABASE_SCHEMA_CHANGE", label: "Database Schema Change" },
  { value: "FUNCTION_SIGNATURE_CHANGE", label: "Function Signature Change" },
  { value: "COMPONENT_REMOVAL", label: "Component or Module Removal" },
  { value: "DEPENDENCY_UPGRADE", label: "Dependency Upgrade" },
  { value: "AUTH_CHANGE", label: "Authentication / Authorization Change" },
  { value: "CONFIG_CHANGE", label: "Configuration Change" },
  { value: "GENERAL_MODIFICATION", label: "General Code Modification" },
];

export function ChangeImpactPage() {
  const [searchParams] = useSearchParams();
  const { activeProject, activeProjectId } = useProject();

  const [components, setComponents] = useState<ComponentDTO[]>([]);
  const [targetComponentId, setTargetComponentId] = useState(
    searchParams.get("componentId") ?? ""
  );
  const [category, setCategory] = useState<ChangeCategory>("API_CONTRACT_CHANGE");
  const [description, setDescription] = useState(
    "Rename display_name to full_name in user profile response payload"
  );
  const [report, setReport] = useState<AnalysisReportDTO | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const rid = searchParams.get("reportId");
    if (rid) {
      api
        .getImpactReport(rid)
        .then(setReport)
        .catch((e) => setError(e.message));
    }
  }, [searchParams]);

  useEffect(() => {
    if (!activeProjectId) return;
    api
      .listComponents(activeProjectId)
      .then((list) => {
        setComponents(list);
        const paramComp = searchParams.get("componentId");
        if (paramComp && list.some((c) => c.id === paramComp)) {
          setTargetComponentId(paramComp);
        } else if (!targetComponentId && list.length > 0) {
          const preferred =
            list.find((c) => c.file_path.includes("user_service")) ?? list[0];
          setTargetComponentId(preferred.id);
        }
      })
      .catch((e) => setError(e.message));
  }, [activeProjectId]);

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeProjectId || !targetComponentId) return;
    setBusy(true);
    setError(null);
    try {
      const result = await api.analyzeImpact({
        project_id: activeProjectId,
        target_component_id: targetComponentId,
        category,
        description: description.trim(),
      });
      setReport(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Impact analysis failed.");
    } finally {
      setBusy(false);
    }
  };

  const { impactNodes, impactEdges } = useMemo(() => {
    if (!report) return { impactNodes: [], impactEdges: [] };
    const nodes: Node[] = report.impact_graph.nodes.map((n, idx) => {
      const isTarget = n.id === report.impact_graph.target_id;
      const finding = report.findings.find((f) => f.affected_component_id === n.id);
      const border = isTarget
        ? "#ef4444"
        : finding?.dependency_depth === 1
        ? "#f97316"
        : "#3b82f6";
      return {
        id: n.id,
        position: { x: (idx % 3) * 260 + 30, y: Math.floor(idx / 3) * 115 + 30 },
        data: {
          label: (
            <div>
              <div className="text-[10px] uppercase text-slate-400">
                {isTarget
                  ? "TARGET CHANGE"
                  : finding
                  ? `IMPACT DEPTH ${finding.dependency_depth}`
                  : n.component_type}
              </div>
              <div className="font-mono text-xs font-bold text-white truncate max-w-[200px]">
                {n.name}
              </div>
              <div className="text-[10px] font-mono text-slate-400 truncate max-w-[200px]">
                {n.file_path}
              </div>
            </div>
          ),
        },
        style: {
          background: isTarget ? "#450a0a" : "#0f172a",
          border: `2px solid ${border}`,
          borderRadius: 12,
          padding: 10,
          width: 220,
        },
      };
    });

    const edges: Edge[] = report.impact_graph.edges.map((e) => ({
      id: e.id,
      source: e.source_id,
      target: e.target_id,
      label: e.relationship_type,
      animated: true,
      markerEnd: { type: MarkerType.ArrowClosed },
      style: {
        stroke: e.confidence === "CONFIRMED" ? "#38bdf8" : "#f59e0b",
        strokeWidth: 2,
      },
      labelStyle: { fill: "#94a3b8", fontSize: 10 },
    }));
    return { impactNodes: nodes, impactEdges: edges };
  }, [report]);

  if (!activeProject) {
    return (
      <div className="rounded-2xl border border-slate-800 bg-navy-900/70 p-8 text-center text-sm text-slate-400">
        Connect and scan a project first to run pre-change impact analysis.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">Pre-Change Impact Analysis</h1>
        <p className="text-sm text-slate-400 mt-1">
          Predict direct and indirect downstream consequences before modifying{" "}
          <span className="text-white font-medium">{activeProject.name}</span>.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200">
          {error}
        </div>
      )}

      {/* Proposal Form */}
      <form
        onSubmit={handleAnalyze}
        className="rounded-2xl border border-slate-800 bg-navy-900/90 p-5 grid md:grid-cols-12 gap-4 items-end"
      >
        <div className="md:col-span-4">
          <label className="block text-xs font-medium text-slate-300 mb-1">
            Target Component or Module
          </label>
          <select
            value={targetComponentId}
            onChange={(e) => setTargetComponentId(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-white font-mono"
          >
            {components.map((c) => (
              <option key={c.id} value={c.id}>
                {c.file_path} :: {c.name} ({c.component_type})
              </option>
            ))}
          </select>
        </div>

        <div className="md:col-span-3">
          <label className="block text-xs font-medium text-slate-300 mb-1">
            Change Category
          </label>
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value as ChangeCategory)}
            className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-white"
          >
            {CATEGORIES.map((cat) => (
              <option key={cat.value} value={cat.value}>
                {cat.label}
              </option>
            ))}
          </select>
        </div>

        <div className="md:col-span-3">
          <label className="block text-xs font-medium text-slate-300 mb-1">
            Intended Modification
          </label>
          <input
            type="text"
            required
            minLength={3}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-white"
          />
        </div>

        <div className="md:col-span-2">
          <button
            type="submit"
            disabled={busy || !targetComponentId}
            className="w-full inline-flex items-center justify-center gap-2 py-2 px-4 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-sm font-semibold text-white"
          >
            <Zap className="w-4 h-4" />
            {busy ? "Analysing..." : "Run Impact"}
          </button>
        </div>
      </form>

      {report && (
        <div className="space-y-6">
          {/* Summary Banner */}
          <div className="rounded-2xl border border-slate-800 bg-navy-900 p-5 flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="text-xs text-slate-400">Analysed Target</div>
              <div className="text-lg font-bold text-white font-mono">
                {report.target_component_name}
              </div>
              <div className="text-xs text-slate-400 mt-1">{report.description}</div>
            </div>
            <div className="flex flex-wrap items-center gap-4">
              <div className="text-center">
                <div className="text-[11px] text-slate-400 mb-1">Impact Severity</div>
                <SeverityBadge severity={report.overall_severity} />
              </div>
              <div className="text-center">
                <div className="text-[11px] text-slate-400 mb-1">Evidence Confidence</div>
                <ConfidenceBadge confidence={report.overall_confidence} />
              </div>
              <div className="text-center px-3 border-l border-slate-800">
                <div className="text-xl font-bold text-orange-400">
                  {report.direct_impact_count}
                </div>
                <div className="text-[11px] text-slate-400">Direct</div>
              </div>
              <div className="text-center px-3 border-l border-slate-800">
                <div className="text-xl font-bold text-blue-400">
                  {report.indirect_impact_count}
                </div>
                <div className="text-[11px] text-slate-400">Indirect</div>
              </div>
            </div>
          </div>

          {/* Visual Impact Subgraph */}
          <div className="h-[320px] rounded-2xl border border-slate-800 bg-navy-900/90 overflow-hidden">
            <ReactFlow nodes={impactNodes} edges={impactEdges} fitView>
              <Background color="#1e293b" gap={16} />
              <Controls />
            </ReactFlow>
          </div>

          {/* Affected Components Table */}
          <div className="rounded-2xl border border-slate-800 bg-navy-900 overflow-hidden">
            <div className="px-5 py-3.5 border-b border-slate-800 font-semibold text-sm text-white">
              Downstream Impact Findings ({report.findings.length})
            </div>
            {report.findings.length === 0 ? (
              <div className="p-6 text-sm text-slate-400">
                No downstream dependents found in static AST analysis for this component.
              </div>
            ) : (
              <div className="divide-y divide-slate-800">
                {report.findings.map((f) => (
                  <div key={f.id} className="p-4 space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <span className="font-mono text-sm font-bold text-white">
                          {f.affected_file}:{f.start_line}-{f.end_line}
                        </span>
                        <span className="ml-2 text-xs text-cyan-300 font-mono">
                          ({f.affected_name})
                        </span>
                      </div>
                      <div className="flex items-center gap-2">
                        <span className="text-xs px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                          Depth {f.dependency_depth}
                        </span>
                        <SeverityBadge severity={f.severity} />
                        <ConfidenceBadge confidence={f.confidence} />
                      </div>
                    </div>
                    <div className="text-xs font-mono text-slate-400">
                      Path: {f.dependency_path.join(" → ")}
                    </div>
                    <p className="text-xs text-slate-300">{f.potential_consequences}</p>
                    <p className="text-[11px] text-slate-500">Evidence: {f.reason}</p>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Recommended Tests + Uncertainties */}
          <div className="grid md:grid-cols-2 gap-5">
            <div className="rounded-2xl border border-slate-800 bg-navy-900 p-5 space-y-2">
              <div className="flex items-center gap-2 text-sm font-semibold text-emerald-300">
                <CheckCircle2 className="w-4 h-4" /> Recommended Verification Checks
              </div>
              <ul className="space-y-1.5 text-xs font-mono text-slate-300">
                {report.recommended_tests.map((t, i) => (
                  <li key={i} className="bg-navy-950 border border-slate-800 rounded px-3 py-2">
                    {t}
                  </li>
                ))}
              </ul>
            </div>

            <div className="rounded-2xl border border-amber-500/30 bg-amber-500/5 p-5 space-y-2">
              <div className="flex items-center gap-2 text-sm font-semibold text-amber-300">
                <Info className="w-4 h-4" /> Uncertainty & Static Analysis Limitations
              </div>
              <ul className="space-y-1.5 text-xs text-slate-300 list-disc pl-4">
                {report.uncertainties_and_limitations.map((u, i) => (
                  <li key={i}>{u}</li>
                ))}
              </ul>
              <div className="pt-2 flex items-center gap-1.5 text-[11px] text-slate-400">
                <AlertCircle className="w-3.5 h-3.5" />
                Predicted risks are not guaranteed failures; verify with automated tests.
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
