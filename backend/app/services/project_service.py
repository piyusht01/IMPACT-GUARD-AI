"""Project registration, ZIP import, scanning, stale-file detection, and serialization."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import HTTPException, UploadFile
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.analyzers.scanner import scan_project_directory
from app.core.config import settings
from app.core.security import (
    SecurityValidationError,
    is_excluded_path,
    run_safe_command,
    validate_workspace_path,
)
from app.dependency_engine.graph import DependencyGraphEngine
from app.models.entities import (
    Component,
    DependencyEdge,
    Project,
    ProjectScan,
)
from app.repair_engine.workspace import get_default_branch, is_git_repository_root
from app.schemas.api import (
    ComponentDTO,
    DependencyEdgeDTO,
    DependencyGraphResponse,
    GraphStatsDTO,
    ProjectCreateRequest,
    ProjectDTO,
    ScanSummaryDTO,
)
from app.services.audit_service import record_audit_event


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def serialize_project(db: Session, project: Project) -> ProjectDTO:
    latest_scan = db.scalar(
        select(ProjectScan)
        .where(ProjectScan.project_id == project.id)
        .order_by(desc(ProjectScan.version))
        .limit(1)
    )
    return ProjectDTO(
        id=project.id,
        name=project.name,
        description=project.description,
        source_type=project.source_type,
        root_path=project.root_path,
        repo_url=project.repo_url,
        is_git_repo=project.is_git_repo,
        default_branch=project.default_branch,
        created_at=project.created_at,
        updated_at=project.updated_at,
        last_scan_id=latest_scan.id if latest_scan else None,
        last_scan_status=latest_scan.status if latest_scan else None,
        last_scan_at=latest_scan.completed_at if latest_scan else None,
        component_count=latest_scan.components_found if latest_scan else 0,
        edge_count=latest_scan.edges_found if latest_scan else 0,
    )


def serialize_scan(scan: ProjectScan) -> ScanSummaryDTO:
    return ScanSummaryDTO(
        id=scan.id,
        project_id=scan.project_id,
        version=scan.version,
        status=scan.status,
        files_scanned=scan.files_scanned,
        files_excluded=scan.files_excluded,
        components_found=scan.components_found,
        edges_found=scan.edges_found,
        cycles_detected=scan.cycles_detected,
        stale_files_count=scan.stale_files_count,
        detected_languages=scan.detected_languages or [],
        package_dependencies=scan.package_dependencies or {},
        excluded_patterns_applied=scan.excluded_patterns_applied or [],
        error_message=scan.error_message,
        started_at=scan.started_at,
        completed_at=scan.completed_at,
    )


def serialize_component(comp: Component) -> ComponentDTO:
    return ComponentDTO(
        id=comp.id,
        project_id=comp.project_id,
        scan_id=comp.scan_id,
        name=comp.name,
        qualified_name=comp.qualified_name,
        component_type=comp.component_type,
        language=comp.language,
        file_path=comp.file_path,
        start_line=comp.start_line,
        end_line=comp.end_line,
        start_col=comp.start_col,
        end_col=comp.end_col,
        signature=comp.signature,
        metadata_json=comp.metadata_json or {},
        is_stale=comp.is_stale,
        evidence_source=comp.evidence_source,
        confidence=comp.confidence,  # type: ignore[arg-type]
    )


def serialize_edge(
    edge: DependencyEdge, comp_map: Dict[str, Component]
) -> DependencyEdgeDTO:
    src = comp_map[edge.source_id]
    tgt = comp_map[edge.target_id]
    return DependencyEdgeDTO(
        id=edge.id,
        source_id=edge.source_id,
        source_name=src.qualified_name,
        source_file=src.file_path,
        target_id=edge.target_id,
        target_name=tgt.qualified_name,
        target_file=tgt.file_path,
        relationship_type=edge.relationship_type,
        evidence_source=edge.evidence_source,
        confidence=edge.confidence,  # type: ignore[arg-type]
        last_verified_at=edge.last_verified_at,
    )


def register_project(
    db: Session,
    req: ProjectCreateRequest,
    actor: str = "local-user",
) -> Project:
    """Validate workspace root and create or return existing project record."""
    try:
        resolved = validate_workspace_path(req.root_path)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    norm_path = str(resolved)
    existing = db.scalar(select(Project).where(Project.root_path == norm_path))
    if existing:
        existing.name = req.name
        if req.description is not None:
            existing.description = req.description
        existing.source_type = req.source_type
        existing.is_git_repo = is_git_repository_root(resolved)
        existing.default_branch = get_default_branch(resolved)
        db.commit()
        db.refresh(existing)
        return existing

    project = Project(
        name=req.name,
        description=req.description,
        source_type=req.source_type,
        root_path=norm_path,
        repo_url=req.repo_url,
        is_git_repo=is_git_repository_root(resolved),
        default_branch=get_default_branch(resolved),
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    record_audit_event(
        db,
        actor=actor,
        action="PROJECT_CONNECTED",
        resource_type="project",
        resource_id=project.id,
        project_id=project.id,
        details={"source_type": project.source_type, "is_git_repo": project.is_git_repo},
    )
    return project


def connect_github_repository(
    db: Session,
    *,
    repo_url: str,
    name: Optional[str] = None,
    description: Optional[str] = None,
) -> Project:
    """Safely shallow-clone a GitHub HTTPS repository into uploads root and register it."""
    cleaned = repo_url.strip()
    if not re.match(r"^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:\.git)?/?$", cleaned):
        raise HTTPException(
            status_code=400,
            detail="Only valid public https://github.com/<owner>/<repo> URLs are supported for direct clone.",
        )

    repo_slug = cleaned.rstrip("/").split("/")[-1].removesuffix(".git")
    proj_name = name.strip() if name and name.strip() else repo_slug
    settings.UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    dest_dir = (settings.UPLOAD_ROOT / f"gh-{repo_slug}-{uuid.uuid4().hex[:8]}").resolve()

    try:
        proc = run_safe_command(
            ["git", "clone", "--depth", "1", cleaned, str(dest_dir)],
            cwd=settings.UPLOAD_ROOT,
            timeout_seconds=60,
        )
        if proc.returncode != 0:
            shutil.rmtree(dest_dir, ignore_errors=True)
            raise HTTPException(
                status_code=400,
                detail=f"Git clone failed: {proc.stderr.strip() or proc.stdout.strip()}",
            )
    except HTTPException:
        raise
    except Exception as exc:
        shutil.rmtree(dest_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail=f"Unable to clone repository: {exc}")

    return register_project(
        db,
        ProjectCreateRequest(
            name=proj_name,
            description=description or f"Cloned from {cleaned}",
            source_type="GITHUB_REPO",
            root_path=str(dest_dir),
            repo_url=cleaned,
        ),
    )


async def import_zip_project(
    db: Session,
    *,
    file: UploadFile,
    project_name: Optional[str] = None,
) -> Project:
    """Safely extract a project ZIP archive (preventing Zip Slip & sensitive file extraction)."""
    if not file.filename or not file.filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Please upload a valid .zip archive.")

    raw_bytes = await file.read()
    if len(raw_bytes) > 25 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="ZIP archive exceeds 25 MB limit.")

    settings.UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    extract_dir = (settings.UPLOAD_ROOT / f"zip-{uuid.uuid4().hex[:10]}").resolve()
    extract_dir.mkdir(parents=True, exist_ok=True)
    tmp_zip = extract_dir.parent / f"{extract_dir.name}.zip"

    try:
        tmp_zip.write_bytes(raw_bytes)
        with zipfile.ZipFile(tmp_zip, "r") as zf:
            total_uncompressed = 0
            for info in zf.infolist():
                if info.is_dir():
                    continue
                total_uncompressed += info.file_size
                if total_uncompressed > 50 * 1024 * 1024:
                    raise HTTPException(
                        status_code=400,
                        detail="Uncompressed ZIP content exceeds 50 MB limit.",
                    )
                norm_member = info.filename.replace("\\", "/").lstrip("/")
                rel = Path(norm_member)
                if ".." in rel.parts or norm_member.startswith("/") or re.match(r"^[A-Za-z]:", norm_member):
                    raise HTTPException(
                        status_code=400,
                        detail=f"Blocked unsafe ZIP entry path: {info.filename}",
                    )
                if is_excluded_path(rel):
                    continue
                target_file = (extract_dir / rel).resolve()
                if extract_dir not in target_file.parents:
                    raise HTTPException(status_code=400, detail="Zip Slip path rejected.")
                target_file.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info, "r") as src_f, open(target_file, "wb") as dst_f:
                    shutil.copyfileobj(src_f, dst_f)
    except zipfile.BadZipFile:
        shutil.rmtree(extract_dir, ignore_errors=True)
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid ZIP archive.")
    except HTTPException:
        shutil.rmtree(extract_dir, ignore_errors=True)
        raise
    finally:
        if tmp_zip.exists():
            tmp_zip.unlink(missing_ok=True)

    # If the zip contains a single top-level folder, unwrap to that folder
    entries = list(extract_dir.iterdir())
    actual_root = entries[0] if len(entries) == 1 and entries[0].is_dir() else extract_dir
    derived_name = (
        project_name.strip()
        if project_name and project_name.strip()
        else Path(file.filename).stem
    )
    return register_project(
        db,
        ProjectCreateRequest(
            name=derived_name,
            description=f"Imported from ZIP archive ({file.filename})",
            source_type="ZIP_UPLOAD",
            root_path=str(actual_root),
        ),
    )


def run_project_scan(db: Session, project: Project, actor: str = "local-user") -> ProjectScan:
    """Execute AST + dependency scan on project.root_path and persist snapshot."""
    try:
        root = validate_workspace_path(project.root_path)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    prev_scan = db.scalar(
        select(ProjectScan)
        .where(ProjectScan.project_id == project.id)
        .order_by(desc(ProjectScan.version))
        .limit(1)
    )
    next_version = (prev_scan.version + 1) if prev_scan else 1

    scan = ProjectScan(
        project_id=project.id,
        version=next_version,
        status="RUNNING",
    )
    db.add(scan)
    db.commit()
    db.refresh(scan)

    try:
        output = scan_project_directory(root)

        comp_by_qname: Dict[str, Component] = {}
        db_components: List[Component] = []
        for sym in output.symbols:
            comp = Component(
                project_id=project.id,
                scan_id=scan.id,
                name=sym.name,
                qualified_name=sym.qualified_name,
                component_type=sym.component_type,
                language=sym.language,
                file_path=sym.file_path,
                start_line=sym.start_line,
                end_line=sym.end_line,
                start_col=sym.start_col,
                end_col=sym.end_col,
                signature=sym.signature,
                metadata_json=sym.metadata,
                is_stale=False,
                evidence_source=sym.evidence_source,
                confidence=sym.confidence,
            )
            db.add(comp)
            comp_by_qname[sym.qualified_name] = comp
            db_components.append(comp)

        db.flush()

        db_edges: List[DependencyEdge] = []
        for edge in output.edges:
            src_comp = comp_by_qname.get(edge.source_qualified_name)
            tgt_comp = comp_by_qname.get(edge.target_qualified_name)
            if not src_comp or not tgt_comp:
                continue
            db_edge = DependencyEdge(
                project_id=project.id,
                scan_id=scan.id,
                source_id=src_comp.id,
                target_id=tgt_comp.id,
                relationship_type=edge.relationship_type,
                evidence_source=edge.evidence_source,
                confidence=edge.confidence,
            )
            db.add(db_edge)
            db_edges.append(db_edge)

        db.flush()

        graph_engine = DependencyGraphEngine(db_components, db_edges)
        cycles = graph_engine.detect_cycles()

        scan.status = "COMPLETED"
        scan.files_scanned = output.files_scanned
        scan.files_excluded = output.files_excluded
        scan.components_found = len(db_components)
        scan.edges_found = len(db_edges)
        scan.cycles_detected = len(cycles)
        scan.stale_files_count = 0
        scan.detected_languages = output.detected_languages
        scan.package_dependencies = output.package_dependencies
        scan.file_hashes = output.file_hashes
        scan.excluded_patterns_applied = output.excluded_patterns_applied
        scan.completed_at = _utcnow()

        project.is_git_repo = is_git_repository_root(root)
        project.default_branch = get_default_branch(root)
        project.updated_at = _utcnow()

        db.commit()
        db.refresh(scan)

        record_audit_event(
            db,
            actor=actor,
            action="PROJECT_SCANNED",
            resource_type="project_scan",
            resource_id=scan.id,
            project_id=project.id,
            details={
                "version": scan.version,
                "files_scanned": scan.files_scanned,
                "components_found": scan.components_found,
                "edges_found": scan.edges_found,
            },
        )
        return scan
    except Exception as exc:
        scan.status = "FAILED"
        scan.error_message = str(exc)
        scan.completed_at = _utcnow()
        db.commit()
        db.refresh(scan)
        raise HTTPException(status_code=500, detail=f"Project scan failed: {exc}")


def refresh_stale_flags(db: Session, project: Project, scan: ProjectScan) -> int:
    """Compare current file hashes on disk against scan snapshot and mark stale components."""
    root = Path(project.root_path)
    if not root.exists():
        return 0
    stale_files = set()
    for rel_path, expected_hash in (scan.file_hashes or {}).items():
        full = root / rel_path
        if not full.is_file():
            stale_files.add(rel_path)
            continue
        try:
            current_hash = hashlib.sha256(full.read_bytes()).hexdigest()
            if current_hash != expected_hash:
                stale_files.add(rel_path)
        except OSError:
            stale_files.add(rel_path)

    if stale_files:
        comps = db.scalars(
            select(Component).where(Component.scan_id == scan.id)
        ).all()
        for c in comps:
            c.is_stale = c.file_path in stale_files
        scan.stale_files_count = len(stale_files)
        db.commit()
    return len(stale_files)


def build_dependency_graph_response(
    db: Session, project: Project
) -> DependencyGraphResponse:
    """Return latest scan's NetworkX dependency graph with cycles & confidence stats."""
    latest_scan = db.scalar(
        select(ProjectScan)
        .where(ProjectScan.project_id == project.id, ProjectScan.status == "COMPLETED")
        .order_by(desc(ProjectScan.version))
        .limit(1)
    )
    if not latest_scan:
        return DependencyGraphResponse(
            project_id=project.id,
            scan_id=None,
            nodes=[],
            edges=[],
            cycles=[],
            disconnected_component_ids=[],
            stats=GraphStatsDTO(
                total_nodes=0,
                total_edges=0,
                confirmed_edges=0,
                inferred_edges=0,
                unknown_edges=0,
                cycles_count=0,
            ),
        )

    refresh_stale_flags(db, project, latest_scan)
    components = db.scalars(
        select(Component).where(Component.scan_id == latest_scan.id)
    ).all()
    edges = db.scalars(
        select(DependencyEdge).where(DependencyEdge.scan_id == latest_scan.id)
    ).all()
    comp_map = {c.id: c for c in components}

    graph_engine = DependencyGraphEngine(components, edges)
    cycles = graph_engine.detect_cycles()
    disconnected = graph_engine.disconnected_component_ids()

    confirmed = sum(1 for e in edges if e.confidence == "CONFIRMED")
    inferred = sum(1 for e in edges if e.confidence == "INFERRED")
    unknown = sum(1 for e in edges if e.confidence == "UNKNOWN")

    return DependencyGraphResponse(
        project_id=project.id,
        scan_id=latest_scan.id,
        nodes=[serialize_component(c) for c in components],
        edges=[
            serialize_edge(e, comp_map)
            for e in edges
            if e.source_id in comp_map and e.target_id in comp_map
        ],
        cycles=cycles,
        disconnected_component_ids=disconnected,
        stats=GraphStatsDTO(
            total_nodes=len(components),
            total_edges=len(edges),
            confirmed_edges=confirmed,
            inferred_edges=inferred,
            unknown_edges=unknown,
            cycles_count=len(cycles),
        ),
    )
