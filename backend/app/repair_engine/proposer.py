"""Repair proposal providers (deterministic rule engine + optional env-configured LLM)."""

from __future__ import annotations

import ast
import difflib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import httpx

from app.core.config import settings
from app.core.security import (
    contains_secret_assignment,
    redact_secrets,
    validate_relative_patch_path,
)


@dataclass
class ProposedPatch:
    file_path: str
    original_snippet: str
    proposed_snippet: str
    unified_diff: str


@dataclass
class RepairProposal:
    generation_method: str  # DETERMINISTIC_RULE_ENGINE | LLM_ASSISTED | MANUAL_RECOMMENDATION
    explanation: str
    patches: List[ProposedPatch] = field(default_factory=list)
    safety_warnings: List[str] = field(default_factory=list)


def _make_unified_diff(rel_path: str, old_text: str, new_text: str) -> str:
    old_lines = old_text.splitlines(keepends=True)
    new_lines = new_text.splitlines(keepends=True)
    diff = difflib.unified_diff(
        old_lines,
        new_lines,
        fromfile=f"a/{rel_path}",
        tofile=f"b/{rel_path}",
    )
    return "".join(diff)


def _propose_deterministic_python_fix(
    rel_path: str,
    full_text: str,
    error_type: str,
    message: str,
    line_number: Optional[int],
) -> Optional[RepairProposal]:
    lines = full_text.splitlines(keepends=True)
    if not line_number or line_number < 1 or line_number > len(lines):
        return None

    idx = line_number - 1
    target_line = lines[idx]
    indent = target_line[: len(target_line) - len(target_line.lstrip(" \t"))]

    # 1. ZeroDivisionError guard
    if error_type == "ZeroDivisionError":
        div_match = re.search(
            r"([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\s*/\s*([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)",
            target_line,
        )
        if div_match:
            denom = div_match.group(2)
            stripped = target_line.strip()
            new_lines = list(lines)
            if stripped.startswith("return "):
                guard = f"{indent}if {denom} == 0:\n{indent}    return 0.0\n"
                new_lines.insert(idx, guard)
            elif "=" in stripped and not stripped.startswith(("if ", "elif ", "assert ")):
                lhs, rhs = target_line.split("=", 1)
                new_lines[idx] = f"{lhs}= 0.0 if {denom} == 0 else {rhs.lstrip()}"
            else:
                guard = f"{indent}if {denom} == 0:\n{indent}    return 0.0\n"
                new_lines.insert(idx, guard)

            new_text = "".join(new_lines)
            # Validate syntactically with ast.parse before accepting patch
            ast.parse(new_text)
            diff = _make_unified_diff(rel_path, full_text, new_text)
            old_ctx = "".join(lines[max(0, idx - 2) : min(len(lines), idx + 3)])
            new_ctx = "".join(new_lines[max(0, idx - 2) : min(len(new_lines), idx + 4)])
            return RepairProposal(
                generation_method="DETERMINISTIC_RULE_ENGINE",
                explanation=(
                    f"Deterministic rule engine detected an unguarded division by `{denom}` on line {line_number}. "
                    f"Added a zero-denominator guard so `{denom} == 0` returns `0.0` safely instead of raising ZeroDivisionError."
                ),
                patches=[
                    ProposedPatch(
                        file_path=rel_path,
                        original_snippet=old_ctx,
                        proposed_snippet=new_ctx,
                        unified_diff=diff,
                    )
                ],
            )

    # 2. KeyError guard: dict["key"] -> dict.get("key")
    if error_type == "KeyError":
        key_match = re.search(r"""([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\[(['"][^'"]+['"])\]""", target_line)
        if key_match:
            container, key_expr = key_match.group(1), key_match.group(2)
            replaced = target_line.replace(f"{container}[{key_expr}]", f"{container}.get({key_expr})", 1)
            new_lines = list(lines)
            new_lines[idx] = replaced
            new_text = "".join(new_lines)
            ast.parse(new_text)
            diff = _make_unified_diff(rel_path, full_text, new_text)
            old_ctx = "".join(lines[max(0, idx - 2) : min(len(lines), idx + 3)])
            new_ctx = "".join(new_lines[max(0, idx - 2) : min(len(new_lines), idx + 3)])
            return RepairProposal(
                generation_method="DETERMINISTIC_RULE_ENGINE",
                explanation=(
                    f"Deterministic rule engine replaced direct dictionary indexing `{container}[{key_expr}]` "
                    f"with safe `.get({key_expr})` lookup on line {line_number} to prevent KeyError."
                ),
                patches=[
                    ProposedPatch(
                        file_path=rel_path,
                        original_snippet=old_ctx,
                        proposed_snippet=new_ctx,
                        unified_diff=diff,
                    )
                ],
                safety_warnings=[
                    "Verify downstream callers handle a `None` return value from `.get(...)` appropriately."
                ],
            )

    # 3. AttributeError on NoneType
    if error_type == "AttributeError" and "NoneType" in message:
        attr_match = re.search(r"([A-Za-z_]\w*)\.[A-Za-z_]\w*", target_line)
        if attr_match:
            obj_name = attr_match.group(1)
            guard = f"{indent}if {obj_name} is None:\n{indent}    return None\n"
            new_lines = list(lines)
            new_lines.insert(idx, guard)
            new_text = "".join(new_lines)
            ast.parse(new_text)
            diff = _make_unified_diff(rel_path, full_text, new_text)
            old_ctx = "".join(lines[max(0, idx - 2) : min(len(lines), idx + 3)])
            new_ctx = "".join(new_lines[max(0, idx - 2) : min(len(new_lines), idx + 4)])
            return RepairProposal(
                generation_method="DETERMINISTIC_RULE_ENGINE",
                explanation=(
                    f"Deterministic rule engine added an explicit `if {obj_name} is None:` guard before attribute access on line {line_number}."
                ),
                patches=[
                    ProposedPatch(
                        file_path=rel_path,
                        original_snippet=old_ctx,
                        proposed_snippet=new_ctx,
                        unified_diff=diff,
                    )
                ],
            )

    return None


