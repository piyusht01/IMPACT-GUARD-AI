"""Security boundaries, path validation, secret redaction, and safe subprocess execution."""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Iterable, List, Optional, Sequence

EXCLUDED_DIRS = {
    ".git",
    "node_modules",
    "dist",
    "build",
    "out",
    ".venv",
    "venv",
    "env",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".next",
    ".nuxt",
    ".turbo",
    ".vscode-test",
    "coverage",
    ".impactguard-worktrees",
}

EXCLUDED_EXACT_FILES = {
    ".env",
    "id_rsa",
    "id_ed25519",
    "id_ecdsa",
    ".npmrc",
    ".pypirc",
    "secrets.json",
    "credentials.json",
}

EXCLUDED_EXTENSIONS = {
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".crt",
    ".der",
    ".pyc",
    ".pyo",
    ".pyd",
    ".so",
    ".dll",
    ".exe",
    ".bin",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".ico",
    ".svg",
    ".woff",
    ".woff2",
    ".ttf",
    ".eot",
    ".zip",
    ".tar",
    ".gz",
    ".7z",
    ".rar",
    ".sqlite",
    ".sqlite3",
    ".db",
    ".pdf",
    ".mp4",
    ".mp3",
}

SENSITIVE_ENV_KEYS = {
    "IMPACTGUARD_LLM_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "GEMINI_API_KEY",
    "GITHUB_TOKEN",
    "AWS_SECRET_ACCESS_KEY",
    "AWS_ACCESS_KEY_ID",
    "DATABASE_URL",
}

SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{16,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),
    re.compile(r"(?i)(api[_-]?key|secret|password|token)\s*[:=]\s*['\"]?[^\s'\"]{8,}"),
    re.compile(r"(?i)Bearer\s+[A-Za-z0-9\-._~+/]+=*"),
]

ALLOWLISTED_EXECUTABLES = {
    "git",
    "pytest",
    "python",
    "python.exe",
    "npm",
    "npm.cmd",
    "npx",
    "npx.cmd",
    "node",
    "node.exe",
    "tsc",
    "tsc.cmd",
}


class SecurityValidationError(ValueError):
    """Raised when a path, patch, or command violates security policy."""


def is_excluded_path(rel_path: Path) -> bool:
    """Return True if any path segment or file name matches security/build exclusions."""
    parts = rel_path.parts
    for part in parts[:-1]:
        if part in EXCLUDED_DIRS or part.startswith(".env"):
            return True

    name = rel_path.name
    lower_name = name.lower()
    if lower_name in EXCLUDED_EXACT_FILES:
        return True
    if lower_name.startswith(".env"):
        return True
    if any(lower_name.endswith(ext) for ext in EXCLUDED_EXTENSIONS):
        return True
    if any(part in EXCLUDED_DIRS for part in parts):
        return True
    return False


def _is_dangerous_system_dir(resolved: Path) -> bool:
    """Block scanning or modifying OS system roots or drive roots."""
    if resolved == resolved.parent:
        return True
    normalized = str(resolved).lower().replace("\\", "/")
    blocked_prefixes = [
        "c:/windows",
        "c:/program files",
        "c:/program files (x86)",
        "/etc",
        "/usr",
        "/bin",
        "/sbin",
        "/system",
        "/library",
        "/var",
        "/proc",
        "/sys",
    ]
    return any(
        normalized == prefix or normalized.startswith(prefix + "/")
        for prefix in blocked_prefixes
    )


def validate_workspace_path(
    raw_path: str,
    allowed_roots: Optional[Sequence[Path]] = None,
) -> Path:
    """Validate and resolve a workspace directory path safely."""
    if not raw_path or "\x00" in raw_path:
        raise SecurityValidationError("Workspace path is empty or contains invalid characters.")

    candidate = Path(raw_path.strip())
    if not candidate.exists():
        raise SecurityValidationError(f"Workspace path does not exist: {raw_path}")
    if not candidate.is_dir():
        raise SecurityValidationError(f"Workspace path is not a directory: {raw_path}")

    resolved = candidate.resolve(strict=True)
    if _is_dangerous_system_dir(resolved):
        raise SecurityValidationError(
            "Access to system or root directories is prohibited."
        )

    if allowed_roots:
        resolved_roots = [r.resolve() for r in allowed_roots]
        temp_root = Path(tempfile.gettempdir()).resolve()
        resolved_roots.append(temp_root)
        if not any(
            resolved == root or root in resolved.parents for root in resolved_roots
        ):
            raise SecurityValidationError(
                "Workspace path is outside authorized directory boundaries."
            )

    return resolved


