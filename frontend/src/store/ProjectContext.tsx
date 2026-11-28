import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";
import { api } from "../services/api";
import type { HealthResponse, ProjectDTO } from "../types";

interface ProjectContextValue {
  projects: ProjectDTO[];
  activeProjectId: string | null;
  activeProject: ProjectDTO | null;
  setActiveProjectId: (id: string | null) => void;
  refreshProjects: () => Promise<ProjectDTO[]>;
  health: HealthResponse | null;
  backendError: string | null;
  loading: boolean;
}

const ProjectContext = createContext<ProjectContextValue | undefined>(undefined);

const STORAGE_KEY = "impactguard_active_project_id";

export function ProjectProvider({ children }: { children: React.ReactNode }) {
  const [projects, setProjects] = useState<ProjectDTO[]>([]);
  const [activeProjectId, setActiveProjectIdState] = useState<string | null>(
    () => {
      try {
        return localStorage.getItem(STORAGE_KEY);
      } catch {
        return null;
      }
    }
  );
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [backendError, setBackendError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const setActiveProjectId = useCallback((id: string | null) => {
    setActiveProjectIdState(id);
    try {
      if (id) localStorage.setItem(STORAGE_KEY, id);
      else localStorage.removeItem(STORAGE_KEY);
    } catch {
      // ignore storage errors
    }
  }, []);

  const refreshProjects = useCallback(async () => {
    try {
      const [h, list] = await Promise.all([api.getHealth(), api.listProjects()]);
      setHealth(h);
      setProjects(list);
      setBackendError(null);
      setActiveProjectIdState((prev) => {
        if (prev && list.some((p) => p.id === prev)) return prev;
        const next = list[0]?.id ?? null;
        try {
          if (next) localStorage.setItem(STORAGE_KEY, next);
        } catch {
          // ignore
        }
        return next;
      });
      return list;
    } catch (err) {
      setBackendError(
        err instanceof Error ? err.message : "Failed to reach backend API"
      );
      return [];
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshProjects();
  }, [refreshProjects]);

  const activeProject =
    projects.find((p) => p.id === activeProjectId) ?? projects[0] ?? null;

  return (
    <ProjectContext.Provider
      value={{
        projects,
        activeProjectId: activeProject?.id ?? null,
        activeProject,
        setActiveProjectId,
        refreshProjects,
        health,
        backendError,
        loading,
      }}
    >
      {children}
    </ProjectContext.Provider>
  );
}

export function useProject() {
  const ctx = useContext(ProjectContext);
  if (!ctx) {
    throw new Error("useProject must be used inside ProjectProvider");
  }
  return ctx;
}
