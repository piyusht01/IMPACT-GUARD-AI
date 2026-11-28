import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  FolderGit2,
  GitBranch,
  Shield,
  ShieldCheck,
  Terminal,
  Upload,
  Wrench,
  Zap,
} from "lucide-react";
import { Hero3DGraph } from "../../components/Hero3DGraph";
import { OnboardingWizardModal } from "../../components/OnboardingWizardModal";

export function LandingPage() {
  const navigate = useNavigate();
  const [wizardOpen, setWizardOpen] = useState(false);
  const [wizardMode, setWizardMode] = useState<"vscode" | "github" | "zip">("vscode");

  const openWizard = (mode: "vscode" | "github" | "zip") => {
    setWizardMode(mode);
    setWizardOpen(true);
  };

  return (
    <div className="min-h-screen bg-navy-950 text-slate-100">
      {/* Top Bar */}
      <header className="border-b border-slate-800/80 bg-navy-950/80 backdrop-blur-md sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-blue-600/20 border border-blue-500/40 flex items-center justify-center text-blue-400">
              <Shield className="w-5 h-5" />
            </div>
            <div>
              <span className="font-bold text-white tracking-tight">ImpactGuard AI</span>
              <span className="ml-2 text-xs text-cyan-400 font-medium">
                Before It Breaks
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => navigate("/dashboard")}
              className="px-3.5 py-1.5 rounded-lg text-sm font-medium text-slate-300 hover:text-white hover:bg-slate-800 transition"
            >
              Open Dashboard
            </button>
            <button
              type="button"
              onClick={() => openWizard("vscode")}
              className="px-4 py-1.5 rounded-lg text-sm font-semibold bg-blue-600 hover:bg-blue-500 text-white transition"
            >
              Get Started
            </button>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="max-w-7xl mx-auto px-6 pt-14 pb-16 grid lg:grid-cols-12 gap-10 items-center">
        <div className="lg:col-span-6 space-y-6">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-600/15 border border-blue-500/30 text-xs font-medium text-blue-300">
            <Zap className="w-3.5 h-3.5 text-cyan-400" />
            Engineering Intelligence & Verified Repair Platform
          </div>

          <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight text-white leading-[1.1]">
            Understand Every Change Before It Breaks.
          </h1>

          <p className="text-lg text-slate-300 leading-relaxed">
            Map your codebase, predict downstream risks and verify automated repairs
            before they reach production.
          </p>

          <div className="flex flex-wrap gap-3 pt-1">
            <button
              type="button"
              onClick={() => openWizard("vscode")}
              className="inline-flex items-center gap-2 px-5 py-3 rounded-xl bg-blue-600 hover:bg-blue-500 text-sm font-bold text-white shadow-lg shadow-blue-600/25 transition"
            >
              <Terminal className="w-4 h-4" />
              CONNECT VS CODE
            </button>

            <button
              type="button"
              onClick={() => openWizard("github")}
              className="inline-flex items-center gap-2 px-5 py-3 rounded-xl border border-slate-700 bg-navy-900 hover:bg-slate-800 text-sm font-semibold text-white transition"
            >
              <FolderGit2 className="w-4 h-4 text-cyan-400" />
              CONNECT GITHUB
            </button>

            <button
              type="button"
              onClick={() => openWizard("zip")}
              className="inline-flex items-center gap-2 px-4 py-3 rounded-xl border border-slate-800 bg-navy-950 hover:border-slate-700 text-sm font-medium text-slate-300 hover:text-white transition"
            >
              <Upload className="w-4 h-4 text-purple-400" />
              IMPORT PROJECT ZIP
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-5 pt-2 text-xs text-slate-400">
            <span className="flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4 text-emerald-400" />
              Excludes .env & secrets automatically
            </span>
            <span className="flex items-center gap-1.5">
              <GitBranch className="w-4 h-4 text-cyan-400" />
              Isolated Git worktree repairs
            </span>
          </div>
        </div>

        <div className="lg:col-span-6">
          <Hero3DGraph />
        </div>
      </section>

      {/* Two Core Systems */}
      <section className="max-w-7xl mx-auto px-6 pb-20">
        <div className="grid md:grid-cols-2 gap-6">
          <div className="rounded-2xl border border-slate-800 bg-navy-900/70 p-6 space-y-4">
            <div className="w-10 h-10 rounded-xl bg-blue-600/20 border border-blue-500/30 flex items-center justify-center text-blue-400">
              <GitBranch className="w-5 h-5" />
            </div>
            <div>
              <div className="text-xs font-semibold uppercase tracking-wider text-cyan-400">
                System A — Pre-Change Intelligence
              </div>
              <h2 className="text-xl font-bold text-white mt-1">
                Predict risks before changes.
              </h2>
            </div>
            <p className="text-sm text-slate-300 leading-relaxed">
              AST parsing across Python, TypeScript, JSX, and TSX maps direct and
              indirect dependencies—tracing frontend UI consumers through API routes
              down to database layers with explicit CONFIRMED, INFERRED, and UNKNOWN
              evidence labels.
            </p>
            <button
              type="button"
              onClick={() => navigate("/impact")}
              className="inline-flex items-center gap-1.5 text-sm font-semibold text-blue-400 hover:text-blue-300"
            >
              Launch Change-Impact Analyzer <ArrowRight className="w-4 h-4" />
            </button>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-navy-900/70 p-6 space-y-4">
            <div className="w-10 h-10 rounded-xl bg-emerald-600/20 border border-emerald-500/30 flex items-center justify-center text-emerald-400">
              <Wrench className="w-5 h-5" />
            </div>
            <div>
              <div className="text-xs font-semibold uppercase tracking-wider text-emerald-400">
                System B — Continuous Bug Intelligence & Repair
              </div>
              <h2 className="text-xl font-bold text-white mt-1">
                Investigate and verify repairs after errors.
              </h2>
            </div>
            <p className="text-sm text-slate-300 leading-relaxed">
              Ingest real runtime stack traces, diagnose root causes against scanned
              components, prepare patches inside isolated Git worktrees, run actual
              unit tests, and review side-by-side diffs before explicit human approval.
            </p>
            <button
              type="button"
              onClick={() => navigate("/monitoring")}
              className="inline-flex items-center gap-1.5 text-sm font-semibold text-emerald-400 hover:text-emerald-300"
            >
              Inspect Live Monitoring & Repairs <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </div>

        <div className="mt-6 rounded-2xl border border-slate-800/80 bg-navy-900/40 px-6 py-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3 text-sm text-slate-300">
            <Activity className="w-4 h-4 text-cyan-400" />
            <span>
              <strong>Workflow:</strong> Understand → Predict → Detect → Investigate →
              Repair → Verify → Human Approval
            </span>
          </div>
          <button
            type="button"
            onClick={() => navigate("/connect")}
            className="text-sm font-semibold text-cyan-400 hover:text-cyan-300"
          >
            Connect Included PulseLedger Demo →
          </button>
        </div>
      </section>

      <OnboardingWizardModal
        open={wizardOpen}
        initialMode={wizardMode}
        onClose={() => setWizardOpen(false)}
      />
    </div>
  );
}
