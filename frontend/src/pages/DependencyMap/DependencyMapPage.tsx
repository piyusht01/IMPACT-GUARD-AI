import React, { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Background,
  Controls,
  Edge,
  MarkerType,
  Node,
  ReactFlow,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { GitBranch, RefreshCw } from "lucide-react";
import { ConfidenceBadge } from "../../components/Badges";
import { api } from "../../services/api";
import { useProject } from "../../store/ProjectContext";
import type { ComponentDTO, DependencyGraphResponse } from "../../types";

export function DependencyMapPage() {
  const navigate = useNavigate();
  const { activeProject, activeProjectId } = useProject();

  const [graphData, setGraphData] = useState<DependencyGraphResponse | null>(null);
  const [confidenceFilter, setConfidenceFilter] = useState("ALL");
  const [languageFilter, setLanguageFilter] = useState("ALL");
  const [hideContains, setHideContains] = useState(true);
  const [selectedNode, setSelectedNode] = useState<ComponentDTO | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadGraph = async (pid: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getDependencyGraph(pid);
      setGraphData(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dependency graph.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setSelectedNode(null);
    if (activeProjectId) loadGraph(activeProjectId);
  }, [activeProjectId]);

  const { flowNodes, flowEdges } = useMemo(() => {
    if (!graphData) return { flowNodes: [], flowEdges: [] };

    const filteredEdges = graphData.edges.filter((e) => {
      if (hideContains && e.relationship_type === "CONTAINS") return false;
      if (confidenceFilter !== "ALL" && e.confidence !== confidenceFilter) return false;
      return true;
    });

    const filteredNodes = graphData.nodes.filter((n) => {
      if (languageFilter !== "ALL" && n.language !== languageFilter) return false;
      if (hideContains && n.component_type === "FUNCTION") {
        // Keep functions that participate in cross-file/API/DB edges
        return filteredEdges.some((e) => e.source_id === n.id || e.target_id === n.id);
      }
      return true;
    }).slice(0, 80);

    const visibleIds = new Set(filteredNodes.map((n) => n.id));
    const cols = 4;

    const nodes: Node[] = filteredNodes.map((n, idx) => {
      const col = idx % cols;
      const row = Math.floor(idx / cols);
      const isSelected = selectedNode?.id === n.id;
      const borderColor =
        n.confidence === "UNKNOWN"
          ? "#a855f7"
          : n.component_type === "API_ROUTE"
          ? "#06b6d4"
          : n.component_type === "REACT_COMPONENT"
          ? "#3b82f6"
          : "#334155";

      return {
        id: n.id,
        position: { x: col * 270 + 40, y: row * 125 + 40 },
        data: {
          label: (
            <div className="text-left">
              <div className="text-[10px] uppercase tracking-wider text-cyan-400">
                {n.component_type} • {n.language}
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
          background: isSelected ? "#1e3a8a" : "#0f172a",
          border: `2px solid ${isSelected ? "#60a5fa" : borderColor}`,
          borderRadius: 12,
          padding: 10,
          width: 225,
          color: "#f8fafc",
        },
      };
    });

    const edges: Edge[] = filteredEdges
      .filter((e) => visibleIds.has(e.source_id) && visibleIds.has(e.target_id))
      .map((e) => ({
        id: e.id,
        source: e.source_id,
        target: e.target_id,
        label: e.relationship_type,
        animated: e.relationship_type === "CALLS_API",
        markerEnd: { type: MarkerType.ArrowClosed },
        style: {
          stroke:
            e.confidence === "CONFIRMED"
              ? "#38bdf8"
              : e.confidence === "INFERRED"
              ? "#f59e0b"
              : "#a855f7",
          strokeDasharray:
            e.confidence === "CONFIRMED"
              ? undefined
              : e.confidence === "INFERRED"
              ? "6 4"
              : "2 4",
          strokeWidth: 2,
        },
        labelStyle: { fill: "#94a3b8", fontSize: 10 },
      }));

    return { flowNodes: nodes, flowEdges: edges };
  }, [graphData, confidenceFilter, languageFilter, hideContains, selectedNode]);

  if (!activeProject) {
    return (
      <div className="rounded-2xl border border-slate-800 bg-navy-900/70 p-8 text-center space-y-3">
        <GitBranch className="w-8 h-8 text-cyan-400 mx-auto" />
        <h2 className="text-lg font-semibold text-white">No Active Project</h2>
        <p className="text-sm text-slate-400">Connect and scan a project to view its dependency graph.</p>
      </div>
    );
  }

  const incomingForSelected =
    selectedNode && graphData
      ? graphData.edges.filter((e) => e.target_id === selectedNode.id)
      : [];
  const outgoingForSelected =
    selectedNode && graphData
      ? graphData.edges.filter((e) => e.source_id === selectedNode.id)
      : [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Dependency Map</h1>
          <p className="text-sm text-slate-400 mt-1">
            Directed graph where <code className="text-cyan-300">A → B</code> means{" "}
            <strong className="text-slate-200">A depends on B</strong>.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <select
            value={confidenceFilter}
            onChange={(e) => setConfidenceFilter(e.target.value)}
            className="rounded-lg border border-slate-700 bg-navy-900 px-3 py-1.5 text-xs text-white"
          >
            <option value="ALL">All Confidence Levels</option>
            <option value="CONFIRMED">CONFIRMED Only</option>
            <option value="INFERRED">INFERRED Only</option>
            <option value="UNKNOWN">UNKNOWN Only</option>
          </select>

          <select
            value={languageFilter}
            onChange={(e) => setLanguageFilter(e.target.value)}
            className="rounded-lg border border-slate-700 bg-navy-900 px-3 py-1.5 text-xs text-white"
          >
            <option value="ALL">All Languages</option>
            <option value="python">Python</option>
            <option value="typescript">TypeScript</option>
            <option value="tsx">TSX</option>
            <option value="javascript">JavaScript</option>
          </select>

          <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={hideContains}
              onChange={(e) => setHideContains(e.target.checked)}
              className="rounded border-slate-600 bg-navy-950"
            />
            Focus on Cross-File Edges
          </label>

          <button
            type="button"
            onClick={() => activeProjectId && loadGraph(activeProjectId)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-700 bg-navy-900 text-xs text-slate-200 hover:bg-slate-800"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200">
          {error}
        </div>
      )}

      {graphData && (
        <div className="flex flex-wrap items-center gap-4 text-xs text-slate-300">
          <span>Nodes: <strong>{graphData.stats.total_nodes}</strong></span>
          <span>Edges: <strong>{graphData.stats.total_edges}</strong></span>
          <span className="text-emerald-300">Confirmed: {graphData.stats.confirmed_edges}</span>
          <span className="text-amber-300">Inferred: {graphData.stats.inferred_edges}</span>
          <span className="text-purple-300">Unknown: {graphData.stats.unknown_edges}</span>
          <span className="text-red-300">Cycles: {graphData.stats.cycles_count}</span>
        </div>
      )}

      <div className="grid lg:grid-cols-12 gap-5">
        <div className="lg:col-span-8 h-[540px] rounded-2xl border border-slate-800 bg-navy-900/90 overflow-hidden">
          {flowNodes.length === 0 ? (
            <div className="h-full flex items-center justify-center text-sm text-slate-400">
              {loading ? "Loading dependency map..." : "No dependency nodes to display for the current filter."}
            </div>
          ) : (
            <ReactFlow
              nodes={flowNodes}
              edges={flowEdges}
              fitView
              onNodeClick={(_, node) => {
                const found = graphData?.nodes.find((n) => n.id === node.id) ?? null;
                setSelectedNode(found);
              }}
            >
              <Background color="#1e293b" gap={18} />
              <Controls />
            </ReactFlow>
          )}
        </div>

        <div className="lg:col-span-4 rounded-2xl border border-slate-800 bg-navy-900/90 p-5 space-y-4">
          {!selectedNode ? (
            <div className="text-sm text-slate-400 py-8 text-center">
              Click any component node in the graph to inspect its incoming & outgoing dependencies.
            </div>
          ) : (
            <>
              <div className="space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs uppercase text-cyan-400 font-semibold">
                    {selectedNode.component_type}
                  </span>
                  <ConfidenceBadge confidence={selectedNode.confidence} />
                </div>
                <h2 className="text-base font-bold text-white font-mono break-all">
                  {selectedNode.qualified_name}
                </h2>
                <p className="text-xs font-mono text-slate-400">
                  {selectedNode.file_path}:{selectedNode.start_line}-{selectedNode.end_line}
                </p>
              </div>

              <button
                type="button"
                onClick={() =>
                  navigate(`/impact?componentId=${encodeURIComponent(selectedNode.id)}`)
                }
                className="w-full py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-xs font-semibold text-white"
              >
                Analyse Change Impact From This Node
              </button>

              <div className="space-y-2 text-xs">
                <div className="font-semibold text-slate-300">
                  Affected If This Changes ({incomingForSelected.length})
                </div>
                <ul className="space-y-1.5 max-h-40 overflow-y-auto">
                  {incomingForSelected.map((e) => (
                    <li
                      key={e.id}
                      className="p-2 rounded-lg bg-navy-950 border border-slate-800"
                    >
                      <div className="font-mono text-white truncate">{e.source_name}</div>
                      <div className="text-slate-400 flex justify-between mt-0.5">
                        <span>{e.relationship_type}</span>
                        <span>{e.confidence}</span>
                      </div>
                    </li>
                  ))}
                  {incomingForSelected.length === 0 && (
                    <li className="text-slate-500">No incoming reverse dependencies.</li>
                  )}
                </ul>
              </div>

              <div className="space-y-2 text-xs">
                <div className="font-semibold text-slate-300">
                  Depends On ({outgoingForSelected.length})
                </div>
                <ul className="space-y-1.5 max-h-40 overflow-y-auto">
                  {outgoingForSelected.map((e) => (
                    <li
                      key={e.id}
                      className="p-2 rounded-lg bg-navy-950 border border-slate-800"
                    >
                      <div className="font-mono text-white truncate">{e.target_name}</div>
                      <div className="text-slate-400 flex justify-between mt-0.5">
                        <span>{e.relationship_type}</span>
                        <span>{e.confidence}</span>
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