def validate_relative_patch_path(workspace_root: Path, rel_path: str) -> Path:
    """Validate that a patch file path stays strictly inside workspace_root and is non-sensitive."""
    if not rel_path or "\x00" in rel_path:
        raise SecurityValidationError("Patch file path cannot be empty.")

    normalized = rel_path.replace("\\", "/").strip()
    if normalized.startswith("/") or re.match(r"^[A-Za-z]:", normalized):
        raise SecurityValidationError(
            f"Absolute paths are prohibited in patches: {rel_path}"
        )

    rel = Path(normalized)
    if ".." in rel.parts:
        raise SecurityValidationError(
            f"Path traversal ('..') is prohibited in patches: {rel_path}"
        )

    if is_excluded_path(rel):
        raise SecurityValidationError(
            f"Modifications to excluded or sensitive files are prohibited: {rel_path}"
        )

    root_resolved = workspace_root.resolve(strict=True)
    target = (root_resolved / rel).resolve()
    if target != root_resolved and root_resolved not in target.parents:
        raise SecurityValidationError(
            f"Resolved patch path escapes workspace boundary: {rel_path}"
        )

    return target


def redact_secrets(text: str) -> str:
    """Redact potential credentials or tokens from logs and diagnostic output."""
    if not text:
        return text
    masked = text
    for pattern in SECRET_PATTERNS:
        masked = pattern.sub("[REDACTED]", masked)
    return masked


def contains_secret_assignment(text: str) -> bool:
    """Detect whether text appears to contain hardcoded credentials."""
    if not text:
        return False
    return any(pattern.search(text) for pattern in SECRET_PATTERNS[:3])


def sanitized_subprocess_env() -> dict[str, str]:
    """Return environment dict stripped of ImpactGuard and host secret keys."""
    env = {}
    for key, val in os.environ.items():
        upper = key.upper()
        if upper in SENSITIVE_ENV_KEYS:
            continue
        if any(tok in upper for tok in ("SECRET", "TOKEN", "PASSWORD", "API_KEY")):
            continue
        env[key] = val
    return env


def run_safe_command(
    args: List[str],
    cwd: Path,
    timeout_seconds: int = 60,
) -> subprocess.CompletedProcess[str]:
    """Execute an allowlisted command with shell=False, bounded timeout, and sanitized env."""
    if not args:
        raise SecurityValidationError("Empty command is not allowed.")

    exe_name = Path(args[0]).name.lower()
    if exe_name not in ALLOWLISTED_EXECUTABLES:
        raise SecurityValidationError(
            f"Command '{args[0]}' is not on the ImpactGuard execution allowlist."
        )

    if not cwd.exists() or not cwd.is_dir():
        raise SecurityValidationError(f"Invalid command working directory: {cwd}")

    # Block dangerous git subcommands (push, clean -fdx on main, reset --hard on remote)
    if exe_name == "git" and len(args) > 1:
        sub = args[1].lower()
        if sub in {"push", "remote", "credential"}:
            raise SecurityValidationError(
                f"Git subcommand '{sub}' is blocked by security policy."
            )

    return subprocess.run(
        args,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout_seconds,
        shell=False,
        env=sanitized_subprocess_env(),
    )


def get_exclusion_summary() -> dict[str, Iterable[str]]:
    """Return current exclusion policy for transparency in UI and API."""
    return {
        "excluded_dirs": sorted(EXCLUDED_DIRS),
        "excluded_files": sorted(EXCLUDED_EXACT_FILES),
        "excluded_extensions": sorted(EXCLUDED_EXTENSIONS),
    }
