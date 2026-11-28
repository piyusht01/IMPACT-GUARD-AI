import React, { useEffect, useState } from "react";
import { Lock, ShieldCheck, Terminal } from "lucide-react";
import { api } from "../../services/api";
import type { SecuritySettingsDTO } from "../../types";

export function SettingsPage() {
  const [sec, setSec] = useState<SecuritySettingsDTO | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getSecuritySettings()
      .then(setSec)
      .catch((e) => setError(e.message));
  }, []);

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="text-2xl font-bold text-white">Security & Workspace Settings</h1>
        <p className="text-sm text-slate-400 mt-1">
          Transparent policy enforcement, file exclusions, and AI provider status.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200">
          {error}
        </div>
      )}

      {sec && (
        <div className="space-y-5">
          <div className="rounded-2xl border border-slate-800 bg-navy-900 p-5 space-y-3">
            <div className="flex items-center gap-2 text-sm font-semibold text-emerald-300">
              <ShieldCheck className="w-4 h-4" /> Safety Guardrails
            </div>
            <div className="grid sm:grid-cols-2 gap-3 text-xs">
              <div className="rounded-xl bg-navy-950 border border-slate-800 p-3">
                <div className="text-slate-400">Automatic Merge to Main</div>
                <div className="font-semibold text-emerald-300 mt-1">
                  {sec.auto_merge_enabled ? "Enabled" : "Disabled (Human Approval Required)"}
                </div>
              </div>
              <div className="rounded-xl bg-navy-950 border border-slate-800 p-3">
                <div className="text-slate-400">Automatic Git Push</div>
                <div className="font-semibold text-emerald-300 mt-1">
                  {sec.auto_push_enabled ? "Enabled" : "Disabled (Local-Only Guard)"}
                </div>
              </div>
              <div className="rounded-xl bg-navy-950 border border-slate-800 p-3">
                <div className="text-slate-400">Repair Intelligence Engine</div>
                <div className="font-semibold text-cyan-300 mt-1">
                  {sec.llm_configured
                    ? `Deterministic + LLM (${sec.llm_model})`
                    : "Deterministic AST & Rule Engine (No external API key)"}
                </div>
              </div>
              <div className="rounded-xl bg-navy-950 border border-slate-800 p-3">
                <div className="text-slate-400">Scan Limits</div>
                <div className="font-semibold text-white mt-1">
                  Max {sec.max_scan_files} files • {Math.round(sec.max_file_bytes / 1024)} KB/file •{" "}
                  {sec.command_timeout_seconds}s cmd timeout
                </div>
              </div>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-navy-900 p-5 space-y-3">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Lock className="w-4 h-4 text-blue-400" /> Default File & Secret Exclusions
            </div>
            <div className="text-xs text-slate-300 space-y-2">
              <div>
                <span className="text-slate-400">Excluded Directories: </span>
                <span className="font-mono text-cyan-300">
                  {sec.exclusion_policy.excluded_dirs.join(", ")}
                </span>
              </div>
              <div>
                <span className="text-slate-400">Excluded Sensitive Files: </span>
                <span className="font-mono text-amber-300">
                  .env, .env.*, {sec.exclusion_policy.excluded_files.join(", ")}
                </span>
              </div>
              <div>
                <span className="text-slate-400">Excluded Extensions: </span>
                <span className="font-mono text-slate-400">
                  {sec.exclusion_policy.excluded_extensions.join(", ")}
                </span>
              </div>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-navy-900 p-5 space-y-2">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Terminal className="w-4 h-4 text-purple-400" /> VS Code Extension Integration
            </div>
            <p className="text-xs text-slate-300">
              Compile the extension inside <code>vscode-extension/</code> with{" "}
              <code>npm run compile</code>, press <strong>F5</strong> in VS Code to launch
              the Extension Development Host, and click the ImpactGuard shield in the Activity Bar.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
