import React, { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { AlertTriangle, Cpu, FileCode2, RefreshCw, Search } from "lucide-react";
import { ConfidenceBadge } from "../../components/Badges";
import { api } from "../../services/api";
import { useProject } from "../../store/ProjectContext";
import type { ComponentDTO, ComponentDetailDTO, ScanSummaryDTO } from "../../types";

export function ProjectAnalysisPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { activeProject, activeProjectId, refreshProjects } = useProject();

  const [scan, setScan] = useState<ScanSummaryDTO | null>(null);
  const [components, setComponents] = useState<ComponentDTO[]>([]);
  const [selectedDetail, setSelectedDetail] = useState<ComponentDetailDTO | null>(null);
  const [query, setQuery] = useState(searchParams.get("q") ?? "");
  const [typeFilter, setTypeFilter] = useState("ALL");
  const [loading, setLoading] = useState(false);
  const [scanning, setScanning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = async (pid: string) => {
    setLoading(true);
    setError(null);
    try {
      const [s, comps] = await Promise.all([
        api.getLatestScan(pid).catch(() => null),
        api.listComponents(pid),
      ]);
      setScan(s);
      setComponents(comps);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load scan data.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setSelectedDetail(null);
    if (activeProjectId) {
      loadData(activeProjectId);
    } else {
      setScan(null);
      setComponents([]);
    }
  }, [activeProjectId]);

  const handleRescan = async () => {
    if (!activeProjectId) return;
    setScanning(true);
    setError(null);
    try {
      await api.scanProject(activeProjectId);
      await refreshProjects();
      await loadData(activeProjectId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Re-scan failed.");
    } finally {
      setScanning(false);
    }
  };

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return components.filter((c) => {
      if (typeFilter !== "ALL" && c.component_type !== typeFilter) return false;
      if (!q) return true;
      return (
        c.name.toLowerCase().includes(q) ||
        c.qualified_name.toLowerCase().includes(q) ||
        c.file_path.toLowerCase().includes(q)
      );
    });
  }, [components, query, typeFilter]);

  if (!activeProject) {
    return (
      <div className="rounded-2xl border border-slate-800 bg-navy-900/70 p-8 text-center space-y-3">
        <Cpu className="w-8 h-8 text-blue-400 mx-auto" />
        <h2 className="text-lg font-semibold text-white">No Active Project</h2>
        <p className="text-sm text-slate-400">
          Connect and scan a project to inspect extracted AST symbols and dependencies.
        </p>
        <button
          type="button"
          onClick={() => navigate("/connect")}
          className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-sm font-semibold text-white"
        >
          Connect Project
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Project Intelligence</h1>
          <p className="text-sm text-slate-400 mt-1">
            AST symbol inventory, package manifests, and snapshot freshness for{" "}
            <span className="text-white font-medium">{activeProject.name}</span>.
          </p>
        </div>

        <button
          type="button"
          disabled={scanning}
          onClick={handleRescan}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-sm font-semibold text-white"
        >
          <RefreshCw className={`w-4 h-4 ${scanning ? "animate-spin" : ""}`} />
          {scanning ? "Scanning..." : "Re-scan Project"}
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200">
          {error}
        </div>
      )}

      {scan && scan.stale_files_count > 0 && (
        <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 px-4 py-3 flex items-center justify-between gap-3 text-sm text-amber-200">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-400" />
            <span>
              {scan.stale_files_count} file(s) changed on disk since Scan v{scan.version}.
              Re-scan to update line ranges and dependency edges.
            </span>
          </div>
          <button
            type="button"
            onClick={handleRescan}
            className="px-3 py-1 rounded bg-amber-500/20 border border-amber-400/40 text-xs font-semibold"
          >
            Refresh Snapshot
          </button>
        </div>
      )}

      {scan && (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
          <div className="rounded-xl border border-slate-800 bg-navy-900 p-4">
            <div className="text-xs text-slate-400">Scan Version</div>
            <div className="text-xl font-bold text-white mt-1">v{scan.version}</div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-navy-900 p-4">
            <div className="text-xs text-slate-400">Files Scanned</div>
            <div className="text-xl font-bold text-white mt-1">{scan.files_scanned}</div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-navy-900 p-4">
            <div className="text-xs text-slate-400">Excluded Safely</div>
            <div className="text-xl font-bold text-emerald-400 mt-1">{scan.files_excluded}</div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-navy-900 p-4">
            <div className="text-xs text-slate-400">Cycles Detected</div>
            <div className="text-xl font-bold text-amber-400 mt-1">{scan.cycles_detected}</div>
          </div>
          <div className="rounded-xl border border-slate-800 bg-navy-900 p-4">
            <div className="text-xs text-slate-400">Languages</div>
            <div className="text-sm font-mono text-cyan-300 mt-2">
              {scan.detected_languages.join(", ") || "—"}
            </div>
          </div>
        </div>
      )}

      <div className="grid lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 rounded-2xl border border-slate-800 bg-navy-900/90 overflow-hidden">
          <div className="p-4 border-b border-slate-800 flex flex-wrap gap-3 items-center justify-between">
            <div className="relative flex-1 min-w-[200px]">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Filter symbols or file paths..."
                className="w-full rounded-lg border border-slate-700 bg-navy-950 pl-9 pr-3 py-1.5 text-sm text-white"
              />
            </div>
            <select
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
              className="rounded-lg border border-slate-700 bg-navy-950 px-3 py-1.5 text-sm text-slate-200"
            >
              <option value="ALL">All Types</option>
              <option value="MODULE">MODULE</option>
              <option value="API_ROUTE">API_ROUTE</option>
              <option value="FUNCTION">FUNCTION</option>
              <option value="CLASS">CLASS</option>
              <option value="REACT_COMPONENT">REACT_COMPONENT</option>
              <option value="DB_MODEL">DB_MODEL</option>
            </select>
          </div>

          <div className="max-h-[480px] overflow-y-auto divide-y divide-slate-800/70">
            {loading ? (
              <div className="p-6 text-sm text-slate-400">Loading symbols...</div>
            ) : filtered.length === 0 ? (
              <div className="p-6 text-sm text-slate-400">
                No matching symbols found. Run a scan if this project has not been scanned yet.
              </div>
            ) : (
              filtered.map((c) => (
                <button
                  key={c.id}
                  type="button"
                  onClick={() =>
                    api
                      .getComponentDetail(activeProject.id, c.id)
                      .then(setSelectedDetail)
                      .catch((e) => setError(e.message))
                  }
                  className="w-full text-left px-4 py-3 hover:bg-slate-800/50 transition flex items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-sm font-semibold text-white truncate">
                        {c.name}
                      </span>
                      <span className="text-[11px] px-1.5 py-0.5 rounded bg-slate-800 text-cyan-300">
                        {c.component_type}
                      </span>
                      {c.is_stale && (
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300">
                          STALE
                        </span>
                      )}
                    </div>
                    <div className="text-xs font-mono text-slate-400 truncate mt-0.5">
                      {c.file_path}:{c.start_line}-{c.end_line}
                    </div>
                  </div>
                  <ConfidenceBadge confidence={c.confidence} />
                </button>
              ))
            )}
          </div>
        </div>

        {/* Component Detail Inspector */}
        <div className="lg:col-span-5 rounded-2xl border border-slate-800 bg-navy-900/90 p-5 space-y-4">
          {!selectedDetail ? (
            <div className="h-full flex flex-col items-center justify-center text-center py-12 text-slate-400 space-y-2">
              <FileCode2 className="w-8 h-8 text-slate-600" />
              <p className="text-sm">Select any symbol to inspect its source lines and dependencies.</p>
            </div>
          ) : (
            <>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="text-base font-bold text-white font-mono">
                    {selectedDetail.component.qualified_name}
                  </h3>
                  <p className="text-xs text-slate-400 mt-0.5">
                    {selectedDetail.component.file_path}:{selectedDetail.component.start_line}-
                    {selectedDetail.component.end_line}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() =>
                    navigate(
                      `/impact?componentId=${encodeURIComponent(selectedDetail.component.id)}`
                    )
                  }
                  className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-xs font-semibold text-white shrink-0"
                >
                  Analyse Change Impact
                </button>
              </div>

              {selectedDetail.component.signature && (
                <div className="rounded-lg bg-navy-950 border border-slate-800 px-3 py-2 text-xs font-mono text-cyan-300">
                  {selectedDetail.component.signature}
                </div>
              )}

              <div>
                <div className="text-xs font-semibold text-slate-400 mb-1.5">
                  Source Excerpt
                </div>
                <pre className="rounded-xl bg-navy-950 border border-slate-800 p-3 text-xs font-mono text-slate-200 overflow-x-auto max-h-52">
                  {selectedDetail.source_excerpt || "(No source excerpt available)"}
                </pre>
              </div>

              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-xl bg-navy-950 border border-slate-800 p-3">
                  <div className="font-semibold text-slate-300 mb-1.5">
                    Depends On ({selectedDetail.depends_on.length})
                  </div>
                  <ul className="space-y-1 text-slate-400 max-h-28 overflow-y-auto">
                    {selectedDetail.depends_on.map((e) => (
                      <li key={e.id} className="truncate font-mono">
                        → {e.target_name} ({e.confidence})
                      </li>
                    ))}
                  </ul>
                </div>
                <div className="rounded-xl bg-navy-950 border border-slate-800 p-3">
                  <div className="font-semibold text-slate-300 mb-1.5">
                    Depended On By ({selectedDetail.depended_on_by.length})
                  </div>
                  <ul className="space-y-1 text-slate-400 max-h-28 overflow-y-auto">
                    {selectedDetail.depended_on_by.map((e) => (
                      <li key={e.id} className="truncate font-mono">
                        ← {e.source_name} ({e.confidence})
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
