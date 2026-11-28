import React, { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  Bell,
  CheckSquare,
  Cpu,
  GitBranch,
  History,
  LayoutDashboard,
  Link2,
  Plus,
  Search,
  Settings,
  Shield,
  Wrench,
  Zap,
} from "lucide-react";
import { api } from "../services/api";
import { useProject } from "../store/ProjectContext";
import type { MonitoringEventDTO, RepairAttemptDTO } from "../types";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { to: "/connect", label: "Connect Project", icon: Link2 },
  { to: "/analysis", label: "Project Intelligence", icon: Cpu },
  { to: "/dependencies", label: "Dependency Map", icon: GitBranch },
  { to: "/impact", label: "Change Impact", icon: Zap },
  { to: "/monitoring", label: "Live Monitoring", icon: Activity },
  { to: "/repairs", label: "Repair Centre", icon: Wrench },
  { to: "/approvals", label: "Approval Centre", icon: CheckSquare },
  { to: "/history", label: "Change History", icon: History },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function DashboardLayout() {
  const navigate = useNavigate();
  const {
    projects,
    activeProjectId,
    setActiveProjectId,
    health,
    backendError,
  } = useProject();

  const [searchQuery, setSearchQuery] = useState("");
  const [notifOpen, setNotifOpen] = useState(false);
  const [openEvents, setOpenEvents] = useState<MonitoringEventDTO[]>([]);
  const [pendingRepairs, setPendingRepairs] = useState<RepairAttemptDTO[]>([]);

  useEffect(() => {
    if (!activeProjectId) {
      setOpenEvents([]);
      setPendingRepairs([]);
      return;
    }
    Promise.all([
      api.listMonitoringEvents(activeProjectId).catch(() => []),
      api.listRepairs(activeProjectId).catch(() => []),
    ]).then(([evs, reps]) => {
      setOpenEvents(evs.filter((e) => e.status !== "RESOLVED"));
      setPendingRepairs(
        reps.filter((r) =>
          ["PROPOSED", "VERIFIED", "VERIFICATION_FAILED"].includes(r.status)
        )
      );
    });
  }, [activeProjectId]);

  const totalNotifs = openEvents.length + pendingRepairs.length;

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (searchQuery.trim()) {
      navigate(`/analysis?q=${encodeURIComponent(searchQuery.trim())}`);
    }
  };

  return (
    <div className="min-h-screen bg-navy-950 text-slate-100 flex">
      {/* Sidebar */}
      <aside className="w-64 shrink-0 border-r border-slate-800/80 bg-navy-900/95 flex flex-col">
        <div className="h-16 px-5 flex items-center gap-3 border-b border-slate-800/80">
          <button
            type="button"
            onClick={() => navigate("/")}
            className="flex items-center gap-2.5 text-left group"
          >
            <div className="w-9 h-9 rounded-xl bg-blue-600/20 border border-blue-500/40 flex items-center justify-center text-blue-400 group-hover:bg-blue-600/30 transition">
              <Shield className="w-5 h-5" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-white">
                ImpactGuard AI
              </div>
              <div className="text-[11px] text-cyan-400">Before It Breaks</div>
            </div>
          </button>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${
                  isActive
                    ? "bg-blue-600/20 text-blue-300 border border-blue-500/30"
                    : "text-slate-400 hover:text-slate-100 hover:bg-slate-800/60 border border-transparent"
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="p-4 border-t border-slate-800/80 text-xs">
          <div className="flex items-center justify-between text-slate-400">
            <span>Backend API</span>
            <span
              className={`inline-flex items-center gap-1.5 font-medium ${
                health?.status === "ok" ? "text-emerald-400" : "text-red-400"
              }`}
            >
              <span
                className={`w-2 h-2 rounded-full ${
                  health?.status === "ok" ? "bg-emerald-400" : "bg-red-400"
                }`}
              />
              {health?.status === "ok" ? "Connected" : "Offline"}
            </span>
          </div>
          <div className="mt-1 text-[11px] text-slate-500 truncate">
            {health?.llm_configured
              ? `Provider: ${health.llm_provider}`
              : "Deterministic AST + Rule Engine"}
          </div>
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Navigation Bar */}
        <header className="h-16 px-6 border-b border-slate-800/80 bg-navy-900/75 backdrop-blur-sm flex items-center justify-between gap-4">
          <div className="flex items-center gap-4 flex-1 min-w-0">
            <select
              aria-label="Active project selector"
              value={activeProjectId ?? ""}
              onChange={(e) => setActiveProjectId(e.target.value || null)}
              className="max-w-xs rounded-lg border border-slate-700 bg-navy-950 px-3 py-1.5 text-sm text-white focus:border-blue-500 focus:outline-none"
            >
              {projects.length === 0 ? (
                <option value="">No connected projects</option>
              ) : (
                projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.component_count} symbols)
                  </option>
                ))
              )}
            </select>

            <form onSubmit={handleSearchSubmit} className="relative flex-1 max-w-md hidden md:block">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search symbols, files, or components..."
                className="w-full rounded-lg border border-slate-800 bg-navy-950/90 pl-9 pr-3 py-1.5 text-sm text-slate-200 placeholder:text-slate-500 focus:border-blue-500 focus:outline-none"
              />
            </form>
          </div>

          <div className="flex items-center gap-3">
            <div className="relative">
              <button
                type="button"
                aria-label="Notifications"
                onClick={() => setNotifOpen((o) => !o)}
                className="relative p-2 rounded-lg border border-slate-800 bg-navy-950 text-slate-300 hover:text-white hover:border-slate-700 transition"
              >
                <Bell className="w-4 h-4" />
                {totalNotifs > 0 && (
                  <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-red-500 text-[10px] font-bold text-white flex items-center justify-center">
                    {totalNotifs}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 rounded-xl border border-slate-800 bg-navy-900 shadow-2xl p-3 z-40 space-y-2">
                  <div className="text-xs font-semibold text-slate-300 px-1">
                    Active Alerts ({totalNotifs})
                  </div>
                  {totalNotifs === 0 ? (
                    <div className="text-xs text-slate-500 px-1 py-2">
                      No open runtime alerts or pending repairs.
                    </div>
                  ) : (
                    <div className="max-h-64 overflow-y-auto space-y-1.5">
                      {openEvents.map((ev) => (
                        <button
                          key={ev.id}
                          type="button"
                          onClick={() => {
                            setNotifOpen(false);
                            navigate("/monitoring");
                          }}
                          className="w-full text-left p-2 rounded-lg bg-navy-950 hover:bg-slate-800 border border-slate-800 text-xs"
                        >
                          <div className="font-semibold text-red-300">{ev.error_type}</div>
                          <div className="text-slate-400 truncate">{ev.message}</div>
                        </button>
                      ))}
                      {pendingRepairs.map((r) => (
                        <button
                          key={r.id}
                          type="button"
                          onClick={() => {
                            setNotifOpen(false);
                            navigate(`/repairs/${r.id}`);
                          }}
                          className="w-full text-left p-2 rounded-lg bg-navy-950 hover:bg-slate-800 border border-slate-800 text-xs"
                        >
                          <div className="font-semibold text-blue-300">
                            Repair Review: {r.affected_file}
                          </div>
                          <div className="text-slate-400">Status: {r.status}</div>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>

            <button
              type="button"
              onClick={() => navigate("/settings")}
              aria-label="Workspace settings"
              className="p-2 rounded-lg border border-slate-800 bg-navy-950 text-slate-300 hover:text-white hover:border-slate-700 transition"
            >
              <Settings className="w-4 h-4" />
            </button>

            <button
              type="button"
              onClick={() => navigate("/impact")}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-sm font-semibold text-white transition shadow-sm"
            >
              <Plus className="w-4 h-4" /> New Analysis
            </button>
          </div>
        </header>

        {backendError && (
          <div className="mx-6 mt-4 rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-3 flex items-center gap-3 text-sm text-red-200">
            <AlertTriangle className="w-5 h-5 text-red-400 shrink-0" />
            <span>{backendError}</span>
          </div>
        )}

        <main className="flex-1 p-6 overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
