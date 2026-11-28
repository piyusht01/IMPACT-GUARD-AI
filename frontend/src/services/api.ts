import type {
  AnalysisReportDTO,
  ApprovalActionRequest,
  ApprovalRecordDTO,
  AuditEventDTO,
  ChangeImpactRequest,
  ComponentDTO,
  ComponentDetailDTO,
  DashboardSummaryDTO,
  DemoProjectInfoDTO,
  DependencyGraphResponse,
  HealthResponse,
  MonitoringEventCreateRequest,
  MonitoringEventDTO,
  ProjectCreateRequest,
  ProjectDTO,
  RepairAttemptDTO,
  ScanSummaryDTO,
  SecuritySettingsDTO,
  VerificationRunDTO,
} from "../types";

const BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, "") ||
  "http://127.0.0.1:8000";

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const isFormData =
    typeof FormData !== "undefined" && init?.body instanceof FormData;
  const headers: Record<string, string> = {
    ...(init?.headers as Record<string, string> | undefined),
  };
  if (!isFormData && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  let response: Response;
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      ...init,
      headers,
    });
  } catch (err) {
    throw new ApiError(
      0,
      `Backend unreachable at ${BASE_URL}. Ensure the ImpactGuard API server is running. (${
        err instanceof Error ? err.message : String(err)
      })`
    );
  }

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const json = await response.json();
      if (typeof json?.detail === "string") {
        detail = json.detail;
      }
    } catch {
      const text = await response.text().catch(() => "");
      if (text) detail = text;
    }
    throw new ApiError(response.status, detail);
  }

  return (await response.json()) as T;
}

export const api = {
  getHealth: () => request<HealthResponse>("/api/health"),

  getDashboard: (projectId?: string) =>
    request<DashboardSummaryDTO>(
      projectId
        ? `/api/dashboard?project_id=${encodeURIComponent(projectId)}`
        : "/api/dashboard"
    ),

  listProjects: () => request<ProjectDTO[]>("/api/projects"),

  createProject: (payload: ProjectCreateRequest) =>
    request<ProjectDTO>("/api/projects", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  connectGitHub: (payload: {
    repo_url: string;
    name?: string;
    description?: string;
  }) =>
    request<ProjectDTO>("/api/projects/connect-github", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  uploadZipProject: (file: File, name?: string) => {
    const fd = new FormData();
    fd.append("file", file);
    if (name) fd.append("name", name);
    return request<ProjectDTO>("/api/projects/upload-zip", {
      method: "POST",
      body: fd,
    });
  },

  deleteProject: (projectId: string) =>
    request<{ status: string; project_id: string }>(
      `/api/projects/${projectId}`,
      { method: "DELETE" }
    ),

  scanProject: (projectId: string) =>
    request<ScanSummaryDTO>(`/api/projects/${projectId}/scan`, {
      method: "POST",
    }),

  listScans: (projectId: string) =>
    request<ScanSummaryDTO[]>(`/api/projects/${projectId}/scans`),

  getLatestScan: (projectId: string) =>
    request<ScanSummaryDTO>(`/api/projects/${projectId}/scans/latest`),

  listComponents: (projectId: string) =>
    request<ComponentDTO[]>(`/api/projects/${projectId}/components`),

  getComponentDetail: (projectId: string, componentId: string) =>
    request<ComponentDetailDTO>(
      `/api/projects/${projectId}/components/${componentId}`
    ),

  getDependencyGraph: (projectId: string) =>
    request<DependencyGraphResponse>(`/api/projects/${projectId}/graph`),

  analyzeImpact: (payload: ChangeImpactRequest) =>
    request<AnalysisReportDTO>("/api/impact/analyze", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listImpactReports: (projectId?: string) =>
    request<AnalysisReportDTO[]>(
      projectId
        ? `/api/impact/reports?project_id=${encodeURIComponent(projectId)}`
        : "/api/impact/reports"
    ),

  getImpactReport: (reportId: string) =>
    request<AnalysisReportDTO>(`/api/impact/reports/${reportId}`),

  ingestMonitoringEvent: (payload: MonitoringEventCreateRequest) =>
    request<MonitoringEventDTO>("/api/monitoring/events", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listMonitoringEvents: (projectId?: string) =>
    request<MonitoringEventDTO[]>(
      projectId
        ? `/api/monitoring/events?project_id=${encodeURIComponent(projectId)}`
        : "/api/monitoring/events"
    ),

  investigateAndProposeRepair: (eventId: string) =>
    request<RepairAttemptDTO>(
      `/api/monitoring/events/${eventId}/investigate-repair`,
      { method: "POST" }
    ),

  listRepairs: (projectId?: string) =>
    request<RepairAttemptDTO[]>(
      projectId
        ? `/api/repairs?project_id=${encodeURIComponent(projectId)}`
        : "/api/repairs"
    ),

  getRepair: (repairId: string) =>
    request<RepairAttemptDTO>(`/api/repairs/${repairId}`),

  verifyRepair: (
    repairId: string,
    payload?: { test_command?: string; run_build?: boolean; run_typecheck?: boolean }
  ) =>
    request<VerificationRunDTO>(`/api/repairs/${repairId}/verify`, {
      method: "POST",
      body: JSON.stringify(payload ?? {}),
    }),

  retryRepair: (repairId: string) =>
    request<RepairAttemptDTO>(`/api/repairs/${repairId}/retry`, {
      method: "POST",
    }),

  decideRepair: (repairId: string, payload: ApprovalActionRequest) =>
    request<ApprovalRecordDTO>(`/api/repairs/${repairId}/decision`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listApprovals: (projectId?: string) =>
    request<ApprovalRecordDTO[]>(
      projectId
        ? `/api/approvals?project_id=${encodeURIComponent(projectId)}`
        : "/api/approvals"
    ),

  listAuditEvents: (projectId?: string) =>
    request<AuditEventDTO[]>(
      projectId
        ? `/api/audit?project_id=${encodeURIComponent(projectId)}`
        : "/api/audit"
    ),

  getSecuritySettings: () =>
    request<SecuritySettingsDTO>("/api/settings/security"),

  getDemoInfo: () => request<DemoProjectInfoDTO>("/api/demo/info"),
};
