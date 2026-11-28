"""Backend tests for monitoring ingestion, isolated repair, patch validation, verification, rejection & approval."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from app.core.security import SecurityValidationError, validate_relative_patch_path


def _init_git_repo(repo_dir: Path) -> None:
    subprocess.run(["git", "init"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@local", "add", "."],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@local", "commit", "-m", "init"],
        cwd=str(repo_dir),
        check=True,
        capture_output=True,
    )


def test_patch_path_traversal_and_secret_rejection(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    with pytest.raises(SecurityValidationError):
        validate_relative_patch_path(ws, "../escape.py")
    with pytest.raises(SecurityValidationError):
        validate_relative_patch_path(ws, ".env")
    with pytest.raises(SecurityValidationError):
        validate_relative_patch_path(ws, "/abs/path.py")


def test_full_isolated_repair_verification_reject_and_approve_flow(client, tmp_path: Path) -> None:
    repo = tmp_path / "repairable_git_repo"
    repo.mkdir()
    service_file = repo / "calc.py"
    original_code = (
        "def divide_revenue(total: float, count: int) -> float:\n"
        "    return total / count\n"
    )
    service_file.write_text(original_code, encoding="utf-8")
    (repo / "test_calc.py").write_text(
        "from calc import divide_revenue\n\n"
        "def test_positive():\n"
        "    assert divide_revenue(100.0, 4) == 25.0\n",
        encoding="utf-8",
    )
    _init_git_repo(repo)

    proj = client.post(
        "/api/projects",
        json={"name": "CalcRepo", "source_type": "LOCAL_PATH", "root_path": str(repo)},
    ).json()
    pid = proj["id"]
    assert proj["is_git_repo"] is True
    client.post(f"/api/projects/{pid}/scan")

    # 1. Ingest real runtime error
    ev = client.post(
        "/api/monitoring/events",
        json={
            "project_id": pid,
            "source": "pytest-runner",
            "error_type": "ZeroDivisionError",
            "message": "float division by zero",
            "stack_trace": f'Traceback (most recent call last):\n  File "{service_file}", line 2, in divide_revenue\nZeroDivisionError: float division by zero',
        },
    ).json()
    assert ev["file_path"] == "calc.py"
    assert ev["line_number"] == 2

    # 2. Investigate & propose repair in isolated Git worktree
    repair = client.post(
        f"/api/monitoring/events/{ev['id']}/investigate-repair"
    ).json()
    assert repair["workspace_strategy"] == "GIT_WORKTREE"
    assert repair["status"] == "VERIFIED"
    assert repair["latest_verification"]["status"] == "PASSED"
    assert repair["latest_verification"]["tests_passed"] == 1
    assert len(repair["patches"]) == 1

    # CRITICAL: Original project file must remain completely untouched!
    assert service_file.read_text(encoding="utf-8") == original_code

    # 3. Reject repair -> original stays untouched and audit event created
    rej = client.post(
        f"/api/repairs/{repair['id']}/decision",
        json={"reviewer": "judge", "decision": "REJECT", "comment": "Testing rejection"},
    )
    assert rej.status_code == 200
    assert service_file.read_text(encoding="utf-8") == original_code

    # 4. Retry repair, test unauthorized/unconfirmed approval & protected branch blocking
    repair2 = client.post(f"/api/repairs/{repair['id']}/retry").json()
    assert repair2["status"] == "VERIFIED"

    no_confirm = client.post(
        f"/api/repairs/{repair2['id']}/decision",
        json={"reviewer": "judge", "decision": "APPROVE", "confirmed": False},
    )
    assert no_confirm.status_code == 400

    main_branch_block = client.post(
        f"/api/repairs/{repair2['id']}/decision",
        json={
            "reviewer": "judge",
            "decision": "APPROVE",
            "confirmed": True,
            "intended_action": "APPLY_TO_REPAIR_BRANCH",
            "target_branch": "main",
        },
    )
    assert main_branch_block.status_code == 400

    # 5. Approved application to safe repair branch succeeds while original working tree stays clean
    approved = client.post(
        f"/api/repairs/{repair2['id']}/decision",
        json={
            "reviewer": "judge",
            "decision": "APPROVE",
            "confirmed": True,
            "intended_action": "APPLY_TO_REPAIR_BRANCH",
            "target_branch": "impactguard/fix-calc",
        },
    )
    assert approved.status_code == 200
    assert approved.json()["operation_status"] == "COMPLETED"
    assert service_file.read_text(encoding="utf-8") == original_code

    audits = client.get(f"/api/audit?project_id={pid}").json()
    actions = {a["action"] for a in audits}
    assert {"PROJECT_CONNECTED", "PROJECT_SCANNED", "REPAIR_PROPOSED", "REPAIR_VERIFIED", "REPAIR_REJECTED", "REPAIR_APPROVED"}.issubset(actions)


def test_failed_test_cannot_be_approved(client, tmp_path: Path) -> None:
    repo = tmp_path / "failing_repo"
    repo.mkdir()
    (repo / "calc.py").write_text(
        "def divide_revenue(total: float, count: int) -> float:\n"
        "    return total / count\n",
        encoding="utf-8",
    )
    # Failing assertion unrelated to zero guard -> verification MUST fail & block approval
    (repo / "test_calc.py").write_text(
        "from calc import divide_revenue\n\n"
        "def test_broken_expectation():\n"
        "    assert divide_revenue(10.0, 2) == 999.0\n",
        encoding="utf-8",
    )

    pid = client.post(
        "/api/projects",
        json={"name": "FailRepo", "source_type": "LOCAL_PATH", "root_path": str(repo)},
    ).json()["id"]
    client.post(f"/api/projects/{pid}/scan")

    ev = client.post(
        "/api/monitoring/events",
        json={
            "project_id": pid,
            "error_type": "ZeroDivisionError",
            "message": "division by zero",
            "stack_trace": 'File "calc.py", line 2, in divide_revenue',
        },
    ).json()

    repair = client.post(f"/api/monitoring/events/{ev['id']}/investigate-repair").json()
    assert repair["workspace_strategy"] == "ISOLATED_COPY"
    assert repair["status"] == "VERIFICATION_FAILED"
    assert repair["latest_verification"]["status"] == "FAILED"
    assert repair["latest_verification"]["tests_failed"] >= 1

    approve_attempt = client.post(
        f"/api/repairs/{repair['id']}/decision",
        json={"reviewer": "judge", "decision": "APPROVE", "confirmed": True},
    )
    assert approve_attempt.status_code == 400
