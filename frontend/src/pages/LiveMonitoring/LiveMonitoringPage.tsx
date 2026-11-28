import React, { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Activity, Pause, Play, RefreshCw, Terminal, Wrench } from "lucide-react";
import { StatusBadge } from "../../components/Badges";
import { api } from "../../services/api";
import { useProject } from "../../store/ProjectContext";
import type { MonitoringEventDTO } from "../../types";

export function LiveMonitoringPage() {
  const navigate = useNavigate();
  const { activeProject, activeProjectId } = useProject();

  const [events, setEvents] = useState<MonitoringEventDTO[]>([]);
  const [polling, setPolling] = useState(true);
  const [connected, setConnected] = useState(true);
  const [busyEventId, setBusyEventId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const fetchEvents = useCallback(async () => {
    if (!activeProjectId) {
      setEvents([]);
      return;
    }
    try {
      const list = await api.listMonitoringEvents(activeProjectId);
      setEvents(list);
      setConnected(true);
      setError(null);
    } catch (err) {
      setConnected(false);
      setError(err instanceof Error ? err.message : "Monitoring stream disconnected.");
    }
  }, [activeProjectId]);

  useEffect(() => {
    fetchEvents();
  }, [fetchEvents]);

  useEffect(() => {
    if (!polling || !activeProjectId) return;
    const timer = setInterval(fetchEvents, 4000);
    return () => clearInterval(timer);
  }, [polling, activeProjectId, fetchEvents]);

  const handleInvestigate = async (eventId: string) => {
    setBusyEventId(eventId);
    setError(null);
    try {
      const repair = await api.investigateAndProposeRepair(eventId);
      navigate(`/repairs/${repair.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Investigation failed.");
    } finally {
      setBusyEventId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Live Runtime Monitoring</h1>
          <p className="text-sm text-slate-400 mt-1">
            Ingest real exceptions from instrumented applications and launch isolated repairs.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <span
            className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-medium border ${
              connected
                ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                : "bg-red-500/10 border-red-500/30 text-red-300"
            }`}
          >
            <span
              className={`w-2 h-2 rounded-full ${
                connected ? "bg-emerald-400 animate-pulse" : "bg-red-400"
              }`}
            />
            {connected ? "Ingestion Active (4s poll)" : "Disconnected"}
          </span>

          <button
            type="button"
            onClick={() => setPolling((p) => !p)}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-700 bg-navy-900 text-xs text-slate-200"
          >
            {polling ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
            {polling ? "Pause Poll" : "Resume Poll"}
          </button>

          <button
            type="button"
            onClick={fetchEvents}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-700 bg-navy-900 text-xs text-slate-200"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200">
          {error}
        </div>
      )}

      {activeProject && (
        <div className="rounded-2xl border border-slate-800 bg-navy-900/80 p-5 space-y-2">
          <div className="flex items-center gap-2 text-sm font-semibold text-cyan-300">
            <Terminal className="w-4 h-4" />
            Instrument Your App or Trigger Real Demo Error
          </div>
          <p className="text-xs text-slate-300">
            ImpactGuard never fabricates errors. Send real exceptions to{" "}
            <code className="text-cyan-300">POST /api/monitoring/events</code> or trigger the real{" "}
            <code>ZeroDivisionError</code> in PulseLedger:
          </p>
          <pre className="rounded-lg bg-navy-950 border border-slate-800 p-3 text-xs font-mono text-slate-200 overflow-x-auto">
            {`python demo-project/trigger_runtime_error.py --project-id ${activeProject.id}`}
          </pre>
        </div>
      )}

      <div className="rounded-2xl border border-slate-800 bg-navy-900 overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-800 flex items-center gap-2">
          <Activity className="w-4 h-4 text-red-400" />
          <h2 className="text-sm font-semibold text-white">
            Captured Runtime Error Events ({events.length})
          </h2>
        </div>

        {events.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-400">
            No runtime errors captured yet for {activeProject?.name ?? "this project"}.
          </div>
        ) : (
          <div className="divide-y divide-slate-800">
            {events.map((ev) => (
              <div
                key={ev.id}
                className="p-5 flex flex-wrap items-start justify-between gap-4 hover:bg-slate-800/30 transition"
              >
                <div className="space-y-1.5 min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-sm font-bold text-red-300">
                      {ev.error_type}
                    </span>
                    <StatusBadge status={ev.status} />
                    <span className="text-xs text-slate-400">
                      {ev.source} • {new Date(ev.occurred_at).toLocaleString()}
                    </span>
                  </div>
                  <div className="text-sm text-white">{ev.message}</div>
                  {ev.file_path && (
                    <div className="text-xs font-mono text-cyan-300">
                      Location: {ev.file_path}
                      {ev.line_number ? `:${ev.line_number}` : ""}
                    </div>
                  )}
                  {ev.probable_cause && (
                    <div className="text-xs text-slate-400">{ev.probable_cause}</div>
                  )}
                </div>

                <button
                  type="button"
                  disabled={busyEventId === ev.id}
                  onClick={() => handleInvestigate(ev.id)}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-xs font-semibold text-white shrink-0"
                >
                  <Wrench className="w-3.5 h-3.5" />
                  {busyEventId === ev.id
                    ? "Investigating & Verifying..."
                    : "Investigate & Propose Repair"}
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
