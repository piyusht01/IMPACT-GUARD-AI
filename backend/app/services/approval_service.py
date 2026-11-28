"""Human approval, rejection, and safe local repair-branch application service."""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.security import run_safe_command, validate_relative_patch_path
from app.models.entities import ApprovalRecord, MonitoringEvent, Project, RepairAttempt
from app.repair_engine.workspace import cleanup_isolated_workspace, is_git_repository_root
from app.schemas.api import ApprovalActionRequest
from app.services.audit_service import record_audit_event


def process_repair_decision(
    db: Session,
    *,
    repair: RepairAttempt,
    project: Project,
    req: ApprovalActionRequest,
) -> Tuple[ApprovalRecord, RepairAttempt]:
    """Process human approval or rejection with strict confirmation and never auto-merging main."""
    if req.decision == "REJECT":
        repair.status = "REJECTED"
        event = db.get(MonitoringEvent, repair.monitoring_event_id)
        if event and event.status != "RESOLVED":
            event.status = "MANUAL_REQUIRED"

        cleanup_isolated_workspace(
            Path(project.root_path),
            Path(repair.workspace_path),
            repair.workspace_strategy,
        )

        record = ApprovalRecord(
            repair_id=repair.id,
            project_id=project.id,
            reviewer=req.reviewer,
            decision="REJECT",
            comment=req.comment,
            target_branch=None,
            intended_action="DISCARD_REPAIR",
            operation_status="COMPLETED",
            operation_detail="Repair rejected and isolated workspace discarded; original project files remain untouched.",
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        db.refresh(repair)

        record_audit_event(
            db,
            actor=req.reviewer,
            action="REPAIR_REJECTED",
            resource_type="repair_attempt",
            resource_id=repair.id,
            project_id=project.id,
            details={"comment": req.comment or ""},
        )
        return record, repair

    # APPROVE flow
    if not req.confirmed:
        raise HTTPException(
            status_code=400,
            detail="Explicit human confirmation (`confirmed=true`) is required before approving a repair.",
        )

    latest_ver = repair.verifications[0] if repair.verifications else None
    if latest_ver is None or latest_ver.status not in {"PASSED", "PARTIALLY_VERIFIED"}:
        raise HTTPException(
            status_code=400,
            detail="Cannot approve a repair whose verification has failed or has not been run.",
        )

    if not repair.patches:
        raise HTTPException(
            status_code=400,
            detail="This repair attempt contains no automated patch to approve.",
        )

    intended_action = req.intended_action or "RECORD_APPROVAL_ONLY"
    op_status = "COMPLETED"
    op_detail = "Human approval recorded. No repository files were modified."
    target_branch = req.target_branch

    if intended_action == "APPLY_TO_REPAIR_BRANCH":
        project_root = Path(project.root_path)
        if not is_git_repository_root(project_root):
            record = ApprovalRecord(
                repair_id=repair.id,
                project_id=project.id,
                reviewer=req.reviewer,
                decision="APPROVE",
                comment=req.comment,
                target_branch=target_branch,
                intended_action=intended_action,
                operation_status="FAILED",
                operation_detail="Project is not a standalone Git repository; cannot create a repair branch.",
            )
            db.add(record)
            db.commit()
            raise HTTPException(
                status_code=400,
                detail="Project is not a standalone Git repository; cannot apply to a Git branch.",
            )

        safe_branch = target_branch or f"impactguard/repair-{repair.id[:8]}"
        if safe_branch in {"main", "master", "production", "prod"}:
            raise HTTPException(
                status_code=400,
                detail="Direct application to protected branches (main/master/production) is prohibited. Choose a dedicated repair branch.",
            )

        ws_path = Path(repair.workspace_path)
        if not ws_path.exists():
            raise HTTPException(
                status_code=400,
                detail="Isolated repair workspace no longer exists on disk.",
            )

        # Commit inside isolated worktree onto a new local branch ONLY — never merges into main or pushes!
        try:
            for patch in repair.patches:
                validate_relative_patch_path(ws_path, patch.file_path)

            checkout = run_safe_command(
                ["git", "checkout", "-B", safe_branch],
                cwd=ws_path,
                timeout_seconds=15,
            )
            if checkout.returncode != 0:
                raise RuntimeError(checkout.stderr or checkout.stdout)

            add_res = run_safe_command(
                ["git", "add", *[p.file_path for p in repair.patches]],
                cwd=ws_path,
                timeout_seconds=15,
            )
            if add_res.returncode != 0:
                raise RuntimeError(add_res.stderr or add_res.stdout)

            commit_res = run_safe_command(
                [
                    "git",
                    "-c",
                    "user.name=ImpactGuard AI",
                    "-c",
                    "user.email=impactguard@local",
                    "commit",
                    "-m",
                    f"fix: verified repair {repair.id[:8]} (approved by {req.reviewer})",
                ],
                cwd=ws_path,
                timeout_seconds=15,
            )
            if commit_res.returncode != 0:
                raise RuntimeError(commit_res.stderr or commit_res.stdout)

            repair.status = "APPLIED"
            target_branch = safe_branch
            op_detail = (
                f"Committed verified patch to local Git branch '{safe_branch}' inside the isolated worktree. "
                "Main branch and remote remain untouched pending manual pull request or merge."
            )
        except Exception as exc:
            record = ApprovalRecord(
                repair_id=repair.id,
                project_id=project.id,
                reviewer=req.reviewer,
                decision="APPROVE",
                comment=req.comment,
                target_branch=safe_branch,
                intended_action=intended_action,
                operation_status="FAILED",
                operation_detail=f"Git branch operation failed: {exc}",
            )
            db.add(record)
            db.commit()
            raise HTTPException(status_code=500, detail=f"Repository action failed: {exc}")
    else:
        repair.status = "APPROVED"

    event = db.get(MonitoringEvent, repair.monitoring_event_id)
    if event:
        event.status = "RESOLVED"

    record = ApprovalRecord(
        repair_id=repair.id,
        project_id=project.id,
        reviewer=req.reviewer,
        decision="APPROVE",
        comment=req.comment,
        target_branch=target_branch,
        intended_action=intended_action,
        operation_status=op_status,
        operation_detail=op_detail,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    db.refresh(repair)

    record_audit_event(
        db,
        actor=req.reviewer,
        action="REPAIR_APPROVED",
        resource_type="repair_attempt",
        resource_id=repair.id,
        project_id=project.id,
        details={
            "intended_action": intended_action,
            "target_branch": target_branch,
            "operation_status": op_status,
        },
    )
    return record, repair
