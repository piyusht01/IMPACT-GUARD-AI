"""Verification runner executing allowlisted tests and builds inside isolated workspaces."""

from __future__ import annotations

import re
import shlex
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from app.core.config import settings
from app.core.security import (
    ALLOWLISTED_EXECUTABLES,
    SecurityValidationError,
    redact_secrets,
    run_safe_command,
)


@dataclass
class VerificationOutcome:
    status: str  # NOT_RUN | PASSED | FAILED | PARTIALLY_VERIFIED
    commands_run: List[str] = field(default_factory=list)
    tests_passed: int = 0
    tests_failed: int = 0
    tests_not_run: int = 0
    build_status: str = "NOT_RUN"
    typecheck_status: str = "NOT_RUN"
    logs: str = ""
    unresolved_issues: List[str] = field(default_factory=list)


def _parse_pytest_counts(output: str) -> tuple[int, int, int]:
    passed = 0
    failed = 0
    skipped = 0
    if m := re.search(r"(\d+)\s+passed", output):
        passed = int(m.group(1))
    if m := re.search(r"(\d+)\s+failed", output):
        failed = int(m.group(1))
    if m := re.search(r"(\d+)\s+error", output):
        failed += int(m.group(1))
    if m := re.search(r"(\d+)\s+skipped", output):
        skipped = int(m.group(1))
    return passed, failed, skipped


def _has_python_tests(ws: Path) -> bool:
    for p in ws.rglob("*.py"):
        rel = p.relative_to(ws).as_posix()
        if any(seg in rel for seg in ("node_modules", ".venv", ".git")):
            continue
        if p.name.startswith("test_") or p.name.endswith("_test.py") or "/tests/" in f"/{rel}":
            return True
    return False


def run_verification_suite(
    *,
    workspace_path: Path,
    custom_test_command: Optional[str] = None,
    run_build: bool = False,
    run_typecheck: bool = False,
) -> VerificationOutcome:
    """Run configured verification commands inside the isolated repair workspace."""
    if not workspace_path.exists() or not workspace_path.is_dir():
        return VerificationOutcome(
            status="FAILED",
            unresolved_issues=["Isolated repair workspace does not exist."],
        )

    commands_run: List[str] = []
    log_chunks: List[str] = []
    unresolved: List[str] = []
    total_passed = 0
    total_failed = 0
    total_skipped = 0
    build_status = "NOT_RUN"
    typecheck_status = "NOT_RUN"

    if custom_test_command:
        parts = shlex.split(custom_test_command, posix=False)
        if not parts:
            raise SecurityValidationError("Empty test command.")
        if Path(parts[0]).name.lower() not in ALLOWLISTED_EXECUTABLES:
            raise SecurityValidationError(
                f"Executable '{parts[0]}' is not allowlisted for verification."
            )
        cmd_list = parts
        if parts[0].lower() == "pytest":
            cmd_list = [sys.executable, "-m", "pytest", *parts[1:]]
        commands_run.append(" ".join(parts))
        proc = run_safe_command(
            cmd_list, cwd=workspace_path, timeout_seconds=settings.COMMAND_TIMEOUT_SECONDS
        )
        combined = redact_secrets(f"$ {' '.join(parts)}\n{proc.stdout}\n{proc.stderr}")
        log_chunks.append(combined)
        p, f, s = _parse_pytest_counts(combined)
        total_passed += p
        total_failed += f
        total_skipped += s
        if proc.returncode != 0:
            if total_failed == 0:
                total_failed = 1
            unresolved.append(f"Command exited with non-zero code {proc.returncode}.")
    else:
        # Auto-discover pytest tests inside workspace
        if _has_python_tests(workspace_path):
            cmd = [sys.executable, "-m", "pytest", "-q"]
            commands_run.append("python -m pytest -q")
            proc = run_safe_command(
                cmd, cwd=workspace_path, timeout_seconds=settings.COMMAND_TIMEOUT_SECONDS
            )
            combined = redact_secrets(f"$ python -m pytest -q\n{proc.stdout}\n{proc.stderr}")
            log_chunks.append(combined)
            p, f, s = _parse_pytest_counts(combined)
            total_passed += p
            total_failed += f
            total_skipped += s
            if proc.returncode != 0:
                if total_failed == 0:
                    total_failed = 1
                unresolved.append(f"Pytest exited with code {proc.returncode}.")
        else:
            unresolved.append("No Python test suite detected in isolated workspace.")

    # Optional build/typecheck for JS/TS if requested and node_modules exists
    pkg_json = workspace_path / "package.json"
    if pkg_json.is_file() and (run_build or run_typecheck):
        has_node_modules = (workspace_path / "node_modules").is_dir()
        if not has_node_modules:
            if run_build:
                build_status = "NOT_RUN"
            if run_typecheck:
                typecheck_status = "NOT_RUN"
            unresolved.append(
                "Skipped npm build/typecheck because node_modules is not present in the isolated repair workspace."
            )
        else:
            if run_typecheck:
                commands_run.append("npx tsc --noEmit")
                proc = run_safe_command(
                    ["npx.cmd" if sys.platform == "win32" else "npx", "tsc", "--noEmit"],
                    cwd=workspace_path,
                    timeout_seconds=settings.COMMAND_TIMEOUT_SECONDS,
                )
                log_chunks.append(redact_secrets(f"$ npx tsc --noEmit\n{proc.stdout}\n{proc.stderr}"))
                typecheck_status = "PASSED" if proc.returncode == 0 else "FAILED"
                if proc.returncode != 0:
                    unresolved.append("TypeScript typecheck failed.")
            if run_build:
                commands_run.append("npm run build")
                proc = run_safe_command(
                    ["npm.cmd" if sys.platform == "win32" else "npm", "run", "build"],
                    cwd=workspace_path,
                    timeout_seconds=settings.COMMAND_TIMEOUT_SECONDS,
                )
                log_chunks.append(redact_secrets(f"$ npm run build\n{proc.stdout}\n{proc.stderr}"))
                build_status = "PASSED" if proc.returncode == 0 else "FAILED"
                if proc.returncode != 0:
                    unresolved.append("Frontend build failed.")

    # Determine honest verification status
    if not commands_run:
        status = "NOT_RUN"
    elif total_failed > 0 or build_status == "FAILED" or typecheck_status == "FAILED":
        status = "FAILED"
    elif total_passed > 0 and not unresolved:
        status = "PASSED"
    elif total_passed > 0 and unresolved:
        status = "PARTIALLY_VERIFIED"
    else:
        status = "PARTIALLY_VERIFIED"

    return VerificationOutcome(
        status=status,
        commands_run=commands_run,
        tests_passed=total_passed,
        tests_failed=total_failed,
        tests_not_run=total_skipped,
        build_status=build_status,
        typecheck_status=typecheck_status,
        logs="\n\n".join(log_chunks),
        unresolved_issues=unresolved,
    )
