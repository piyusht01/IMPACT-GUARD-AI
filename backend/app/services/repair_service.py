"""Service orchestrating monitoring ingestion, bug investigation, isolated repair, and verification."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.bug_detector.detector import investigate_runtime_error
from app.core.security import SecurityValidationError, redact_secrets
from app.models.entities import (
    Component,
    MonitoringEvent,
    Project,
    ProjectScan,
    RepairAttempt,
    RepairPatch,
    VerificationRun,
)
from app.repair_engine.proposer import generate_and_apply_repair_in_workspace
from app.repair_engine.workspace import create_isolated_workspace
from app.schemas.api import (
    MonitoringEventCreateRequest,
    MonitoringEventDTO,
    RepairAttemptDTO,
    RepairPatchDTO,
    VerificationRunDTO,
)
from app.services.audit_service import record_audit_event
from app.verification.runner import run_verification_suite


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def serialize_monitoring_event(ev: MonitoringEvent) -> MonitoringEventDTO:
    return MonitoringEventDTO(
        id=ev.id,
        project_id=ev.project_id,
        source=ev.source,
        environment=ev.environment,
        error_type=ev.error_type,
        message=ev.message,
        stack_trace=ev.stack_trace,
        file_path=ev.file_path,
        line_number=ev.line_number,
        context_json=ev.context_json or {},
        status=ev.status,
        probable_cause=ev.probable_cause,
        matched_component_id=ev.matched_component_id,
        occurred_at=ev.occurred_at,
    )


def serialize_verification(v: VerificationRun) -> VerificationRunDTO:
    return VerificationRunDTO(
        id=v.id,
        repair_id=v.repair_id,
        status=v.status,  # type: ignore[arg-type]
        commands_run=v.commands_run or [],
        tests_passed=v.tests_passed,
        tests_failed=v.tests_failed,
        tests_not_run=v.tests_not_run,
        build_status=v.build_status,
        typecheck_status=v.typecheck_status,
        logs=v.logs,
        unresolved_issues=v.unresolved_issues or [],
        started_at=v.started_at,
        completed_at=v.completed_at,
    )


def serialize_repair(repair: RepairAttempt) -> RepairAttemptDTO:
    latest_ver = repair.verifications[0] if repair.verifications else None
    return RepairAttemptDTO(
        id=repair.id,
        project_id=repair.project_id,
        monitoring_event_id=repair.monitoring_event_id,
        status=repair.status,
        generation_method=repair.generation_method,
        workspace_strategy=repair.workspace_strategy,
        workspace_path=repair.workspace_path,
        base_commit_or_snapshot=repair.base_commit_or_snapshot,
        probable_cause=repair.probable_cause,
        explanation=repair.explanation,
        affected_file=repair.affected_file,
        affected_line=repair.affected_line,
        original_code_context=repair.original_code_context,
        safety_warnings=repair.safety_warnings or [],
        patches=[
            RepairPatchDTO(
                id=p.id,
                file_path=p.file_path,
                original_snippet=p.original_snippet,
                proposed_snippet=p.proposed_snippet,
                unified_diff=p.unified_diff,
            )
            for p in repair.patches
        ],
        latest_verification=serialize_verification(latest_ver) if latest_ver else None,
        created_at=repair.created_at,
        updated_at=repair.updated_at,
    )


def ingest_monitoring_event(
    db: Session,
    req: MonitoringEventCreateRequest,
) -> MonitoringEvent:
    project = db.get(Project, req.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Referenced project_id not found.")

    latest_scan = db.scalar(
        select(ProjectScan)
        .where(ProjectScan.project_id == project.id, ProjectScan.status == "COMPLETED")
        .order_by(desc(ProjectScan.version))
        .limit(1)
    )
    components = (
        db.scalars(select(Component).where(Component.scan_id == latest_scan.id)).all()
        if latest_scan
        else []
    )

    inv = investigate_runtime_error(
        project_root=Path(project.root_path),
        error_type=req.error_type,
        message=req.message,
        stack_trace=req.stack_trace,
        explicit_file_path=req.file_path,
        explicit_line=req.line_number,
        components=components,
    )

    ev = MonitoringEvent(
        project_id=project.id,
        source=req.source,
        environment=req.environment,
        error_type=req.error_type,
        message=redact_secrets(req.message),
        stack_trace=redact_secrets(req.stack_trace),
        file_path=inv.matched_rel_file or req.file_path,
        line_number=inv.line_number or req.line_number,
        context_json=req.context,
        status="NEW",
        probable_cause=inv.probable_cause,
        matched_component_id=inv.matched_component.id if inv.matched_component else None,
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)

    record_audit_event(
        db,
        actor=req.source,
        action="MONITORING_EVENT_INGESTED",
        resource_type="monitoring_event",
        resource_id=ev.id,
        project_id=project.id,
        details={"error_type": ev.error_type, "file_path": ev.file_path},
    )
    return ev


def investigate_and_propose_repair(
    db: Session,
    *,
    event: MonitoringEvent,
    auto_verify: bool = True,
) -> RepairAttempt:
    project = db.get(Project, event.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Associated project not found.")

    latest_scan = db.scalar(
        select(ProjectScan)
        .where(ProjectScan.project_id == project.id, ProjectScan.status == "COMPLETED")
        .order_by(desc(ProjectScan.version))
        .limit(1)
    )
    components = (
        db.scalars(select(Component).where(Component.scan_id == latest_scan.id)).all()
        if latest_scan
        else []
    )

    inv = investigate_runtime_error(
        project_root=Path(project.root_path),
        error_type=event.error_type,
        message=event.message,
        stack_trace=event.stack_trace,
        explicit_file_path=event.file_path,
        explicit_line=event.line_number,
        components=components,
    )

    repair_id = str(uuid.uuid4())
    ws_info = create_isolated_workspace(Path(project.root_path), repair_id)

    try:
        proposal = generate_and_apply_repair_in_workspace(
            workspace_path=ws_info.workspace_path,
            affected_file=inv.matched_rel_file,
            error_type=event.error_type,
            message=event.message,
            line_number=inv.line_number,
        )
    except SecurityValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    warnings = list(ws_info.warnings) + list(proposal.safety_warnings)

    repair = RepairAttempt(
        id=repair_id,
        project_id=project.id,
        monitoring_event_id=event.id,
        status="PROPOSED",
        generation_method=proposal.generation_method,
        workspace_strategy=ws_info.strategy,
        workspace_path=str(ws_info.workspace_path),
        base_commit_or_snapshot=ws_info.base_commit_or_snapshot,
        probable_cause=inv.probable_cause,
        explanation=proposal.explanation,
        affected_file=inv.matched_rel_file or (event.file_path or "(unmapped)"),
        affected_line=inv.line_number,
        original_code_context=inv.source_context,
        safety_warnings=warnings,
    )
    db.add(repair)
    db.flush()

    for p in proposal.patches:
        db.add(
            RepairPatch(
                repair_id=repair.id,
                file_path=p.file_path,
                original_snippet=p.original_snippet,
                proposed_snippet=p.proposed_snippet,
                unified_diff=p.unified_diff,
            )
        )

    event.status = (
        "REPAIR_PROPOSED"
        if proposal.patches
        else "MANUAL_REQUIRED"
    )
    event.probable_cause = inv.probable_cause
    db.commit()
    db.refresh(repair)

    record_audit_event(
        db,
        actor="impactguard-repair-engine",
        action="REPAIR_PROPOSED",
        resource_type="repair_attempt",
        resource_id=repair.id,
        project_id=project.id,
        details={
            "generation_method": repair.generation_method,
            "workspace_strategy": repair.workspace_strategy,
            "patch_count": len(proposal.patches),
        },
    )

    if auto_verify and proposal.patches:
        verify_repair(db, repair=repair)
        db.refresh(repair)

    return repair


def verify_repair(
    db: Session,
    *,
    repair: RepairAttempt,
    custom_test_command: Optional[str] = None,
    run_build: bool = False,
    run_typecheck: bool = False,
) -> VerificationRun:
    ver = VerificationRun(repair_id=repair.id, status="RUNNING")
    db.add(ver)
    db.commit()
    db.refresh(ver)

    try:
        outcome = run_verification_suite(
            workspace_path=Path(repair.workspace_path),
            custom_test_command=custom_test_command,
            run_build=run_build,
            run_typecheck=run_typecheck,
        )
    except SecurityValidationError as exc:
        ver.status = "FAILED"
        ver.unresolved_issues = [str(exc)]
        ver.completed_at = _utcnow()
        repair.status = "VERIFICATION_FAILED"
        db.commit()
        raise HTTPException(status_code=400, detail=str(exc))

    ver.status = outcome.status
    ver.commands_run = outcome.commands_run
    ver.tests_passed = outcome.tests_passed
    ver.tests_failed = outcome.tests_failed
    ver.tests_not_run = outcome.tests_not_run
    ver.build_status = outcome.build_status
    ver.typecheck_status = outcome.typecheck_status
    ver.logs = outcome.logs
    ver.unresolved_issues = outcome.unresolved_issues
    ver.completed_at = _utcnow()

    if repair.status not in {"APPROVED", "REJECTED", "APPLIED"}:
        if outcome.status == "PASSED":
            repair.status = "VERIFIED"
        elif outcome.status == "FAILED":
            repair.status = "VERIFICATION_FAILED"
        else:
            repair.status = "PROPOSED"

    db.commit()
    db.refresh(ver)

    record_audit_event(
        db,
        actor="impactguard-verification",
        action="REPAIR_VERIFIED",
        resource_type="verification_run",
        resource_id=ver.id,
        project_id=repair.project_id,
        details={"repair_id": repair.id, "status": ver.status},
    )
    return ver
