// Shared API Contracts between ImpactGuard AI Backend (FastAPI/Pydantic),
// Frontend (React/TypeScript), and VS Code Extension (TypeScript).

export type EvidenceConfidence = 'CONFIRMED' | 'INFERRED' | 'UNKNOWN';

export type ImpactSeverity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';

export type ChangeCategory =
  | 'API_CONTRACT_CHANGE'
  | 'DATABASE_SCHEMA_CHANGE'
  | 'FUNCTION_SIGNATURE_CHANGE'
  | 'COMPONENT_REMOVAL'
  | 'DEPENDENCY_UPGRADE'
  | 'AUTH_CHANGE'
  | 'CONFIG_CHANGE'
  | 'GENERAL_MODIFICATION';

export type VerificationStatus =
  | 'NOT_RUN'
  | 'RUNNING'
  | 'PASSED'
  | 'FAILED'
  | 'PARTIALLY_VERIFIED';

export type RepairStatus =
  | 'PROPOSED'
  | 'VERIFIED'
  | 'VERIFICATION_FAILED'
  | 'APPROVED'
  | 'REJECTED'
  | 'APPLIED';

export type MonitoringEventStatus =
  | 'NEW'
  | 'INVESTIGATING'
  | 'REPAIR_PROPOSED'
  | 'RESOLVED'
  | 'MANUAL_REQUIRED';

export type ProjectSourceType = 'LOCAL_PATH' | 'VSCODE_WORKSPACE' | 'GITHUB_REPO' | 'ZIP_UPLOAD';

export interface HealthResponse {
  status: 'ok' | 'degraded';
  service: string;
  version: string;
  database_connected: boolean;
  llm_configured: boolean;
  llm_provider: string | null;
  timestamp: string;
}

export interface ProjectDTO {
  id: string;
  name: string;
  description: string | null;
  source_type: ProjectSourceType;
  root_path: string;
  repo_url: string | null;
  is_git_repo: boolean;
  default_branch: string | null;
  created_at: string;
  updated_at: string;
  last_scan_id: string | null;
  last_scan_status: string | null;
  last_scan_at: string | null;
  component_count: number;
  edge_count: number;
}

export interface ProjectCreateRequest {
  name: string;
  description?: string;
  source_type: ProjectSourceType;
  root_path: string;
  repo_url?: string;
}

export interface ScanSummaryDTO {
  id: string;
  project_id: string;
  version: number;
  status: 'PENDING' | 'RUNNING' | 'COMPLETED' | 'FAILED';
  files_scanned: number;
  files_excluded: number;
  components_found: number;
  edges_found: number;
  cycles_detected: number;
  stale_files_count: number;
  detected_languages: string[];
  package_dependencies: Record<string, string[]>;
  excluded_patterns_applied: string[];
  error_message: string | null;
  started_at: string;
  completed_at: string | null;
}

export interface ComponentDTO {
  id: string;
  project_id: string;
  scan_id: string;
  name: string;
  qualified_name: string;
  component_type: string;
  language: string;
  file_path: string;
  start_line: number;
  end_line: number;
  start_col: number;
  end_col: number;
  signature: string | null;
  metadata_json: Record<string, unknown>;
  is_stale: boolean;
  evidence_source: string;
  confidence: EvidenceConfidence;
}

export interface DependencyEdgeDTO {
  id: string;
  source_id: string;
  source_name: string;
  source_file: string;
  target_id: string;
  target_name: string;
  target_file: string;
  relationship_type: string;
  evidence_source: string;
  confidence: EvidenceConfidence;
  last_verified_at: string;
}

export interface DependencyGraphResponse {
  project_id: string;
  scan_id: string | null;
  nodes: ComponentDTO[];
  edges: DependencyEdgeDTO[];
  cycles: string[][];
  disconnected_component_ids: string[];
  stats: {
    total_nodes: number;
    total_edges: number;
    confirmed_edges: number;
    inferred_edges: number;
    unknown_edges: number;
    cycles_count: number;
  };
}

export interface ChangeImpactRequest {
  project_id: string;
  target_component_id?: string;
  target_file_path?: string;
  category: ChangeCategory;
  description: string;
  proposed_snippet?: string;
}

