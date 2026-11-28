"""FastAPI REST API routes for ImpactGuard AI."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_exclusion_summary, redact_secrets, validate_relative_patch_path
from app.database.session import check_db_health, get_db
from app.dependency_engine.graph import DependencyGraphEngine
from app.impact_engine.analyzer import analyze_change_impact
from app.models.entities import (
    AnalysisReport,
    ApprovalRecord,
    AuditEvent,
    ChangeProposal,
    Component,
    DependencyEdge,
    ImpactFinding,
    MonitoringEvent,
    Project,
    ProjectScan,
    RepairAttempt,
)
from app.schemas.api import (
    ActivityItemDTO,
    AnalysisReportDTO,
    ApprovalActionRequest,
    ApprovalRecordDTO,
    AuditEventDTO,
    ChangeImpactRequest,
    ComponentDTO,
    ComponentDetailDTO,
    DashboardSummaryDTO,
    DependencyGraphResponse,
    GitHubConnectRequest,
    HealthResponse,
    ImpactFindingDTO,
    ImpactGraphDTO,
    MonitoringEventCreateRequest,
    MonitoringEventDTO,
    ProjectCreateRequest,
    ProjectDTO,
    RepairAttemptDTO,
    ScanSummaryDTO,
    VerificationRunDTO,
    VerifyRepairRequest,
)
from app.services.approval_service import process_repair_decision
from app.services.audit_service import record_audit_event
from app.services.project_service import (
    build_dependency_graph_response,
    connect_github_repository,
    import_zip_project,
    refresh_stale_flags,
    register_project,
    run_project_scan,
    serialize_component,
    serialize_edge,
    serialize_project,
    serialize_scan,
)
from app.services.repair_service import (
    ingest_monitoring_event,
    investigate_and_propose_repair,
    serialize_monitoring_event,
    serialize_repair,
    serialize_verification,
    verify_repair,
)

router = APIRouter(prefix="/api")


def _serialize_analysis_report(
    db: Session,
    report: AnalysisReport,
) -> AnalysisReportDTO:
    graph_json = report.impact_graph_json or {}
    node_ids = graph_json.get("node_ids", [])
    target_id = graph_json.get("target_id", "")

    comps = (
        db.scalars(select(Component).where(Component.id.in_(node_ids))).all()
        if node_ids
        else []
    )
    comp_map = {c.id: c for c in comps}
    edges = (
        db.scalars(
            select(DependencyEdge).where(
                DependencyEdge.scan_id == report.scan_id,
                DependencyEdge.source_id.in_(node_ids),
                DependencyEdge.target_id.in_(node_ids),
            )
        ).all()
        if node_ids
        else []
    )

    return AnalysisReportDTO(
        id=report.id,
        project_id=report.project_id,
        scan_id=report.scan_id,
        target_component_name=report.target_component_name,
        target_file_path=report.target_file_path,
        category=report.category,
        description=report.description,
        overall_severity=report.overall_severity,  # type: ignore[arg-type]
        overall_confidence=report.overall_confidence,  # type: ignore[arg-type]
        direct_impact_count=report.direct_impact_count,
        indirect_impact_count=report.indirect_impact_count,
        recommended_tests=report.recommended_tests or [],
        uncertainties_and_limitations=report.uncertainties_and_limitations or [],
        findings=[
            ImpactFindingDTO(
                id=f.id,
                affected_component_id=f.affected_component_id,
                affected_name=f.affected_name,
                affected_file=f.affected_file,
                start_line=f.start_line,
                end_line=f.end_line,
                dependency_depth=f.dependency_depth,
                dependency_path=f.dependency_path or [],
                reason=f.reason,
                potential_consequences=f.potential_consequences,
                confidence=f.confidence,  # type: ignore[arg-type]
                severity=f.severity,  # type: ignore[arg-type]
                evidence_source=f.evidence_source,
            )
            for f in report.findings
        ],
        impact_graph=ImpactGraphDTO(
            target_id=target_id,
            nodes=[serialize_component(c) for c in comps],
            edges=[
                serialize_edge(e, comp_map)
                for e in edges
                if e.source_id in comp_map and e.target_id in comp_map
            ],
        ),
        created_at=report.created_at,
    )


@router.get("/health", response_model=HealthResponse, tags=["system"])
def health_check() -> HealthResponse:
    db_ok = check_db_health()
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        database_connected=db_ok,
        llm_configured=settings.llm_configured,
        llm_provider=settings.LLM_MODEL if settings.llm_configured else None,
        timestamp=datetime.now(timezone.utc),
    )


@router.get("/dashboard", response_model=DashboardSummaryDTO, tags=["dashboard"])
def get_dashboard_summary(
    project_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> DashboardSummaryDTO:
    projects = db.scalars(select(Project).order_by(desc(Project.updated_at))).all()
    active_project: Optional[Project] = None
    if project_id:
        active_project = db.get(Project, project_id)
    elif projects:
        active_project = projects[0]

    comp_count = 0
    high_risk_deps = 0
    if active_project:
        latest_scan = db.scalar(
            select(ProjectScan)
            .where(
                ProjectScan.project_id == active_project.id,
                ProjectScan.status == "COMPLETED",
            )
            .order_by(desc(ProjectScan.version))
            .limit(1)
        )
        if latest_scan:
            comp_count = latest_scan.components_found
            edges = db.scalars(
                select(DependencyEdge).where(DependencyEdge.scan_id == latest_scan.id)
            ).all()
            high_risk_deps = sum(
                1
                for e in edges
                if e.relationship_type in {"CALLS_API", "DB_OPERATION"}
                or e.confidence in {"INFERRED", "UNKNOWN"}
            )

    analyses_query = select(AnalysisReport)
    events_query = select(MonitoringEvent)
    repairs_query = select(RepairAttempt)
    if active_project:
        analyses_query = analyses_query.where(
            AnalysisReport.project_id == active_project.id
        )
        events_query = events_query.where(
            MonitoringEvent.project_id == active_project.id
        )
        repairs_query = repairs_query.where(
            RepairAttempt.project_id == active_project.id
        )

    analyses = db.scalars(analyses_query.order_by(desc(AnalysisReport.created_at))).all()
    events = db.scalars(events_query.order_by(desc(MonitoringEvent.occurred_at))).all()
    repairs = db.scalars(repairs_query.order_by(desc(RepairAttempt.created_at))).all()

    open_issues = sum(1 for e in events if e.status != "RESOLVED")
    awaiting_approval = sum(
        1 for r in repairs if r.status in {"PROPOSED", "VERIFIED", "VERIFICATION_FAILED"}
    )
    verified_repairs = sum(
        1 for r in repairs if r.status in {"VERIFIED", "APPROVED", "APPLIED"}
    )

    activity: List[ActivityItemDTO] = []
    for rep in analyses[:10]:
        activity.append(
            ActivityItemDTO(
                id=rep.id,
                kind="ANALYSIS",
                title=f"{rep.category.replace('_', ' ').title()}",
                target_component=rep.target_component_name,
                date=rep.created_at,
                affected_count=rep.direct_impact_count + rep.indirect_impact_count,
                severity=rep.overall_severity,
                confidence=rep.overall_confidence,
                status="COMPLETED",
                route=f"/impact?reportId={rep.id}",
            )
        )
    for repair in repairs[:10]:
        activity.append(
            ActivityItemDTO(
                id=repair.id,
                kind="REPAIR",
                title=f"Repair: {repair.affected_file}",
                target_component=repair.affected_file,
                date=repair.created_at,
                affected_count=len(repair.patches),
                severity="HIGH" if repair.status == "VERIFICATION_FAILED" else "MEDIUM",
                confidence="CONFIRMED" if repair.status in {"VERIFIED", "APPROVED", "APPLIED"} else "INFERRED",
                status=repair.status,
                route=f"/repairs/{repair.id}",
            )
        )
    activity.sort(key=lambda a: a.date, reverse=True)

    return DashboardSummaryDTO(
        project_count=len(projects),
        active_project=serialize_project(db, active_project) if active_project else None,
        components_analysed=comp_count,
        analyses_completed=len(analyses),
        high_risk_dependencies=high_risk_deps,
        open_runtime_issues=open_issues,
        repairs_awaiting_approval=awaiting_approval,
        verified_repairs=verified_repairs,
        recent_activity=activity[:12],
    )


@router.get("/projects", response_model=List[ProjectDTO], tags=["projects"])
def list_projects(db: Session = Depends(get_db)) -> List[ProjectDTO]:
    projects = db.scalars(select(Project).order_by(desc(Project.updated_at))).all()
    return [serialize_project(db, p) for p in projects]


@router.post("/projects", response_model=ProjectDTO, status_code=201, tags=["projects"])
def create_project(
    req: ProjectCreateRequest, db: Session = Depends(get_db)
) -> ProjectDTO:
    project = register_project(db, req)
    return serialize_project(db, project)


@router.post("/projects/connect-github", response_model=ProjectDTO, status_code=201, tags=["projects"])
def connect_github(
    req: GitHubConnectRequest, db: Session = Depends(get_db)
) -> ProjectDTO:
    project = connect_github_repository(
        db, repo_url=req.repo_url, name=req.name, description=req.description
    )
    return serialize_project(db, project)


@router.post("/projects/upload-zip", response_model=ProjectDTO, status_code=201, tags=["projects"])
async def upload_zip_project(
    file: UploadFile = File(...),
    name: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
) -> ProjectDTO:
    project = await import_zip_project(db, file=file, project_name=name)
    return serialize_project(db, project)


@router.get("/projects/{project_id}", response_model=ProjectDTO, tags=["projects"])
def get_project(project_id: str, db: Session = Depends(get_db)) -> ProjectDTO:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    return serialize_project(db, project)


@router.delete("/projects/{project_id}", tags=["projects"])
def delete_project(project_id: str, db: Session = Depends(get_db)) -> dict[str, str]:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    db.delete(project)
    db.commit()
    return {"status": "deleted", "project_id": project_id}


@router.post("/projects/{project_id}/scan", response_model=ScanSummaryDTO, tags=["scans"])
def scan_project(project_id: str, db: Session = Depends(get_db)) -> ScanSummaryDTO:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    scan = run_project_scan(db, project)
    return serialize_scan(scan)


@router.get("/projects/{project_id}/scans", response_model=List[ScanSummaryDTO], tags=["scans"])
def list_project_scans(
    project_id: str, db: Session = Depends(get_db)
) -> List[ScanSummaryDTO]:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    scans = db.scalars(
        select(ProjectScan)
        .where(ProjectScan.project_id == project_id)
        .order_by(desc(ProjectScan.version))
    ).all()
    return [serialize_scan(s) for s in scans]


@router.get("/projects/{project_id}/scans/latest", response_model=ScanSummaryDTO, tags=["scans"])
def get_latest_scan(project_id: str, db: Session = Depends(get_db)) -> ScanSummaryDTO:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    scan = db.scalar(
        select(ProjectScan)
        .where(ProjectScan.project_id == project_id)
        .order_by(desc(ProjectScan.version))
        .limit(1)
    )
    if not scan:
        raise HTTPException(status_code=404, detail="Project has not been scanned yet.")
    refresh_stale_flags(db, project, scan)
    return serialize_scan(scan)


@router.get("/projects/{project_id}/components", response_model=List[ComponentDTO], tags=["analysis"])
def list_project_components(
    project_id: str,
    limit: int = Query(default=500, ge=1, le=2500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> List[ComponentDTO]:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    latest_scan = db.scalar(
        select(ProjectScan)
        .where(ProjectScan.project_id == project_id, ProjectScan.status == "COMPLETED")
        .order_by(desc(ProjectScan.version))
        .limit(1)
    )
    if not latest_scan:
        return []
    refresh_stale_flags(db, project, latest_scan)
    comps = db.scalars(
        select(Component)
        .where(Component.scan_id == latest_scan.id)
        .offset(offset)
        .limit(limit)
    ).all()
    return [serialize_component(c) for c in comps]


@router.get("/projects/{project_id}/components/{component_id}", response_model=ComponentDetailDTO, tags=["analysis"])
def get_component_detail(
    project_id: str, component_id: str, db: Session = Depends(get_db)
) -> ComponentDetailDTO:
    project = db.get(Project, project_id)
    comp = db.get(Component, component_id)
    if not project or not comp or comp.project_id != project_id:
        raise HTTPException(status_code=404, detail="Component not found.")

    scan_comps = db.scalars(
        select(Component).where(Component.scan_id == comp.scan_id)
    ).all()
    comp_map = {c.id: c for c in scan_comps}

    outgoing = db.scalars(
        select(DependencyEdge).where(
            DependencyEdge.scan_id == comp.scan_id,
            DependencyEdge.source_id == comp.id,
        )
    ).all()
    incoming = db.scalars(
        select(DependencyEdge).where(
            DependencyEdge.scan_id == comp.scan_id,
            DependencyEdge.target_id == comp.id,
        )
    ).all()

    excerpt = ""
    if comp.file_path != "(unresolved)":
        try:
            target_file = validate_relative_patch_path(Path(project.root_path), comp.file_path)
            if target_file.is_file():
                lines = target_file.read_text(encoding="utf-8", errors="replace").splitlines()
                s = max(0, comp.start_line - 1)
                e = min(len(lines), max(comp.end_line, comp.start_line + 15))
                excerpt = redact_secrets(
                    "\n".join(f"{i + 1:4d} | {lines[i]}" for i in range(s, e))
                )
        except Exception:
            excerpt = ""

    return ComponentDetailDTO(
        component=serialize_component(comp),
        source_excerpt=excerpt,
        depends_on=[serialize_edge(e, comp_map) for e in outgoing if e.target_id in comp_map],
        depended_on_by=[serialize_edge(e, comp_map) for e in incoming if e.source_id in comp_map],
    )


@router.get("/projects/{project_id}/graph", response_model=DependencyGraphResponse, tags=["dependency-graph"])
def get_dependency_graph(
    project_id: str, db: Session = Depends(get_db)
) -> DependencyGraphResponse:
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    return build_dependency_graph_response(db, project)


@router.post("/impact/analyze", response_model=AnalysisReportDTO, tags=["impact"])
def analyze_impact(
    req: ChangeImpactRequest, db: Session = Depends(get_db)
) -> AnalysisReportDTO:
    project = db.get(Project, req.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    latest_scan = db.scalar(
        select(ProjectScan)
        .where(ProjectScan.project_id == project.id, ProjectScan.status == "COMPLETED")
        .order_by(desc(ProjectScan.version))
        .limit(1)
    )
    if not latest_scan:
        raise HTTPException(
            status_code=400,
            detail="Project must be scanned before running change-impact analysis.",
        )

    if not req.target_component_id and not req.target_file_path:
        raise HTTPException(
            status_code=400,
            detail="Either target_component_id or target_file_path must be specified.",
        )

    refresh_stale_flags(db, project, latest_scan)
    components = db.scalars(
        select(Component).where(Component.scan_id == latest_scan.id)
    ).all()
    edges = db.scalars(
        select(DependencyEdge).where(DependencyEdge.scan_id == latest_scan.id)
    ).all()

    try:
        computed = analyze_change_impact(
            components=components,
            edges=edges,
            target_component_id=req.target_component_id,
            target_file_path=req.target_file_path,
            category=req.category,
            description=req.description,
            project_root=Path(project.root_path),
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))

    proposal = ChangeProposal(
        project_id=project.id,
        target_component_id=req.target_component_id,
        target_file_path=computed.target_file_path,
        category=req.category,
        description=req.description,
        proposed_snippet=req.proposed_snippet,
    )
    db.add(proposal)
    db.flush()

    report = AnalysisReport(
        project_id=project.id,
        scan_id=latest_scan.id,
        proposal_id=proposal.id,
        target_component_name=computed.target_component_name,
        target_file_path=computed.target_file_path,
        category=req.category,
        description=req.description,
        overall_severity=computed.overall_severity,
        overall_confidence=computed.overall_confidence,
        direct_impact_count=computed.direct_impact_count,
        indirect_impact_count=computed.indirect_impact_count,
        recommended_tests=computed.recommended_tests,
        uncertainties_and_limitations=computed.uncertainties_and_limitations,
        impact_graph_json={
            "target_id": computed.primary_target_id,
            "node_ids": [n.id for n in computed.subgraph_nodes],
        },
    )
    db.add(report)
    db.flush()

    for f in computed.findings:
        db.add(
            ImpactFinding(
                report_id=report.id,
                affected_component_id=f.affected_component_id,
                affected_name=f.affected_name,
                affected_file=f.affected_file,
                start_line=f.start_line,
                end_line=f.end_line,
                dependency_depth=f.dependency_depth,
                dependency_path=f.dependency_path,
                reason=f.reason,
                potential_consequences=f.potential_consequences,
                confidence=f.confidence,
                severity=f.severity,
                evidence_source=f.evidence_source,
            )
        )

    db.commit()
    db.refresh(report)

    record_audit_event(
        db,
        actor="local-user",
        action="CHANGE_IMPACT_ANALYZED",
        resource_type="analysis_report",
        resource_id=report.id,
        project_id=project.id,
        details={
            "category": req.category,
            "target": computed.target_component_name,
            "findings": len(computed.findings),
            "severity": computed.overall_severity,
        },
    )
    return _serialize_analysis_report(db, report)


@router.get("/impact/reports", response_model=List[AnalysisReportDTO], tags=["impact"])
def list_impact_reports(
    project_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[AnalysisReportDTO]:
    stmt = select(AnalysisReport).order_by(desc(AnalysisReport.created_at))
    if project_id:
        stmt = stmt.where(AnalysisReport.project_id == project_id)
    reports = db.scalars(stmt.limit(50)).all()
    return [_serialize_analysis_report(db, r) for r in reports]


@router.get("/impact/reports/{report_id}", response_model=AnalysisReportDTO, tags=["impact"])
def get_impact_report(report_id: str, db: Session = Depends(get_db)) -> AnalysisReportDTO:
    report = db.get(AnalysisReport, report_id)
    if not report:
        raise HTTPException(status_code=404, detail="Analysis report not found.")
    return _serialize_analysis_report(db, report)


@router.post("/monitoring/events", response_model=MonitoringEventDTO, status_code=201, tags=["monitoring"])
def create_monitoring_event(
    req: MonitoringEventCreateRequest, db: Session = Depends(get_db)
) -> MonitoringEventDTO:
    ev = ingest_monitoring_event(db, req)
    return serialize_monitoring_event(ev)


@router.get("/monitoring/events", response_model=List[MonitoringEventDTO], tags=["monitoring"])
def list_monitoring_events(
    project_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[MonitoringEventDTO]:
    stmt = select(MonitoringEvent).order_by(desc(MonitoringEvent.occurred_at))
    if project_id:
        stmt = stmt.where(MonitoringEvent.project_id == project_id)
    events = db.scalars(stmt.limit(100)).all()
    return [serialize_monitoring_event(e) for e in events]


@router.post("/monitoring/events/{event_id}/investigate-repair", response_model=RepairAttemptDTO, status_code=201, tags=["repairs"])
def trigger_investigation_and_repair(
    event_id: str,
    auto_verify: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> RepairAttemptDTO:
    event = db.get(MonitoringEvent, event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Monitoring event not found.")
    repair = investigate_and_propose_repair(db, event=event, auto_verify=auto_verify)
    return serialize_repair(repair)


@router.get("/repairs", response_model=List[RepairAttemptDTO], tags=["repairs"])
def list_repairs(
    project_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[RepairAttemptDTO]:
    stmt = select(RepairAttempt).order_by(desc(RepairAttempt.created_at))
    if project_id:
        stmt = stmt.where(RepairAttempt.project_id == project_id)
    repairs = db.scalars(stmt.limit(100)).all()
    return [serialize_repair(r) for r in repairs]


@router.get("/repairs/{repair_id}", response_model=RepairAttemptDTO, tags=["repairs"])
def get_repair(repair_id: str, db: Session = Depends(get_db)) -> RepairAttemptDTO:
    repair = db.get(RepairAttempt, repair_id)
    if not repair:
        raise HTTPException(status_code=404, detail="Repair attempt not found.")
    return serialize_repair(repair)


@router.get("/repairs/{repair_id}/diff", tags=["repairs"])
def get_repair_diff(repair_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    repair = db.get(RepairAttempt, repair_id)
    if not repair:
        raise HTTPException(status_code=404, detail="Repair attempt not found.")
    return {
        "repair_id": repair.id,
        "workspace_strategy": repair.workspace_strategy,
        "patches": [
            {
                "file_path": p.file_path,
                "unified_diff": p.unified_diff,
                "original_snippet": p.original_snippet,
                "proposed_snippet": p.proposed_snippet,
            }
            for p in repair.patches
        ],
    }


@router.post("/repairs/{repair_id}/verify", response_model=VerificationRunDTO, tags=["repairs"])
def run_repair_verification(
    repair_id: str,
    req: VerifyRepairRequest = VerifyRepairRequest(),
    db: Session = Depends(get_db),
) -> VerificationRunDTO:
    repair = db.get(RepairAttempt, repair_id)
    if not repair:
        raise HTTPException(status_code=404, detail="Repair attempt not found.")
    ver = verify_repair(
        db,
        repair=repair,
        custom_test_command=req.test_command,
        run_build=req.run_build,
        run_typecheck=req.run_typecheck,
    )
    return serialize_verification(ver)


@router.post("/repairs/{repair_id}/retry", response_model=RepairAttemptDTO, tags=["repairs"])
def retry_repair_proposal(
    repair_id: str, db: Session = Depends(get_db)
) -> RepairAttemptDTO:
    repair = db.get(RepairAttempt, repair_id)
    if not repair:
        raise HTTPException(status_code=404, detail="Repair attempt not found.")
    event = db.get(MonitoringEvent, repair.monitoring_event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Original monitoring event not found.")
    new_repair = investigate_and_propose_repair(db, event=event, auto_verify=True)
    return serialize_repair(new_repair)


@router.post("/repairs/{repair_id}/decision", response_model=ApprovalRecordDTO, tags=["approvals"])
def decide_repair(
    repair_id: str,
    req: ApprovalActionRequest,
    db: Session = Depends(get_db),
) -> ApprovalRecordDTO:
    repair = db.get(RepairAttempt, repair_id)
    if not repair:
        raise HTTPException(status_code=404, detail="Repair attempt not found.")
    project = db.get(Project, repair.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    record, _ = process_repair_decision(
        db, repair=repair, project=project, req=req
    )
    return ApprovalRecordDTO(
        id=record.id,
        repair_id=record.repair_id,
        project_id=record.project_id,
        reviewer=record.reviewer,
        decision=record.decision,
        comment=record.comment,
        target_branch=record.target_branch,
        intended_action=record.intended_action,
        operation_status=record.operation_status,
        operation_detail=record.operation_detail,
        created_at=record.created_at,
    )


@router.get("/approvals", response_model=List[ApprovalRecordDTO], tags=["approvals"])
def list_approvals(
    project_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[ApprovalRecordDTO]:
    stmt = select(ApprovalRecord).order_by(desc(ApprovalRecord.created_at))
    if project_id:
        stmt = stmt.where(ApprovalRecord.project_id == project_id)
    records = db.scalars(stmt.limit(100)).all()
    return [
        ApprovalRecordDTO(
            id=r.id,
            repair_id=r.repair_id,
            project_id=r.project_id,
            reviewer=r.reviewer,
            decision=r.decision,
            comment=r.comment,
            target_branch=r.target_branch,
            intended_action=r.intended_action,
            operation_status=r.operation_status,
            operation_detail=r.operation_detail,
            created_at=r.created_at,
        )
        for r in records
    ]


@router.get("/audit", response_model=List[AuditEventDTO], tags=["audit"])
def list_audit_events(
    project_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> List[AuditEventDTO]:
    stmt = select(AuditEvent).order_by(desc(AuditEvent.created_at))
    if project_id:
        stmt = stmt.where(AuditEvent.project_id == project_id)
    events = db.scalars(stmt.limit(150)).all()
    return [
        AuditEventDTO(
            id=e.id,
            project_id=e.project_id,
            actor=e.actor,
            action=e.action,
            resource_type=e.resource_type,
            resource_id=e.resource_id,
            details_json=e.details_json or {},
            created_at=e.created_at,
        )
        for e in events
    ]


@router.get("/settings/security", tags=["settings"])
def get_security_settings() -> dict[str, object]:
    """Expose non-sensitive security policy and provider status."""
    return {
        "exclusion_policy": get_exclusion_summary(),
        "max_file_bytes": settings.MAX_FILE_BYTES,
        "max_scan_files": settings.MAX_SCAN_FILES,
        "command_timeout_seconds": settings.COMMAND_TIMEOUT_SECONDS,
        "llm_configured": settings.llm_configured,
        "llm_model": settings.LLM_MODEL if settings.llm_configured else None,
        "auto_merge_enabled": False,
        "auto_push_enabled": False,
    }


@router.get("/demo/info", tags=["demo"])
def get_demo_project_info() -> dict[str, object]:
    """Return local path and availability of the bundled PulseLedger demo project."""
    demo_dir = (settings.REPO_ROOT / "demo-project").resolve()
    return {
        "name": "PulseLedger Demo App",
        "root_path": str(demo_dir),
        "exists": demo_dir.is_dir(),
        "recommended_change_file": "backend/services/user_service.py",
    }
