"""Workspace project scanner, package parser, and cross-file dependency resolver."""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from app.analyzers.js_ts_analyzer import analyze_js_ts_batch
from app.analyzers.python_analyzer import (
    ExtractedReference,
    ExtractedSymbol,
    FileAnalysisResult,
    analyze_python_file,
)
from app.core.config import settings
from app.core.security import is_excluded_path

SUPPORTED_PYTHON_EXTS = {".py"}
SUPPORTED_JS_TS_EXTS = {".js", ".jsx", ".ts", ".tsx"}


@dataclass
class ResolvedEdge:
    source_qualified_name: str
    target_qualified_name: str
    relationship_type: str
    evidence_source: str
    confidence: str


@dataclass
class ProjectScanOutput:
    files_scanned: int
    files_excluded: int
    detected_languages: List[str]
    package_dependencies: Dict[str, List[str]]
    file_hashes: Dict[str, str]
    symbols: List[ExtractedSymbol] = field(default_factory=list)
    edges: List[ResolvedEdge] = field(default_factory=list)
    excluded_patterns_applied: List[str] = field(default_factory=list)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()


def _parse_package_dependencies(root: Path, rel_paths: Set[str]) -> Dict[str, List[str]]:
    deps: Dict[str, List[str]] = {}
    for rel in sorted(rel_paths):
        name = Path(rel).name
        full = root / rel
        if name == "package.json":
            try:
                data = json.loads(full.read_text(encoding="utf-8", errors="replace"))
                pkg_list = list(data.get("dependencies", {}).keys()) + list(
                    data.get("devDependencies", {}).keys()
                )
                if pkg_list:
                    deps[rel] = sorted(set(pkg_list))
            except Exception:
                pass
        elif name == "requirements.txt":
            try:
                reqs = []
                for line in full.read_text(encoding="utf-8", errors="replace").splitlines():
                    stripped = line.strip()
                    if not stripped or stripped.startswith("#"):
                        continue
                    pkg = re.split(r"[=<>!~\[]", stripped, maxsplit=1)[0].strip()
                    if pkg:
                        reqs.append(pkg)
                if reqs:
                    deps[rel] = sorted(set(reqs))
            except Exception:
                pass
    return deps


def _normalize_route_pattern(route: str) -> str:
    cleaned = route.split("?", 1)[0].strip()
    cleaned = re.sub(r"\{[^}]+\}", "{param}", cleaned)
    return cleaned.rstrip("/") or "/"


def _resolve_js_relative_import(source_file: str, import_spec: str) -> Optional[str]:
    if not import_spec.startswith("."):
        return None
    base_dir = Path(source_file).parent
    joined = os.path.normpath((base_dir / import_spec).as_posix()).replace("\\", "/")
    return re.sub(r"\.(tsx?|jsx?)$", "", joined, flags=re.IGNORECASE)