export interface ImpactFindingDTO {
  id: string;
  affected_component_id: string | null;
  affected_name: string;
  affected_file: string;
  start_line: number;
  end_line: number;
  dependency_depth: number;
  dependency_path: string[];
  reason: string;
  potential_consequences: string;
  confidence: EvidenceConfidence;
  severity: ImpactSeverity;
  evidence_source: string;
}

export interface AnalysisReportDTO {
  id: string;
  project_id: string;
  scan_id: string;
  target_component_name: string;
  target_file_path: string;
  category: ChangeCategory;
  description: string;
  overall_severity: ImpactSeverity;
  overall_confidence: EvidenceConfidence;
  direct_impact_count: number;
  indirect_impact_count: number;
  recommended_tests: string[];
  uncertainties_and_limitations: string[];
  findings: ImpactFindingDTO[];
  impact_graph: {
    target_id: string;
    nodes: ComponentDTO[];
    edges: DependencyEdgeDTO[];
  };
  created_at: string;
}

export interface MonitoringEventCreateRequest {
  project_id: string;
  source?: string;
  environment?: string;
  error_type: string;
  message: string;
  stack_trace: string;
  file_path?: string;
  line_number?: number;
  context?: Record<string, unknown>;
}

export interface MonitoringEventDTO {
  id: string;
  project_id: string;
  source: string;
  environment: string;
  error_type: string;
  message: string;
  stack_trace: string;
  file_path: string | null;
  line_number: number | null;
  context_json: Record<string, unknown>;
  status: MonitoringEventStatus;
  probable_cause: string | null;
  matched_component_id: string | null;
  occurred_at: string;
}

export interface RepairPatchDTO {
  id: string;
  file_path: string;
  original_snippet: string;
  proposed_snippet: string;
  unified_diff: string;
}

export interface VerificationRunDTO {
  id: string;
  repair_id: string;
  status: VerificationStatus;
  commands_run: string[];
  tests_passed: number;
  tests_failed: number;
  tests_not_run: number;
  build_status: string;
  typecheck_status: string;
  logs: string;
  unresolved_issues: string[];
  started_at: string;
  completed_at: string | null;
}

export interface RepairAttemptDTO {
  id: string;
  project_id: string;
  monitoring_event_id: string;
  status: RepairStatus;
  generation_method: 'DETERMINISTIC_RULE_ENGINE' | 'LLM_ASSISTED' | 'MANUAL_RECOMMENDATION';
  workspace_strategy: 'GIT_WORKTREE' | 'ISOLATED_COPY';
  workspace_path: string;
  base_commit_or_snapshot: string;
  probable_cause: string;
  explanation: string;
  affected_file: string;
  affected_line: number | null;
  original_code_context: string;
  safety_warnings: string[];
  patches: RepairPatchDTO[];
  latest_verification: VerificationRunDTO | null;
  created_at: string;
  updated_at: string;
}

export interface ApprovalActionRequest {
  reviewer: string;
  decision: 'APPROVE' | 'REJECT';
  comment?: string;
  confirmed?: boolean;
  target_branch?: string;
  intended_action?: 'APPLY_TO_REPAIR_BRANCH' | 'RECORD_APPROVAL_ONLY';
}

export interface ApprovalRecordDTO {
  id: string;
  repair_id: string;
  project_id: string;
  reviewer: string;
  decision: string;
  comment: string | null;
  target_branch: string | null;
  intended_action: string | null;
  operation_status: string;
  operation_detail: string | null;
  created_at: string;
}

export interface AuditEventDTO {
  id: string;
  project_id: string | null;
  actor: string;
  action: string;
  resource_type: string;
  resource_id: string;
  details_json: Record<string, unknown>;
  created_at: string;
}

export interface DashboardSummaryDTO {
  project_count: number;
  active_project: ProjectDTO | null;
  components_analysed: number;
  analyses_completed: number;
  high_risk_dependencies: number;
  open_runtime_issues: number;
  repairs_awaiting_approval: number;
  verified_repairs: number;
  recent_activity: Array<{
    id: string;
    kind: 'ANALYSIS' | 'REPAIR' | 'SCAN' | 'MONITORING';
    title: string;
    target_component: string;
    date: string;
    affected_count: number;
    severity: string;
    confidence: string;
    status: string;
    route: string;
  }>;
}
