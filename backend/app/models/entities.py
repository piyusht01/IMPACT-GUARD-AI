"""Relational SQLAlchemy ORM models for ImpactGuard AI."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class WorkspaceIdentity(Base):
    __tablename__ = "workspace_identities"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    display_name: Mapped[str] = mapped_column(String(120), default="Local Engineer")
    client_type: Mapped[str] = mapped_column(String(40), default="WEB_UI")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    root_path: Mapped[str] = mapped_column(String(1024), nullable=False, unique=True)
    repo_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    is_git_repo: Mapped[bool] = mapped_column(Boolean, default=False)
    default_branch: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    scans: Mapped[List["ProjectScan"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    components: Mapped[List["Component"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    edges: Mapped[List["DependencyEdge"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    analysis_reports: Mapped[List["AnalysisReport"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    monitoring_events: Mapped[List["MonitoringEvent"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    repairs: Mapped[List["RepairAttempt"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )


class ProjectScan(Base):
    __tablename__ = "project_scans"
    __table_args__ = (
        Index("ix_project_scans_project_version", "project_id", "version"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")
    files_scanned: Mapped[int] = mapped_column(Integer, default=0)
    files_excluded: Mapped[int] = mapped_column(Integer, default=0)
    components_found: Mapped[int] = mapped_column(Integer, default=0)
    edges_found: Mapped[int] = mapped_column(Integer, default=0)
    cycles_detected: Mapped[int] = mapped_column(Integer, default=0)
    stale_files_count: Mapped[int] = mapped_column(Integer, default=0)
    detected_languages: Mapped[List[str]] = mapped_column(JSON, default=list)
    package_dependencies: Mapped[Dict[str, List[str]]] = mapped_column(
        JSON, default=dict
    )
    file_hashes: Mapped[Dict[str, str]] = mapped_column(JSON, default=dict)
    excluded_patterns_applied: Mapped[List[str]] = mapped_column(JSON, default=list)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    project: Mapped["Project"] = relationship(back_populates="scans")


class Component(Base):
    __tablename__ = "components"
    __table_args__ = (
        Index("ix_components_project_scan", "project_id", "scan_id"),
        Index("ix_components_project_qname", "project_id", "qualified_name"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("project_scans.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    qualified_name: Mapped[str] = mapped_column(String(512), nullable=False)
    component_type: Mapped[str] = mapped_column(String(64), nullable=False)
    language: Mapped[str] = mapped_column(String(32), nullable=False)
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    start_line: Mapped[int] = mapped_column(Integer, default=1)
    end_line: Mapped[int] = mapped_column(Integer, default=1)
    start_col: Mapped[int] = mapped_column(Integer, default=0)
    end_col: Mapped[int] = mapped_column(Integer, default=0)
    signature: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    is_stale: Mapped[bool] = mapped_column(Boolean, default=False)
    evidence_source: Mapped[str] = mapped_column(String(256), nullable=False)
    confidence: Mapped[str] = mapped_column(String(24), nullable=False, default="CONFIRMED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    project: Mapped["Project"] = relationship(back_populates="components")


class DependencyEdge(Base):
    __tablename__ = "dependency_edges"
    __table_args__ = (
        Index("ix_edges_project_scan", "project_id", "scan_id"),
        Index("ix_edges_source_target", "source_id", "target_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("project_scans.id", ondelete="CASCADE"), nullable=False
    )
    source_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("components.id", ondelete="CASCADE"), nullable=False
    )
    target_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("components.id", ondelete="CASCADE"), nullable=False
    )
    relationship_type: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_source: Mapped[str] = mapped_column(String(512), nullable=False)
    confidence: Mapped[str] = mapped_column(String(24), nullable=False, default="CONFIRMED")
    last_verified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow
    )

    project: Mapped["Project"] = relationship(back_populates="edges")


class ChangeProposal(Base):
    __tablename__ = "change_proposals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_component_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("components.id", ondelete="SET NULL"), nullable=True
    )
    target_file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_snippet: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class AnalysisReport(Base):
    __tablename__ = "analysis_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scan_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("project_scans.id", ondelete="CASCADE"), nullable=False
    )
    proposal_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("change_proposals.id", ondelete="CASCADE"), nullable=False
    )
    target_component_name: Mapped[str] = mapped_column(String(256), nullable=False)
    target_file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    overall_severity: Mapped[str] = mapped_column(String(24), nullable=False)
    overall_confidence: Mapped[str] = mapped_column(String(24), nullable=False)
    direct_impact_count: Mapped[int] = mapped_column(Integer, default=0)
    indirect_impact_count: Mapped[int] = mapped_column(Integer, default=0)
    recommended_tests: Mapped[List[str]] = mapped_column(JSON, default=list)
    uncertainties_and_limitations: Mapped[List[str]] = mapped_column(JSON, default=list)
    impact_graph_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    project: Mapped["Project"] = relationship(back_populates="analysis_reports")
    findings: Mapped[List["ImpactFinding"]] = relationship(
        back_populates="report", cascade="all, delete-orphan"
    )


class ImpactFinding(Base):
    __tablename__ = "impact_findings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    report_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("analysis_reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    affected_component_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    affected_name: Mapped[str] = mapped_column(String(256), nullable=False)
    affected_file: Mapped[str] = mapped_column(String(512), nullable=False)
    start_line: Mapped[int] = mapped_column(Integer, default=1)
    end_line: Mapped[int] = mapped_column(Integer, default=1)
    dependency_depth: Mapped[int] = mapped_column(Integer, default=1)
    dependency_path: Mapped[List[str]] = mapped_column(JSON, default=list)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    potential_consequences: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[str] = mapped_column(String(24), nullable=False)
    severity: Mapped[str] = mapped_column(String(24), nullable=False)
    evidence_source: Mapped[str] = mapped_column(String(512), nullable=False)

    report: Mapped["AnalysisReport"] = relationship(back_populates="findings")


class MonitoringEvent(Base):
    __tablename__ = "monitoring_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source: Mapped[str] = mapped_column(String(120), default="instrumented-app")
    environment: Mapped[str] = mapped_column(String(64), default="development")
    error_type: Mapped[str] = mapped_column(String(120), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    stack_trace: Mapped[str] = mapped_column(Text, nullable=False)
    file_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    line_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    context_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(32), default="NEW", index=True)
    probable_cause: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    matched_component_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    project: Mapped["Project"] = relationship(back_populates="monitoring_events")
    repairs: Mapped[List["RepairAttempt"]] = relationship(
        back_populates="monitoring_event", cascade="all, delete-orphan"
    )


class RepairAttempt(Base):
    __tablename__ = "repair_attempts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    monitoring_event_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("monitoring_events.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(32), default="PROPOSED", index=True)
    generation_method: Mapped[str] = mapped_column(
        String(40), default="DETERMINISTIC_RULE_ENGINE"
    )
    workspace_strategy: Mapped[str] = mapped_column(String(32), nullable=False)
    workspace_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    base_commit_or_snapshot: Mapped[str] = mapped_column(String(128), nullable=False)
    probable_cause: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    affected_file: Mapped[str] = mapped_column(String(512), nullable=False)
    affected_line: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    original_code_context: Mapped[str] = mapped_column(Text, default="")
    safety_warnings: Mapped[List[str]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    project: Mapped["Project"] = relationship(back_populates="repairs")
    monitoring_event: Mapped["MonitoringEvent"] = relationship(back_populates="repairs")
    patches: Mapped[List["RepairPatch"]] = relationship(
        back_populates="repair", cascade="all, delete-orphan"
    )
    verifications: Mapped[List["VerificationRun"]] = relationship(
        back_populates="repair", cascade="all, delete-orphan", order_by="VerificationRun.started_at.desc()"
    )
    approvals: Mapped[List["ApprovalRecord"]] = relationship(
        back_populates="repair", cascade="all, delete-orphan"
    )


class RepairPatch(Base):
    __tablename__ = "repair_patches"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    repair_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repair_attempts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    original_snippet: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_snippet: Mapped[str] = mapped_column(Text, nullable=False)
    unified_diff: Mapped[str] = mapped_column(Text, nullable=False)

    repair: Mapped["RepairAttempt"] = relationship(back_populates="patches")


class VerificationRun(Base):
    __tablename__ = "verification_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    repair_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repair_attempts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(32), default="NOT_RUN")
    commands_run: Mapped[List[str]] = mapped_column(JSON, default=list)
    tests_passed: Mapped[int] = mapped_column(Integer, default=0)
    tests_failed: Mapped[int] = mapped_column(Integer, default=0)
    tests_not_run: Mapped[int] = mapped_column(Integer, default=0)
    build_status: Mapped[str] = mapped_column(String(32), default="NOT_RUN")
    typecheck_status: Mapped[str] = mapped_column(String(32), default="NOT_RUN")
    logs: Mapped[str] = mapped_column(Text, default="")
    unresolved_issues: Mapped[List[str]] = mapped_column(JSON, default=list)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    completed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    repair: Mapped["RepairAttempt"] = relationship(back_populates="verifications")


class ApprovalRecord(Base):
    __tablename__ = "approval_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    repair_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("repair_attempts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reviewer: Mapped[str] = mapped_column(String(120), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    target_branch: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    intended_action: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    operation_status: Mapped[str] = mapped_column(String(32), nullable=False)
    operation_detail: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    repair: Mapped["RepairAttempt"] = relationship(back_populates="approvals")


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor: Mapped[str] = mapped_column(String(120), nullable=False)
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(64), nullable=False)
    details_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
