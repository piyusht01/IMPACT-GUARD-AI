"""Pydantic v2 request and response schemas aligned with shared/api-contracts/contracts.ts."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

EvidenceConfidence = Literal["CONFIRMED", "INFERRED", "UNKNOWN"]
ImpactSeverity = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
ChangeCategory = Literal[
    "API_CONTRACT_CHANGE",
    "DATABASE_SCHEMA_CHANGE",
    "FUNCTION_SIGNATURE_CHANGE",
    "COMPONENT_REMOVAL",
    "DEPENDENCY_UPGRADE",
    "AUTH_CHANGE",
    "CONFIG_CHANGE",
    "GENERAL_MODIFICATION",
]
VerificationStatus = Literal[
    "NOT_RUN",
    "RUNNING",
    "PASSED",
    "FAILED",
    "PARTIALLY_VERIFIED",
]
RepairStatus = Literal[
    "PROPOSED",
    "VERIFIED",
    "VERIFICATION_FAILED",
    "APPROVED",
    "REJECTED",
    "APPLIED",
]
MonitoringEventStatus = Literal[
    "NEW",
    "INVESTIGATING",
    "REPAIR_PROPOSED",
    "RESOLVED",
    "MANUAL_REQUIRED",
]
ProjectSourceType = Literal[
    "LOCAL_PATH",
    "VSCODE_WORKSPACE",
    "GITHUB_REPO",
    "ZIP_UPLOAD",
]


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    service: str
    version: str
    database_connected: bool
    llm_configured: bool
    llm_provider: Optional[str] = None
    timestamp: datetime


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: Optional[str] = Field(default=None, max_length=2000)
    source_type: ProjectSourceType = "LOCAL_PATH"
    root_path: str = Field(min_length=1, max_length=1024)
    repo_url: Optional[str] = Field(default=None, max_length=512)


class GitHubConnectRequest(BaseModel):
    name: Optional[str] = Field(default=None, max_length=160)
    repo_url: str = Field(min_length=1, max_length=512)
    description: Optional[str] = Field(default=None, max_length=2000)


class ProjectDTO(BaseModel):
    id: str
    name: str
    description: Optional[str]
    source_type: str
    root_path: str
    repo_url: Optional[str]
    is_git_repo: bool
    default_branch: Optional[str]
    created_at: datetime
    updated_at: datetime
    last_scan_id: Optional[str] = None
    last_scan_status: Optional[str] = None
    last_scan_at: Optional[datetime] = None
    component_count: int = 0
    edge_count: int = 0


class ScanSummaryDTO(BaseModel):
    id: str
    project_id: str
    version: int
    status: str
    files_scanned: int
    files_excluded: int
    components_found: int
    edges_found: int
    cycles_detected: int
    stale_files_count: int
    detected_languages: List[str]
    package_dependencies: Dict[str, List[str]]
    excluded_patterns_applied: List[str]
    error_message: Optional[str]
    started_at: datetime
    completed_at: Optional[datetime]


class ComponentDTO(BaseModel):
    id: str
    project_id: str
    scan_id: str
    name: str
    qualified_name: str
    component_type: str
    language: str
    file_path: str
    start_line: int
    end_line: int
    start_col: int
    end_col: int
    signature: Optional[str]
    metadata_json: Dict[str, Any]
    is_stale: bool
    evidence_source: str
    confidence: EvidenceConfidence


class ComponentDetailDTO(BaseModel):
    component: ComponentDTO
    source_excerpt: str
    depends_on: List["DependencyEdgeDTO"]
    depended_on_by: List["DependencyEdgeDTO"]


class DependencyEdgeDTO(BaseModel):
    id: str
    source_id: str
    source_name: str
    source_file: str
    target_id: str
    target_name: str
    target_file: str
    relationship_type: str
    evidence_source: str
    confidence: EvidenceConfidence
    last_verified_at: datetime


class GraphStatsDTO(BaseModel):
    total_nodes: int
    total_edges: int
    confirmed_edges: int
    inferred_edges: int
    unknown_edges: int
    cycles_count: int


class DependencyGraphResponse(BaseModel):
    project_id: str
    scan_id: Optional[str]
    nodes: List[ComponentDTO]
    edges: List[DependencyEdgeDTO]
    cycles: List[List[str]]
    disconnected_component_ids: List[str]
    stats: GraphStatsDTO


class ChangeImpactRequest(BaseModel):
    project_id: str = Field(min_length=1)
    target_component_id: Optional[str] = None
    target_file_path: Optional[str] = None
    category: ChangeCategory
    description: str = Field(min_length=3, max_length=4000)
    proposed_snippet: Optional[str] = Field(default=None, max_length=8000)


class ImpactFindingDTO(BaseModel):
    id: str
    affected_component_id: Optional[str]
    affected_name: str
    affected_file: str
    start_line: int
    end_line: int
    dependency_depth: int
    dependency_path: List[str]
    reason: str
    potential_consequences: str
    confidence: EvidenceConfidence
    severity: ImpactSeverity
    evidence_source: str


class ImpactGraphDTO(BaseModel):
    target_id: str
    nodes: List[ComponentDTO]
    edges: List[DependencyEdgeDTO]


class AnalysisReportDTO(BaseModel):
    id: str
    project_id: str
    scan_id: str
    target_component_name: str
    target_file_path: str
    category: str
    description: str
    overall_severity: ImpactSeverity
    overall_confidence: EvidenceConfidence
    direct_impact_count: int
    indirect_impact_count: int
    recommended_tests: List[str]
    uncertainties_and_limitations: List[str]
    findings: List[ImpactFindingDTO]
    impact_graph: ImpactGraphDTO
    created_at: datetime


class MonitoringEventCreateRequest(BaseModel):
    project_id: str = Field(min_length=1)
    source: str = Field(default="instrumented-app", max_length=120)
    environment: str = Field(default="development", max_length=64)
    error_type: str = Field(min_length=1, max_length=120)
    message: str = Field(min_length=1, max_length=4000)
    stack_trace: str = Field(min_length=1, max_length=16000)
    file_path: Optional[str] = Field(default=None, max_length=512)
    line_number: Optional[int] = Field(default=None, ge=1)
    context: Dict[str, Any] = Field(default_factory=dict)


class MonitoringEventDTO(BaseModel):
    id: str
    project_id: str
    source: str
    environment: str
    error_type: str
    message: str
    stack_trace: str
    file_path: Optional[str]
    line_number: Optional[int]
    context_json: Dict[str, Any]
    status: str
    probable_cause: Optional[str]
    matched_component_id: Optional[str]
    occurred_at: datetime


class RepairPatchDTO(BaseModel):
    id: str
    file_path: str
    original_snippet: str
    proposed_snippet: str
    unified_diff: str


class VerificationRunDTO(BaseModel):
    id: str
    repair_id: str
    status: VerificationStatus
    commands_run: List[str]
    tests_passed: int
    tests_failed: int
    tests_not_run: int
    build_status: str
    typecheck_status: str
    logs: str
    unresolved_issues: List[str]
    started_at: datetime
    completed_at: Optional[datetime]


class RepairAttemptDTO(BaseModel):
    id: str
    project_id: str
    monitoring_event_id: str
    status: str
    generation_method: str
    workspace_strategy: str
    workspace_path: str
    base_commit_or_snapshot: str
    probable_cause: str
    explanation: str
    affected_file: str
    affected_line: Optional[int]
    original_code_context: str
    safety_warnings: List[str]
    patches: List[RepairPatchDTO]
    latest_verification: Optional[VerificationRunDTO]
    created_at: datetime
    updated_at: datetime


class ApprovalActionRequest(BaseModel):
    reviewer: str = Field(min_length=1, max_length=120)
    decision: Literal["APPROVE", "REJECT"]
    comment: Optional[str] = Field(default=None, max_length=2000)
    confirmed: bool = False
    target_branch: Optional[str] = Field(default=None, max_length=120)
    intended_action: Optional[
        Literal["APPLY_TO_REPAIR_BRANCH", "RECORD_APPROVAL_ONLY"]
    ] = "RECORD_APPROVAL_ONLY"


class ApprovalRecordDTO(BaseModel):
    id: str
    repair_id: str
    project_id: str
    reviewer: str
    decision: str
    comment: Optional[str]
    target_branch: Optional[str]
    intended_action: Optional[str]
    operation_status: str
    operation_detail: Optional[str]
    created_at: datetime


class AuditEventDTO(BaseModel):
    id: str
    project_id: Optional[str]
    actor: str
    action: str
    resource_type: str
    resource_id: str
    details_json: Dict[str, Any]
    created_at: datetime


class ActivityItemDTO(BaseModel):
    id: str
    kind: Literal["ANALYSIS", "REPAIR", "SCAN", "MONITORING"]
    title: str
    target_component: str
    date: datetime
    affected_count: int
    severity: str
    confidence: str
    status: str
    route: str


class DashboardSummaryDTO(BaseModel):
    project_count: int
    active_project: Optional[ProjectDTO]
    components_analysed: int
    analyses_completed: int
    high_risk_dependencies: int
    open_runtime_issues: int
    repairs_awaiting_approval: int
    verified_repairs: int
    recent_activity: List[ActivityItemDTO]


class VerifyRepairRequest(BaseModel):
    test_command: Optional[str] = None
    run_build: bool = False
    run_typecheck: bool = False
