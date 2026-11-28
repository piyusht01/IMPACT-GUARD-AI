export interface BackendHealth {
  status: string;
  service: string;
  version: string;
  database_connected: boolean;
}

export interface ProjectInfo {
  id: string;
  name: string;
  root_path: string;
  component_count: number;
  edge_count: number;
}

export interface ScanSummary {
  id: string;
  project_id: string;
  version: number;
  status: string;
  files_scanned: number;
  files_excluded: number;
  components_found: number;
  edges_found: number;
  detected_languages: string[];
}

export interface ImpactFinding {
  affected_name: string;
  affected_file: string;
  start_line: number;
  dependency_depth: number;
  confidence: string;
  severity: string;
  reason: string;
}

export interface AnalysisReport {
  id: string;
  target_component_name: string;
  target_file_path: string;
  overall_severity: string;
  overall_confidence: string;
  direct_impact_count: number;
  indirect_impact_count: number;
  findings: ImpactFinding[];
}

export class ImpactGuardApiClient {
  constructor(private readonly baseUrl: string) {}

  private url(route: string): string {
    return `${this.baseUrl.replace(/\/+$/, "")}${route}`;
  }

  private async request<T>(route: string, init?: RequestInit): Promise<T> {
    const resp = await fetch(this.url(route), {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
    });
    if (!resp.ok) {
      const text = await resp.text();
      throw new Error(`HTTP ${resp.status}: ${text}`);
    }
    return (await resp.json()) as T;
  }

  checkHealth(): Promise<BackendHealth> {
    return this.request<BackendHealth>("/api/health");
  }

  connectWorkspace(name: string, rootPath: string): Promise<ProjectInfo> {
    return this.request<ProjectInfo>("/api/projects", {
      method: "POST",
      body: JSON.stringify({
        name,
        source_type: "VSCODE_WORKSPACE",
        root_path: rootPath,
        description: "Connected via ImpactGuard AI VS Code Extension",
      }),
    });
  }

  scanProject(projectId: string): Promise<ScanSummary> {
    return this.request<ScanSummary>(`/api/projects/${projectId}/scan`, {
      method: "POST",
    });
  }

  analyzeFileImpact(payload: {
    project_id: string;
    target_file_path: string;
    category: string;
    description: string;
  }): Promise<AnalysisReport> {
    return this.request<AnalysisReport>("/api/impact/analyze", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }
}
