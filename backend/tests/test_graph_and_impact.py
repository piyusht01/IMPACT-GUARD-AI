"""Backend tests for dependency graph cycles, disconnected nodes, unknown evidence, and impact analysis."""

from __future__ import annotations

from pathlib import Path


def test_cyclic_disconnected_and_unknown_dependencies(client, tmp_path: Path) -> None:
    repo = tmp_path / "graph_repo"
    repo.mkdir()
    (repo / "mod_a.py").write_text("import mod_b\n\ndef fa():\n    return 1\n", encoding="utf-8")
    (repo / "mod_b.py").write_text("import mod_a\n\ndef fb():\n    return 2\n", encoding="utf-8")
    (repo / "isolated.py").write_text("def alone():\n    return 42\n", encoding="utf-8")
    (repo / "client.ts").write_text(
        "export async function callMissing() { return fetch('/api/unknown-endpoint'); }\n",
        encoding="utf-8",
    )

    proj = client.post(
        "/api/projects",
        json={"name": "Graph Repo", "source_type": "LOCAL_PATH", "root_path": str(repo)},
    ).json()
    pid = proj["id"]
    scan = client.post(f"/api/projects/{pid}/scan").json()
    assert scan["cycles_detected"] >= 1

    graph = client.get(f"/api/projects/{pid}/graph").json()
    assert graph["stats"]["cycles_count"] >= 1
    assert len(graph["disconnected_component_ids"]) >= 1
    assert graph["stats"]["unknown_edges"] >= 1

    # Impact analysis on mod_a must terminate cleanly even with mod_a <-> mod_b cycle
    impact = client.post(
        "/api/impact/analyze",
        json={
            "project_id": pid,
            "target_file_path": "mod_a.py",
            "category": "FUNCTION_SIGNATURE_CHANGE",
            "description": "Change signature of fa()",
        },
    )
    assert impact.status_code == 200
    rep = impact.json()
    affected_files = {f["affected_file"] for f in rep["findings"]}
    assert "mod_b.py" in affected_files


def test_demo_project_cross_stack_impact_chain(client) -> None:
    demo_info = client.get("/api/demo/info").json()
    assert demo_info["exists"] is True

    proj = client.post(
        "/api/projects",
        json={
            "name": "PulseLedger Demo",
            "source_type": "LOCAL_PATH",
            "root_path": demo_info["root_path"],
        },
    ).json()
    pid = proj["id"]
    scan = client.post(f"/api/projects/{pid}/scan").json()
    assert scan["status"] == "COMPLETED"
    assert "python" in scan["detected_languages"]
    assert "tsx" in scan["detected_languages"]

    # Changing backend/services/user_service.py should impact routes/users.py -> usersApi.ts -> UserDashboard.tsx
    impact = client.post(
        "/api/impact/analyze",
        json={
            "project_id": pid,
            "target_file_path": "backend/services/user_service.py",
            "category": "API_CONTRACT_CHANGE",
            "description": "Rename display_name to full_name in user profile response",
        },
    )
    assert impact.status_code == 200
    rep = impact.json()
    assert rep["overall_severity"] in {"HIGH", "CRITICAL"}
    affected_files = {f["affected_file"] for f in rep["findings"]}
    assert "backend/routes/users.py" in affected_files
    assert "frontend/src/api/usersApi.ts" in affected_files
    assert "frontend/src/components/UserDashboard.tsx" in affected_files
    assert rep["indirect_impact_count"] >= 1


def test_invalid_change_request_rejected(client, tmp_path: Path) -> None:
    repo = tmp_path / "min_repo"
    repo.mkdir()
    (repo / "a.py").write_text("def x(): pass\n", encoding="utf-8")
    pid = client.post(
        "/api/projects",
        json={"name": "Min", "source_type": "LOCAL_PATH", "root_path": str(repo)},
    ).json()["id"]
    client.post(f"/api/projects/{pid}/scan")

    bad = client.post(
        "/api/impact/analyze",
        json={
            "project_id": pid,
            "category": "GENERAL_MODIFICATION",
            "description": "No target given",
        },
    )
    assert bad.status_code == 400