def _try_llm_repair(
    *,
    rel_path: str,
    full_text: str,
    error_type: str,
    message: str,
    line_number: Optional[int],
) -> Optional[RepairProposal]:
    """Optional LLM repair provider used ONLY when IMPACTGUARD_LLM_API_KEY is configured."""
    if not settings.llm_configured:
        return None

    prompt = (
        "You are a cautious software repair assistant. Given a source file and runtime error, "
        "propose a minimal, safe fix. Return strict JSON with keys: explanation (string), "
        "original_snippet (exact substring from file), proposed_snippet (replacement substring).\n"
        f"Error: {error_type}: {redact_secrets(message)} at {rel_path}:{line_number}\n"
        f"Source:\n```\n{redact_secrets(full_text[:6000])}\n```"
    )
    try:
        resp = httpx.post(
            f"{settings.LLM_BASE_URL.rstrip('/')}/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.LLM_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.LLM_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.1,
                "response_format": {"type": "json_object"},
            },
            timeout=20.0,
        )
        if resp.status_code != 200:
            return None
        content = resp.json()["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        orig = parsed.get("original_snippet", "")
        prop = parsed.get("proposed_snippet", "")
        expl = parsed.get("explanation", "LLM-assisted repair proposal.")
        if not orig or not prop or orig not in full_text:
            return None
        if contains_secret_assignment(prop):
            return None
        new_text = full_text.replace(orig, prop, 1)
        if rel_path.endswith(".py"):
            ast.parse(new_text)
        diff = _make_unified_diff(rel_path, full_text, new_text)
        return RepairProposal(
            generation_method="LLM_ASSISTED",
            explanation=str(expl),
            patches=[
                ProposedPatch(
                    file_path=rel_path,
                    original_snippet=orig,
                    proposed_snippet=prop,
                    unified_diff=diff,
                )
            ],
            safety_warnings=[
                "Patch generated by configured LLM provider and validated syntactically; human verification required."
            ],
        )
    except Exception:
        return None


def generate_and_apply_repair_in_workspace(
    *,
    workspace_path: Path,
    affected_file: Optional[str],
    error_type: str,
    message: str,
    line_number: Optional[int],
) -> RepairProposal:
    """Propose a validated repair and apply it ONLY inside the isolated workspace_path."""
    if not affected_file:
        return RepairProposal(
            generation_method="MANUAL_RECOMMENDATION",
            explanation=(
                f"Runtime error `{error_type}` could not be mapped to an editable source file inside the project. "
                "Review the stack trace and add instrumented file paths before attempting automated patching."
            ),
            safety_warnings=["No automated patch was created."],
        )

    target_in_ws = validate_relative_patch_path(workspace_path, affected_file)
    if not target_in_ws.is_file():
        return RepairProposal(
            generation_method="MANUAL_RECOMMENDATION",
            explanation=f"Affected file `{affected_file}` does not exist in isolated workspace.",
            safety_warnings=["No automated patch was created."],
        )

    full_text = target_in_ws.read_text(encoding="utf-8", errors="replace")

    proposal: Optional[RepairProposal] = None
    if affected_file.endswith(".py"):
        proposal = _propose_deterministic_python_fix(
            affected_file, full_text, error_type, message, line_number
        )

    if proposal is None and settings.llm_configured:
        proposal = _try_llm_repair(
            rel_path=affected_file,
            full_text=full_text,
            error_type=error_type,
            message=message,
            line_number=line_number,
        )

    if proposal is None:
        return RepairProposal(
            generation_method="MANUAL_RECOMMENDATION",
            explanation=(
                f"No deterministic repair rule safely matched `{error_type}` in `{affected_file}:{line_number or '?'}`. "
                "Inspect the source excerpt and probable cause on the left panel to author a manual fix."
            ),
            safety_warnings=[
                "No automatic patch was generated; ImpactGuard avoids guessing fixes when deterministic/AST rules do not match."
            ],
        )

    # Apply validated patches inside isolated workspace ONLY
    for patch in proposal.patches:
        patch_target = validate_relative_patch_path(workspace_path, patch.file_path)
        current_text = patch_target.read_text(encoding="utf-8", errors="replace")
        if contains_secret_assignment(patch.proposed_snippet):
            raise ValueError("Rejected patch containing potential secret assignment.")
        if patch.original_snippet in current_text:
            updated_text = current_text.replace(
                patch.original_snippet, patch.proposed_snippet, 1
            )
            patch_target.write_text(updated_text, encoding="utf-8")

    return proposal
