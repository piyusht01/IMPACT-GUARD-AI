"""Pre-change impact analyzer combining NetworkX reverse traversal and evidence rules."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Sequence

from app.dependency_engine.graph import DependencyGraphEngine, weakest_confidence
from app.models.entities import Component, DependencyEdge


@dataclass
class ComputedFinding:
    affected_component_id: Optional[str]
    affected_name: str
    affected_file: str
    start_line: int
    end_line: int
    dependency_depth: int
    dependency_path: List[str]
    reason: str
    potential_consequences: str
    confidence: str
    severity: str
    evidence_source: str


@dataclass
class ComputedImpactReport:
    target_component_name: str
    target_file_path: str
    overall_severity: str
    overall_confidence: str
    direct_impact_count: int
    indirect_impact_count: int
    recommended_tests: List[str]
    uncertainties_and_limitations: List[str]
    findings: List[ComputedFinding] = field(default_factory=list)
    subgraph_nodes: List[Component] = field(default_factory=list)
    subgraph_edges: List[DependencyEdge] = field(default_factory=list)
    primary_target_id: str = ""


_SEVERITY_RANK = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}

_HIGH_RISK_CATEGORIES = {
    "API_CONTRACT_CHANGE",
    "DATABASE_SCHEMA_CHANGE",
    "AUTH_CHANGE",
    "COMPONENT_REMOVAL",
}


def _compute_severity(
    category: str,
    depth: int,
    affected_type: str,
) -> str:
    if category in _HIGH_RISK_CATEGORIES and depth == 1:
        return "CRITICAL" if affected_type in {"API_ROUTE", "REACT_COMPONENT", "DB_MODEL"} else "HIGH"
    if category in _HIGH_RISK_CATEGORIES and depth == 2:
        return "HIGH"
    if category == "FUNCTION_SIGNATURE_CHANGE" and depth == 1:
        return "HIGH"
    if depth <= 2:
        return "MEDIUM"
    return "LOW"


def _consequence_for_category(category: str, comp: Component, depth: int) -> str:
    scope = "Direct" if depth == 1 else f"Indirect (level {depth})"
    if category == "API_CONTRACT_CHANGE":
        return (
            f"{scope} consumer '{comp.name}' ({comp.component_type}) may receive altered payload keys, "
            "status codes, or types, risking runtime deserialization or UI rendering errors."
        )
    if category == "DATABASE_SCHEMA_CHANGE":
        return (
            f"{scope} dependent '{comp.name}' interacts with data structures that may fail queries, "
            "ORM mapping, or validation if column/field assumptions shift."
        )
    if category == "FUNCTION_SIGNATURE_CHANGE":
        return (
            f"{scope} caller '{comp.name}' may raise TypeError/Argument mismatch or silently "
            "pass incompatible arguments."
        )
    if category == "COMPONENT_REMOVAL":
        return (
            f"{scope} dependent '{comp.name}' references the removed target and could fail import/build or runtime lookup."
        )
    if category == "AUTH_CHANGE":
        return (
            f"{scope} component '{comp.name}' relies on authentication or permission flows that may reject valid requests or expose endpoints."
        )
    return (
        f"{scope} dependent '{comp.name}' connects to the modified component and should be regression-tested."
    )


def analyze_change_impact(
    *,
    components: Sequence[Component],
    edges: Sequence[DependencyEdge],
    target_component_id: Optional[str],
    target_file_path: Optional[str],
    category: str,
    description: str,
    project_root: Path,
) -> ComputedImpactReport:
    """Compute direct/indirect downstream impacts, confidence levels, and test recommendations."""
    engine = DependencyGraphEngine(components, edges)

    seed_components: List[Component] = []
    if target_component_id and target_component_id in engine.components_by_id:
        primary = engine.components_by_id[target_component_id]
        seed_components.append(primary)
        # Also include module node of the same file if targeting a symbol inside it,
        # or symbols inside the file if targeting a module, so file-level imports propagate cleanly.
        for c in components:
            if c.file_path == primary.file_path and c.id != primary.id:
                if primary.component_type == "MODULE" or c.component_type == "MODULE":
                    seed_components.append(c)
    elif target_file_path:
        norm_target = target_file_path.replace("\\", "/").lstrip("./")
        seed_components = [
            c for c in components if c.file_path.replace("\\", "/") == norm_target
        ]

    if not seed_components:
        raise ValueError(
            "Target component or file was not found in the latest project scan."
        )

    primary_target = seed_components[0]
    hits = engine.reverse_impact_traversal([c.id for c in seed_components])

    findings: List[ComputedFinding] = []
    seen_affected_files_and_names = set()
    for hit in hits:
        comp = hit.component
        if comp.file_path == primary_target.file_path and comp.component_type == "MODULE":
            continue
        key = (comp.qualified_name, comp.file_path)
        if key in seen_affected_files_and_names:
            continue
        seen_affected_files_and_names.add(key)

        sev = _compute_severity(category, hit.depth, comp.component_type)
        findings.append(
            ComputedFinding(
                affected_component_id=comp.id,
                affected_name=comp.qualified_name,
                affected_file=comp.file_path,
                start_line=comp.start_line,
                end_line=comp.end_line,
                dependency_depth=hit.depth,
                dependency_path=hit.path_names,
                reason=" -> ".join(hit.edge_reasons),
                potential_consequences=_consequence_for_category(category, comp, hit.depth),
                confidence=hit.weakest_confidence,
                severity=sev,
                evidence_source=hit.evidence_source,
            )
        )

    findings.sort(key=lambda f: (f.dependency_depth, -_SEVERITY_RANK.get(f.severity, 0)))

    direct_count = sum(1 for f in findings if f.dependency_depth == 1)
    indirect_count = sum(1 for f in findings if f.dependency_depth > 1)

    if findings:
        overall_sev = max(
            (f.severity for f in findings),
            key=lambda s: _SEVERITY_RANK.get(s, 0),
        )
        overall_conf = weakest_confidence([f.confidence for f in findings])
    else:
        overall_sev = "LOW"
        overall_conf = "CONFIRMED"

    # Recommend real test files present in project root
    recommended_tests: List[str] = []
    if project_root.exists():
        for test_file in sorted(project_root.rglob("*test*")):
            if not test_file.is_file():
                continue
            rel = test_file.relative_to(project_root).as_posix()
            if any(part in rel for part in ("node_modules", ".venv", ".git", "dist")):
                continue
            if rel.endswith((".py", ".ts", ".tsx", ".js", ".jsx")):
                if rel.endswith(".py"):
                    recommended_tests.append(f"pytest {rel}")
                else:
                    recommended_tests.append(f"vitest run {rel}")
            if len(recommended_tests) >= 8:
                break

    if not recommended_tests:
        recommended_tests.append(
            "No automated test files were detected in this repository; add unit and contract tests covering the target component before merging."
        )

    uncertainties: List[str] = [
        "Static AST analysis does not capture dynamic runtime dispatch, reflection, or unparsed string-built URLs.",
        "Impact severity reflects architectural risk, separate from evidence confidence; predicted impacts are not confirmed runtime failures.",
    ]
    inferred_count = sum(1 for f in findings if f.confidence == "INFERRED")
    unknown_count = sum(1 for f in findings if f.confidence == "UNKNOWN")
    if inferred_count:
        uncertainties.append(
            f"{inferred_count} finding(s) rely on INFERRED call or template-URL relationships and should be verified manually or via tests."
        )
    if unknown_count:
        uncertainties.append(
            f"{unknown_count} dependency link(s) are marked UNKNOWN due to incomplete resolution."
        )
    if any(c.is_stale for c in components):
        uncertainties.append(
            "One or more project files changed since the last scan; re-scan the project for up-to-date line ranges."
        )

    subgraph_ids = [c.id for c in seed_components] + [
        f.affected_component_id for f in findings if f.affected_component_id
    ]
    sub_nodes, sub_edges = engine.extract_subgraph(subgraph_ids)

    return ComputedImpactReport(
        target_component_name=primary_target.qualified_name,
        target_file_path=primary_target.file_path,
        overall_severity=overall_sev,
        overall_confidence=overall_conf,
        direct_impact_count=direct_count,
        indirect_impact_count=indirect_count,
        recommended_tests=recommended_tests,
        uncertainties_and_limitations=uncertainties,
        findings=findings,
        subgraph_nodes=sub_nodes,
        subgraph_edges=sub_edges,
        primary_target_id=primary_target.id,
    )