def scan_project_directory(root: Path) -> ProjectScanOutput:
    """Scan a validated project directory and resolve AST symbols and dependency edges."""
    files_scanned = 0
    files_excluded = 0
    file_hashes: Dict[str, str] = {}
    detected_languages: Set[str] = set()
    manifest_paths: Set[str] = set()

    py_files: List[Tuple[str, str]] = []
    js_files: List[Tuple[str, str]] = []

    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = Path(dirpath).relative_to(root)
        # Prune excluded directories in place
        kept_dirs = []
        for d in sorted(dirnames):
            if is_excluded_path(rel_dir / d / "placeholder"):
                files_excluded += 1
            else:
                kept_dirs.append(d)
        dirnames[:] = kept_dirs

        for fname in sorted(filenames):
            rel_path = (rel_dir / fname).as_posix()
            if rel_path.startswith("./"):
                rel_path = rel_path[2:]
            rel_obj = Path(rel_path)

            if is_excluded_path(rel_obj):
                files_excluded += 1
                continue

            full_file = Path(dirpath) / fname
            try:
                if full_file.stat().st_size > settings.MAX_FILE_BYTES:
                    files_excluded += 1
                    continue
            except OSError:
                files_excluded += 1
                continue

            if files_scanned >= settings.MAX_SCAN_FILES:
                files_excluded += 1
                continue

            if fname in {"package.json", "requirements.txt", "pyproject.toml"}:
                manifest_paths.add(rel_path)

            ext = full_file.suffix.lower()
            if ext not in SUPPORTED_PYTHON_EXTS and ext not in SUPPORTED_JS_TS_EXTS:
                continue

            try:
                content = full_file.read_text(encoding="utf-8", errors="replace")
            except OSError:
                files_excluded += 1
                continue

            files_scanned += 1
            file_hashes[rel_path] = _sha256_text(content)

            if ext in SUPPORTED_PYTHON_EXTS:
                detected_languages.add("python")
                py_files.append((rel_path, content))
            else:
                js_files.append((rel_path, content))

    analysis_results: List[FileAnalysisResult] = []
    for rel_path, content in py_files:
        analysis_results.append(analyze_python_file(rel_path, content))

    js_results = analyze_js_ts_batch(js_files)
    for res in js_results.values():
        detected_languages.add(res.language)
        analysis_results.append(res)

    all_symbols: List[ExtractedSymbol] = []
    all_refs: List[ExtractedReference] = []
    for res in analysis_results:
        all_symbols.extend(res.symbols)
        all_refs.extend(res.references)

    # Index symbols for accurate cross-file resolution
    symbols_by_qname: Dict[str, ExtractedSymbol] = {}
    symbols_by_name: Dict[str, List[ExtractedSymbol]] = {}
    modules_by_qname: Dict[str, ExtractedSymbol] = {}
    api_routes_by_pattern: Dict[str, List[ExtractedSymbol]] = {}

    for sym in all_symbols:
        symbols_by_qname[sym.qualified_name] = sym
        symbols_by_name.setdefault(sym.name, []).append(sym)
        if sym.component_type == "MODULE":
            modules_by_qname[sym.qualified_name] = sym
        if sym.component_type == "API_ROUTE":
            route_path = sym.metadata.get("route_path", "")
            if route_path:
                pat = _normalize_route_pattern(route_path)
                api_routes_by_pattern.setdefault(pat, []).append(sym)

    edges: List[ResolvedEdge] = []
    seen_edges: Set[Tuple[str, str, str]] = set()

    def add_edge(src: str, tgt: str, rel_type: str, ev: str, conf: str) -> None:
        if src == tgt:
            return
        key = (src, tgt, rel_type)
        if key in seen_edges:
            return
        seen_edges.add(key)
        edges.append(
            ResolvedEdge(
                source_qualified_name=src,
                target_qualified_name=tgt,
                relationship_type=rel_type,
                evidence_source=ev,
                confidence=conf,
            )
        )

    # Connect top-level symbols to their parent module so module-level queries trace cleanly
    for sym in all_symbols:
        if sym.component_type != "MODULE":
            # Find containing module by file_path
            for mod_q, mod_sym in modules_by_qname.items():
                if mod_sym.file_path == sym.file_path:
                    add_edge(
                        mod_q,
                        sym.qualified_name,
                        "CONTAINS",
                        sym.evidence_source,
                        "CONFIRMED",
                    )
                    break

    # Resolve references
    for ref in all_refs:
        src = ref.source_qualified_name
        if src not in symbols_by_qname:
            continue
        src_sym = symbols_by_qname[src]

        if ref.relationship_type == "IMPORTS":
            hint = ref.target_hint
            matched_target: Optional[str] = None
            conf = "CONFIRMED"

            if hint in symbols_by_qname:
                matched_target = hint
            else:
                # Python module prefix match (e.g. app.services.user_service.get_user -> app.services.user_service)
                parts = hint.split(".")
                for i in range(len(parts), 0, -1):
                    cand = ".".join(parts[:i])
                    if cand in symbols_by_qname:
                        matched_target = cand
                        break
                    # Also handle projects without package prefix like backend.routes.users vs routes.users
                    for qn in symbols_by_qname:
                        if qn.endswith("." + cand) or qn == cand:
                            matched_target = qn
                            break
                    if matched_target:
                        break

                # JS/TS relative import resolution
                if not matched_target and hint.startswith("."):
                    resolved_mod = _resolve_js_relative_import(src_sym.file_path, hint)
                    if resolved_mod:
                        for cand in (resolved_mod, f"{resolved_mod}/index"):
                            if cand in modules_by_qname:
                                matched_target = cand
                                break

            if matched_target:
                add_edge(src, matched_target, "IMPORTS", ref.evidence_source, conf)

        elif ref.relationship_type == "CALLS_API":
            pat = _normalize_route_pattern(ref.target_hint)
            matched_routes = api_routes_by_pattern.get(pat, [])
            if not matched_routes:
                # Try suffix/prefix match for base URLs like /api/users vs /users
                for route_pat, syms in api_routes_by_pattern.items():
                    if pat.endswith(route_pat) or route_pat.endswith(pat):
                        matched_routes = syms
                        break
            if matched_routes:
                for route_sym in matched_routes:
                    add_edge(
                        src,
                        route_sym.qualified_name,
                        "CALLS_API",
                        ref.evidence_source,
                        ref.confidence,
                    )
            else:
                # Represent unresolved external/unknown API endpoint honestly as UNKNOWN node
                unk_qname = f"unknown.api:{pat}"
                if unk_qname not in symbols_by_qname:
                    unk_sym = ExtractedSymbol(
                        name=pat,
                        qualified_name=unk_qname,
                        component_type="EXTERNAL_API",
                        language="unknown",
                        file_path="(unresolved)",
                        start_line=1,
                        end_line=1,
                        start_col=0,
                        end_col=0,
                        evidence_source=ref.evidence_source,
                        confidence="UNKNOWN",
                    )
                    symbols_by_qname[unk_qname] = unk_sym
                    all_symbols.append(unk_sym)
                add_edge(src, unk_qname, "CALLS_API", ref.evidence_source, "UNKNOWN")

        elif ref.relationship_type == "CALLS":
            tail = ref.target_hint.split(".")[-1]
            cands = symbols_by_name.get(tail, [])
            # Prefer non-module targets in same file or imported modules
            for cand in cands:
                if cand.qualified_name == src:
                    continue
                if cand.component_type in {"FUNCTION", "CLASS", "REACT_COMPONENT", "API_ROUTE"}:
                    same_file = cand.file_path == src_sym.file_path
                    add_edge(
                        src,
                        cand.qualified_name,
                        "CALLS",
                        ref.evidence_source,
                        "CONFIRMED" if same_file else "INFERRED",
                    )

        elif ref.relationship_type == "DB_OPERATION":
            # Link DB operation to DB_MODEL symbols if present, else record module/DB node
            db_models = [s for s in all_symbols if s.component_type == "DB_MODEL"]
            if db_models:
                for dm in db_models:
                    add_edge(
                        src,
                        dm.qualified_name,
                        "DB_OPERATION",
                        ref.evidence_source,
                        "INFERRED",
                    )

        elif ref.relationship_type == "INHERITS":
            cands = symbols_by_name.get(ref.target_hint.split(".")[-1], [])
            for cand in cands:
                if cand.component_type in {"CLASS", "DB_MODEL"}:
                    add_edge(
                        src,
                        cand.qualified_name,
                        "INHERITS",
                        ref.evidence_source,
                        "CONFIRMED",
                    )

    return ProjectScanOutput(
        files_scanned=files_scanned,
        files_excluded=files_excluded,
        detected_languages=sorted(detected_languages),
        package_dependencies=_parse_package_dependencies(root, manifest_paths),
        file_hashes=file_hashes,
        symbols=all_symbols,
        edges=edges,
        excluded_patterns_applied=[".env*", ".git", "node_modules", "dist", "build", ".venv", "*.pem", "*.key"],
    )
