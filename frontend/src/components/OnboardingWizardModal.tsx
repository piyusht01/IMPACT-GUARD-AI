import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  CheckCircle2,
  FolderGit2,
  FolderOpen,
  ShieldCheck,
  Terminal,
  Upload,
  X,
} from "lucide-react";
import { api } from "../services/api";
import { useProject } from "../store/ProjectContext";
import type { ProjectDTO, ScanSummaryDTO } from "../types";

interface Props {
  open: boolean;
  initialMode?: "vscode" | "github" | "zip";
  onClose: () => void;
}

export function OnboardingWizardModal({
  open,
  initialMode = "vscode",
  onClose,
}: Props) {
  const navigate = useNavigate();
  const { refreshProjects, setActiveProjectId } = useProject();

  const [step, setStep] = useState(1);
  const [mode, setMode] = useState<"vscode" | "github" | "zip">(initialMode);
  const [projectName, setProjectName] = useState("PulseLedger Demo");
  const [localPath, setLocalPath] = useState("");
  const [githubUrl, setGithubUrl] = useState("");
  const [zipFile, setZipFile] = useState<File | null>(null);
  const [acceptedPolicy, setAcceptedPolicy] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [connectedProject, setConnectedProject] = useState<ProjectDTO | null>(null);
  const [scanResult, setScanResult] = useState<ScanSummaryDTO | null>(null);

  useEffect(() => {
    setMode(initialMode);
  }, [initialMode]);

  useEffect(() => {
    if (!open) return;
    api
      .getDemoInfo()
      .then((info) => {
        if (info.exists && !localPath) {
          setLocalPath(info.root_path);
          setProjectName(info.name);
        }
      })
      .catch(() => {
        // ignore if backend offline
      });
  }, [open, localPath]);

  if (!open) return null;

  const handleConnectAndScan = async () => {
    setError(null);
    if (!acceptedPolicy) {
      setError("Please review and accept workspace permission & exclusion boundaries.");
      return;
    }
    setBusy(true);
    try {
      let project: ProjectDTO;
      if (mode === "github") {
        if (!githubUrl.trim()) {
          throw new Error("Enter a public https://github.com/<owner>/<repo> URL.");
        }
        project = await api.connectGitHub({
          repo_url: githubUrl.trim(),
          name: projectName.trim() || undefined,
        });
      } else if (mode === "zip") {
        if (!zipFile) {
          throw new Error("Select a .zip project archive to import.");
        }
        project = await api.uploadZipProject(zipFile, projectName.trim() || undefined);
      } else {
        if (!localPath.trim()) {
          throw new Error("Enter a valid local workspace directory path.");
        }
        project = await api.createProject({
          name: projectName.trim() || "Connected Workspace",
          source_type: "VSCODE_WORKSPACE",
          root_path: localPath.trim(),
        });
      }

      setConnectedProject(project);
      setStep(5);
      const scan = await api.scanProject(project.id);
      setScanResult(scan);
      setActiveProjectId(project.id);
      await refreshProjects();
      setStep(6);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Connection or scan failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4">
      <div className="w-full max-w-2xl rounded-2xl border border-slate-800 bg-navy-900 shadow-2xl overflow-hidden">
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-800 bg-navy-950/70">
          <div>
            <p className="text-xs uppercase tracking-wider text-cyan-400 font-semibold">
              Guided Setup • Step {step} of 7
            </p>
            <h2 className="text-lg font-semibold text-white">
              Connect & Scan Your Project
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close onboarding modal"
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-6 space-y-5">
          {error && (
            <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-4 py-3 text-sm text-red-200">
              {error}
            </div>
          )}

          {step <= 4 && (
            <>
              <div>
                <p className="text-xs font-medium text-slate-400 mb-2">
                  STEP 1 — Choose Connection Source
                </p>
                <div className="grid grid-cols-3 gap-3">
                  <button
                    type="button"
                    onClick={() => {
                      setMode("vscode");
                      setStep(2);
                    }}
                    className={`p-3 rounded-xl border text-left transition ${
                      mode === "vscode"
                        ? "border-blue-500 bg-blue-600/15 text-white"
                        : "border-slate-800 bg-navy-950/60 text-slate-300 hover:border-slate-700"
                    }`}
                  >
                    <Terminal className="w-5 h-5 text-blue-400 mb-1.5" />
                    <div className="text-sm font-semibold">VS Code / Local</div>
                    <div className="text-xs text-slate-400">
                      Pair extension or local folder
                    </div>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setMode("github");
                      setStep(2);
                    }}
                    className={`p-3 rounded-xl border text-left transition ${
                      mode === "github"
                        ? "border-blue-500 bg-blue-600/15 text-white"
                        : "border-slate-800 bg-navy-950/60 text-slate-300 hover:border-slate-700"
                    }`}
                  >
                    <FolderGit2 className="w-5 h-5 text-cyan-400 mb-1.5" />
                    <div className="text-sm font-semibold">GitHub Repo</div>
                    <div className="text-xs text-slate-400">
                      Shallow-clone public HTTPS
                    </div>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setMode("zip");
                      setStep(2);
                    }}
                    className={`p-3 rounded-xl border text-left transition ${
                      mode === "zip"
                        ? "border-blue-500 bg-blue-600/15 text-white"
                        : "border-slate-800 bg-navy-950/60 text-slate-300 hover:border-slate-700"
                    }`}
                  >
                    <Upload className="w-5 h-5 text-purple-400 mb-1.5" />
                    <div className="text-sm font-semibold">Project ZIP</div>
                    <div className="text-xs text-slate-400">
                      Safe sandboxed extraction
                    </div>
                  </button>
                </div>
              </div>

              <div className="space-y-3">
                <p className="text-xs font-medium text-slate-400">
                  STEP 2 — Project Details
                </p>
                <div>
                  <label className="block text-xs text-slate-300 mb-1">
                    Project Name
                  </label>
                  <input
                    type="text"
                    value={projectName}
                    onChange={(e) => setProjectName(e.target.value)}
                    className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-white focus:border-blue-500 focus:outline-none"
                  />
                </div>

                {mode === "vscode" && (
                  <div className="space-y-2">
                    <label className="block text-xs text-slate-300">
                      Local Workspace Folder Path (or run VS Code extension command{" "}
                      <code className="text-cyan-300">ImpactGuard: Scan Authorized Workspace</code>)
                    </label>
                    <div className="flex gap-2">
                      <FolderOpen className="w-5 h-5 text-slate-400 mt-2 shrink-0" />
                      <input
                        type="text"
                        value={localPath}
                        onChange={(e) => setLocalPath(e.target.value)}
                        placeholder="C:\path\to\project"
                        className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm font-mono text-white focus:border-blue-500 focus:outline-none"
                      />
                    </div>
                  </div>
                )}

                {mode === "github" && (
                  <div>
                    <label className="block text-xs text-slate-300 mb-1">
                      Public GitHub HTTPS URL
                    </label>
                    <input
                      type="url"
                      value={githubUrl}
                      onChange={(e) => setGithubUrl(e.target.value)}
                      placeholder="https://github.com/owner/repository"
                      className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm font-mono text-white focus:border-blue-500 focus:outline-none"
                    />
                  </div>
                )}

                {mode === "zip" && (
                  <div>
                    <label className="block text-xs text-slate-300 mb-1">
                      Select .zip Archive (Max 25 MB)
                    </label>
                    <input
                      type="file"
                      accept=".zip"
                      onChange={(e) => setZipFile(e.target.files?.[0] ?? null)}
                      className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-slate-200"
                    />
                  </div>
                )}
              </div>

              <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/5 p-4 space-y-2">
                <div className="flex items-center gap-2 text-sm font-semibold text-emerald-300">
                  <ShieldCheck className="w-4 h-4" />
                  STEP 3 — Permission & Security Boundaries
                </div>
                <p className="text-xs text-slate-300 leading-relaxed">
                  ImpactGuard automatically excludes <code className="text-emerald-200">.env*</code>,{" "}
                  <code className="text-emerald-200">.git</code>,{" "}
                  <code className="text-emerald-200">node_modules</code>,{" "}
                  <code className="text-emerald-200">.venv</code>, private keys, and binaries.
                  Repairs never overwrite your original project files or auto-merge branches.
                </p>
                <label className="flex items-center gap-2 text-xs text-slate-200 pt-1 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={acceptedPolicy}
                    onChange={(e) => setAcceptedPolicy(e.target.checked)}
                    className="rounded border-slate-600 bg-navy-950 text-blue-600"
                  />
                  Authorize read-only AST scanning inside this project boundary
                </label>
              </div>
            </>
          )}

          {step === 5 && (
            <div className="py-8 text-center space-y-3">
              <div className="w-10 h-10 border-2 border-blue-500 border-t-transparent rounded-full animate-spin mx-auto" />
              <p className="text-sm font-medium text-white">
                STEP 5 — Scanning source AST and building dependency graph...
              </p>
              <p className="text-xs text-slate-400">
                Extracting Python, TypeScript, JSX, and TSX symbols safely.
              </p>
            </div>
          )}

          {step >= 6 && connectedProject && scanResult && (
            <div className="space-y-4">
              <div className="flex items-center gap-3 text-emerald-300">
                <CheckCircle2 className="w-6 h-6 shrink-0" />
                <div>
                  <h3 className="text-base font-semibold text-white">
                    STEP 6 — Scan Complete: {connectedProject.name}
                  </h3>
                  <p className="text-xs text-slate-400">
                    Snapshot v{scanResult.version} ready for dependency mapping and change-impact analysis.
                  </p>
                </div>
              </div>

              <div className="grid grid-cols-4 gap-3 text-center">
                <div className="rounded-xl border border-slate-800 bg-navy-950 p-3">
                  <div className="text-xl font-bold text-white">{scanResult.files_scanned}</div>
                  <div className="text-[11px] text-slate-400">Files Scanned</div>
                </div>
                <div className="rounded-xl border border-slate-800 bg-navy-950 p-3">
                  <div className="text-xl font-bold text-blue-400">{scanResult.components_found}</div>
                  <div className="text-[11px] text-slate-400">Components</div>
                </div>
                <div className="rounded-xl border border-slate-800 bg-navy-950 p-3">
                  <div className="text-xl font-bold text-cyan-400">{scanResult.edges_found}</div>
                  <div className="text-[11px] text-slate-400">Dependencies</div>
                </div>
                <div className="rounded-xl border border-slate-800 bg-navy-950 p-3">
                  <div className="text-xl font-bold text-emerald-400">{scanResult.files_excluded}</div>
                  <div className="text-[11px] text-slate-400">Safely Excluded</div>
                </div>
              </div>

              <div className="text-xs text-slate-300">
                Detected Languages:{" "}
                <span className="font-mono text-cyan-300">
                  {scanResult.detected_languages.join(", ") || "None"}
                </span>
              </div>
            </div>
          )}
        </div>

        <div className="flex items-center justify-end gap-3 px-6 py-4 border-t border-slate-800 bg-navy-950/70">
          {step <= 4 ? (
            <>
              <button
                type="button"
                onClick={onClose}
                className="px-4 py-2 rounded-lg text-sm text-slate-300 hover:bg-slate-800"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={handleConnectAndScan}
                className="px-5 py-2 rounded-lg text-sm font-semibold bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white transition"
              >
                {busy ? "Connecting & Scanning..." : "Connect & Scan Project"}
              </button>
            </>
          ) : (
            <>
              <button
                type="button"
                onClick={() => {
                  onClose();
                  navigate("/dependencies");
                }}
                className="px-4 py-2 rounded-lg text-sm font-medium border border-slate-700 text-slate-200 hover:bg-slate-800"
              >
                View Dependency Map
              </button>
              <button
                type="button"
                onClick={() => {
                  onClose();
                  navigate("/dashboard");
                }}
                className="px-5 py-2 rounded-lg text-sm font-semibold bg-blue-600 hover:bg-blue-500 text-white"
              >
                Open Project Dashboard
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
