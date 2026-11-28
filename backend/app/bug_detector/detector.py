"""Runtime error stack-trace parser and root-cause investigator."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Sequence

from app.core.security import redact_secrets, validate_relative_patch_path
from app.models.entities import Component

_PY_TRACE_RE = re.compile(r'File\s+"([^"]+)",\s+line\s+(\d+)')
_JS_TRACE_RE = re.compile(r"\(?([A-Za-z0-9_./\\:-]+\.(?:ts|tsx|js|jsx)):(\d+):\d+\)?")


@dataclass
class InvestigationResult:
    matched_rel_file: Optional[str]
    line_number: Optional[int]
    matched_component: Optional[Component]
    source_context: str
    probable_cause: str


def _resolve_project_relative_file(project_root: Path, raw_file: str) -> Optional[str]:
    norm_raw = raw_file.replace("\\", "/").strip()
    root_norm = project_root.resolve().as_posix().rstrip("/")

    candidate_rel: Optional[str] = None
    if norm_raw.lower().startswith(root_norm.lower() + "/"):
        candidate_rel = norm_raw[len(root_norm) + 1 :]
    elif not Path(norm_raw).is_absolute() and not re.match(r"^[A-Za-z]:", norm_raw):
        candidate_rel = norm_raw.lstrip("./")
    else:
        # Try suffix match against project files
        parts = norm_raw.split("/")
        for idx in range(len(parts)):
            suffix = "/".join(parts[idx:])
            if (project_root / suffix).is_file():
                candidate_rel = suffix
                break

    if not candidate_rel:
        return None
    try:
        resolved = validate_relative_patch_path(project_root, candidate_rel)
        if resolved.is_file():
            return candidate_rel
    except Exception:
        return None
    return None


def investigate_runtime_error(
    *,
    project_root: Path,
    error_type: str,
    message: str,
    stack_trace: str,
    explicit_file_path: Optional[str],
    explicit_line: Optional[int],
    components: Sequence[Component],
) -> InvestigationResult:
    """Locate the failing source file/line inside project_root and explain probable cause."""
    matched_rel: Optional[str] = None
    matched_line: Optional[int] = explicit_line

    if explicit_file_path:
        matched_rel = _resolve_project_relative_file(project_root, explicit_file_path)

    if not matched_rel:
        # Walk stack frames from innermost (bottom) to outermost
        py_matches = _PY_TRACE_RE.findall(stack_trace)
        for raw_f, line_str in reversed(py_matches):
            rel = _resolve_project_relative_file(project_root, raw_f)
            if rel:
                matched_rel = rel
                matched_line = int(line_str)
                break

    if not matched_rel:
        js_matches = _JS_TRACE_RE.findall(stack_trace)
        for raw_f, line_str in js_matches:
            rel = _resolve_project_relative_file(project_root, raw_f)
            if rel:
                matched_rel = rel
                matched_line = int(line_str)
                break

    matched_comp: Optional[Component] = None
    if matched_rel:
        for comp in components:
            if comp.file_path.replace("\\", "/") == matched_rel:
                if matched_line and comp.start_line <= matched_line <= comp.end_line and comp.component_type != "MODULE":
                    matched_comp = comp
                    break
                if matched_comp is None:
                    matched_comp = comp

    source_context = ""
    if matched_rel:
        full_file = project_root / matched_rel
        try:
            lines = full_file.read_text(encoding="utf-8", errors="replace").splitlines()
            center = (matched_line or 1) - 1
            start = max(0, center - 8)
            end = min(len(lines), center + 9)
            excerpt = [f"{i + 1:4d} | {lines[i]}" for i in range(start, end)]
            source_context = redact_secrets("\n".join(excerpt))
        except OSError:
            source_context = ""

    clean_msg = redact_secrets(message)
    if matched_rel and matched_line:
        comp_desc = f" inside `{matched_comp.qualified_name}`" if matched_comp else ""
        probable_cause = (
            f"{error_type} raised at {matched_rel}:{matched_line}{comp_desc}: {clean_msg}."
        )
    elif matched_rel:
        probable_cause = f"{error_type} mapped to {matched_rel}: {clean_msg}."
    else:
        probable_cause = (
            f"{error_type} occurred ({clean_msg}), but no frame in the stack trace matched a file inside the scanned workspace."
        )

    return InvestigationResult(
        matched_rel_file=matched_rel,
        line_number=matched_line,
        matched_component=matched_comp,
        source_context=source_context,
        probable_cause=probable_cause,
    )
