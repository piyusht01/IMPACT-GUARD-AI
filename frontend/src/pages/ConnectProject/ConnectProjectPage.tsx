import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  CheckCircle2,
  FolderGit2,
  FolderOpen,
  Play,
  ShieldCheck,
  Terminal,
  Trash2,
  Upload,
} from "lucide-react";
import { api } from "../../services/api";
import { useProject } from "../../store/ProjectContext";
import type { DemoProjectInfoDTO, ScanSummaryDTO } from "../../types";

export function ConnectProjectPage() {
  const navigate = useNavigate();
  const { projects, refreshProjects, setActiveProjectId } = useProject();

  const [demoInfo, setDemoInfo] = useState<DemoProjectInfoDTO | null>(null);
  const [name, setName] = useState("");
  const [rootPath, setRootPath] = useState("");
  const [githubUrl, setGithubUrl] = useState("");
  const [zipFile, setZipFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastScan, setLastScan] = useState<ScanSummaryDTO | null>(null);

  useEffect(() => {
    api
      .getDemoInfo()
      .then(setDemoInfo)
      .catch(() => {});
  }, []);

  const connectAndScanLocal = async (projName: string, path: string, sourceType: "LOCAL_PATH" | "VSCODE_WORKSPACE") => {
    setError(null);
    setBusy(true);
    try {
      const proj = await api.createProject({
        name: projName,
        source_type: sourceType,
        root_path: path,
      });
      const scan = await api.scanProject(proj.id);
      setLastScan(scan);
      setActiveProjectId(proj.id);
      await refreshProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to connect & scan project.");
    } finally {
      setBusy(false);
    }
  };

  const handleGitHubConnect = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const proj = await api.connectGitHub({ repo_url: githubUrl.trim() });
      const scan = await api.scanProject(proj.id);
      setLastScan(scan);
      setActiveProjectId(proj.id);
      await refreshProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : "GitHub clone failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleZipUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!zipFile) return;
    setError(null);
    setBusy(true);
    try {
      const proj = await api.uploadZipProject(zipFile);
      const scan = await api.scanProject(proj.id);
      setLastScan(scan);
      setActiveProjectId(proj.id);
      await refreshProjects();
    } catch (err) {
      setError(err instanceof Error ? err.message : "ZIP upload failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6 max-w-6xl">
      <div>
        <h1 className="text-2xl font-bold text-white">Connect & Scan Project</h1>
        <p className="text-sm text-slate-400 mt-1">
          Register a local workspace, VS Code extension folder, GitHub repository, or ZIP archive.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-200">
          {error}
        </div>
      )}

      {lastScan && (
        <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 text-sm text-emerald-200">
            <CheckCircle2 className="w-5 h-5 text-emerald-400" />
            <span>
              Scan v{lastScan.version} completed: {lastScan.files_scanned} files scanned,{" "}
              {lastScan.components_found} components, {lastScan.edges_found} dependencies (
              {lastScan.files_excluded} excluded).
            </span>
          </div>
          <button
            type="button"
            onClick={() => navigate("/dependencies")}
            className="px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold text-white"
          >
            Inspect Dependency Map →
          </button>
        </div>
      )}

      {/* Quick Demo Project Card */}
      {demoInfo?.exists && (
        <div className="rounded-2xl border border-blue-500/30 bg-blue-600/10 p-5 flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="text-xs font-semibold uppercase tracking-wider text-cyan-400">
              Bundled End-to-End Judge Demonstration
            </div>
            <h2 className="text-base font-bold text-white">{demoInfo.name}</h2>
            <p className="text-xs font-mono text-slate-300">{demoInfo.root_path}</p>
          </div>
          <button
            type="button"
            disabled={busy}
            onClick={() =>
              connectAndScanLocal(demoInfo.name, demoInfo.root_path, "LOCAL_PATH")
            }
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-sm font-semibold text-white"
          >
            <Play className="w-4 h-4" />
            {busy ? "Scanning..." : "Connect & Scan Demo Project"}
          </button>
        </div>
      )}

      <div className="grid lg:grid-cols-3 gap-5">
        {/* Local / VS Code */}
        <div className="rounded-2xl border border-slate-800 bg-navy-900/90 p-5 space-y-4">
          <div className="flex items-center gap-2 text-white font-semibold">
            <FolderOpen className="w-5 h-5 text-blue-400" />
            <span>Local Path / VS Code</span>
          </div>
          <div className="space-y-3">
            <input
              type="text"
              placeholder="Project Name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-white"
            />
            <input
              type="text"
              placeholder="Absolute directory path"
              value={rootPath}
              onChange={(e) => setRootPath(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm font-mono text-white"
            />
            <button
              type="button"
              disabled={busy || !rootPath.trim()}
              onClick={() =>
                connectAndScanLocal(
                  name.trim() || "Local Project",
                  rootPath.trim(),
                  "LOCAL_PATH"
                )
              }
              className="w-full py-2 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-sm font-semibold text-white"
            >
              Connect & Scan Folder
            </button>
          </div>
          <div className="text-xs text-slate-400 border-t border-slate-800 pt-3 flex items-start gap-2">
            <Terminal className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" />
            <span>
              Using VS Code? Open <code className="text-slate-200">vscode-extension</code>{" "}
              and run <code className="text-cyan-300">ImpactGuard: Scan Authorized Workspace</code>.
            </span>
          </div>
        </div>

        {/* GitHub Clone */}
        <form
          onSubmit={handleGitHubConnect}
          className="rounded-2xl border border-slate-800 bg-navy-900/90 p-5 space-y-4"
        >
          <div className="flex items-center gap-2 text-white font-semibold">
            <FolderGit2 className="w-5 h-5 text-cyan-400" />
            <span>Connect GitHub Repo</span>
          </div>
          <input
            type="url"
            required
            placeholder="https://github.com/owner/repo"
            value={githubUrl}
            onChange={(e) => setGithubUrl(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm font-mono text-white"
          />
          <button
            type="submit"
            disabled={busy || !githubUrl.trim()}
            className="w-full py-2 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 disabled:opacity-50 text-sm font-semibold text-white"
          >
            Shallow Clone & Scan
          </button>
          <p className="text-xs text-slate-400">
            Clones public HTTPS repositories with <code>--depth 1</code> into an isolated directory.
          </p>
        </form>

        {/* ZIP Import */}
        <form
          onSubmit={handleZipUpload}
          className="rounded-2xl border border-slate-800 bg-navy-900/90 p-5 space-y-4"
        >
          <div className="flex items-center gap-2 text-white font-semibold">
            <Upload className="w-5 h-5 text-purple-400" />
            <span>Import Project ZIP</span>
          </div>
          <input
            type="file"
            accept=".zip"
            onChange={(e) => setZipFile(e.target.files?.[0] ?? null)}
            className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-slate-200"
          />
          <button
            type="submit"
            disabled={busy || !zipFile}
            className="w-full py-2 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 disabled:opacity-50 text-sm font-semibold text-white"
          >
            Upload & Scan ZIP
          </button>
          <p className="text-xs text-slate-400 flex items-center gap-1.5">
            <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0" />
            Enforces Zip-Slip checks & strips <code>.env</code>/secret files.
          </p>
        </form>
      </div>

      {/* Connected Projects List */}
      <div className="rounded-2xl border border-slate-800 bg-navy-900/90 overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-800 font-semibold text-sm text-white">
          Connected Projects ({projects.length})
        </div>
        {projects.length === 0 ? (
          <div className="p-6 text-sm text-slate-400">No projects registered yet.</div>
        ) : (
          <div className="divide-y divide-slate-800">
            {projects.map((p) => (
              <div
                key={p.id}
                className="px-5 py-3.5 flex flex-wrap items-center justify-between gap-4"
              >
                <div>
                  <div className="font-semibold text-white text-sm">{p.name}</div>
                  <div className="text-xs font-mono text-slate-400">{p.root_path}</div>
                  <div className="text-xs text-slate-500 mt-0.5">
                    {p.source_type} • {p.is_git_repo ? `Git (${p.default_branch})` : "Non-Git"} •{" "}
                    {p.component_count} symbols / {p.edge_count} edges
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={async () => {
                      setBusy(true);
                      try {
                        const scan = await api.scanProject(p.id);
                        setLastScan(scan);
                        setActiveProjectId(p.id);
                        await refreshProjects();
                      } catch (err) {
                        setError(err instanceof Error ? err.message : "Scan failed");
                      } finally {
                        setBusy(false);
                      }
                    }}
                    className="px-3 py-1.5 rounded-lg bg-blue-600/20 border border-blue-500/30 text-xs font-medium text-blue-300 hover:bg-blue-600/30"
                  >
                    Re-scan
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      await api.deleteProject(p.id);
                      await refreshProjects();
                    }}
                    aria-label={`Remove ${p.name}`}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-red-400 hover:bg-red-500/10"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
