"""Isolated repair workspace management via Git worktrees or safe isolated copies."""

from __future__ import annotations

import hashlib
import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from app.core.config import settings
from app.core.security import is_excluded_path, run_safe_command


@dataclass
class IsolatedWorkspaceInfo:
    strategy: str  # GIT_WORKTREE | ISOLATED_COPY
    workspace_path: Path
    base_commit_or_snapshot: str
    warnings: List[str] = field(default_factory=list)


def is_git_repository_root(project_root: Path) -> bool:
    """Return True only if project_root itself is the top-level Git repository with a valid HEAD."""
    if not (project_root / ".git").exists():
        return False
    try:
        top = run_safe_command(
            ["git", "rev-parse", "--show-toplevel"], cwd=project_root, timeout_seconds=10
        )
        if top.returncode != 0:
            return False
        resolved_top = Path(top.stdout.strip()).resolve()
        if resolved_top != project_root.resolve():
            return False
        head = run_safe_command(
            ["git", "rev-parse", "HEAD"], cwd=project_root, timeout_seconds=10
        )
        return head.returncode == 0
    except Exception:
        return False


def get_default_branch(project_root: Path) -> str | None:
    if not is_git_repository_root(project_root):
        return None
    try:
        res = run_safe_command(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=project_root,
            timeout_seconds=10,
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except Exception:
        pass
    return None


def _compute_snapshot_digest(root: Path) -> str:
    hasher = hashlib.sha256()
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = Path(dirpath).relative_to(root)
        dirnames[:] = [
            d for d in sorted(dirnames) if not is_excluded_path(rel_dir / d / "x")
        ]
        for fname in sorted(filenames):
            rel = rel_dir / fname
            if is_excluded_path(rel):
                continue
            full = Path(dirpath) / fname
            try:
                hasher.update(rel.as_posix().encode("utf-8"))
                hasher.update(full.read_bytes())
            except OSError:
                continue
    return hasher.hexdigest()[:16]


def create_isolated_workspace(
    project_root: Path, repair_id: str
) -> IsolatedWorkspaceInfo:
    """Create an isolated repair workspace without modifying project_root."""
    settings.WORKTREE_ROOT.mkdir(parents=True, exist_ok=True)
    target_dir = (settings.WORKTREE_ROOT / repair_id).resolve()
    if target_dir.exists():
        shutil.rmtree(target_dir, ignore_errors=True)

    if is_git_repository_root(project_root):
        head_res = run_safe_command(
            ["git", "rev-parse", "HEAD"], cwd=project_root, timeout_seconds=10
        )
        base_sha = head_res.stdout.strip()
        wt_res = run_safe_command(
            ["git", "worktree", "add", "--detach", str(target_dir), "HEAD"],
            cwd=project_root,
            timeout_seconds=30,
        )
        if wt_res.returncode == 0 and target_dir.exists():
            warnings: List[str] = []
            # Check if original working tree had uncommitted changes
            status_res = run_safe_command(
                ["git", "status", "--porcelain"], cwd=project_root, timeout_seconds=10
            )
            if status_res.returncode == 0 and status_res.stdout.strip():
                warnings.append(
                    "The original repository had uncommitted changes; the Git worktree was created from HEAD without altering your working tree."
                )
            return IsolatedWorkspaceInfo(
                strategy="GIT_WORKTREE",
                workspace_path=target_dir,
                base_commit_or_snapshot=base_sha,
                warnings=warnings,
            )

    # Safe non-Git fallback copy (never copies .env*, .git, node_modules, venv, secrets)
    target_dir.mkdir(parents=True, exist_ok=True)
    for dirpath, dirnames, filenames in os.walk(project_root):
        rel_dir = Path(dirpath).relative_to(project_root)
        dirnames[:] = [
            d for d in sorted(dirnames) if not is_excluded_path(rel_dir / d / "x")
        ]
        dest_dir = target_dir / rel_dir
        dest_dir.mkdir(parents=True, exist_ok=True)
        for fname in filenames:
            rel_file = rel_dir / fname
            if is_excluded_path(rel_file):
                continue
            src_file = Path(dirpath) / fname
            try:
                shutil.copy2(src_file, dest_dir / fname)
            except OSError:
                continue

    digest = _compute_snapshot_digest(target_dir)
    return IsolatedWorkspaceInfo(
        strategy="ISOLATED_COPY",
        workspace_path=target_dir,
        base_commit_or_snapshot=f"snapshot:{digest}",
        warnings=[
            "Project is not a standalone Git repository; repair was prepared in an isolated directory copy instead of a Git worktree. Local branch apply is disabled for non-Git projects."
        ],
    )


def cleanup_isolated_workspace(project_root: Path, workspace_path: Path, strategy: str) -> None:
    """Safely remove an isolated repair workspace without affecting project_root."""
    if not workspace_path.exists():
        return
    if strategy == "GIT_WORKTREE" and is_git_repository_root(project_root):
        try:
            run_safe_command(
                ["git", "worktree", "remove", "--force", str(workspace_path)],
                cwd=project_root,
                timeout_seconds=20,
            )
        except Exception:
            pass
    if workspace_path.exists():
        shutil.rmtree(workspace_path, ignore_errors=True)
