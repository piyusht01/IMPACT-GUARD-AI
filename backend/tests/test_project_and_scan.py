"""Backend tests for health, empty dashboard, project creation, scanning, exclusions, and ZIP security."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path


def test_health_and_empty_dashboard(client) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["database_connected"] is True

    dash = client.get("/api/dashboard")
    assert dash.status_code == 200
    d = dash.json()
    assert d["project_count"] == 0
    assert d["components_analysed"] == 0
    assert d["analyses_completed"] == 0
    assert d["recent_activity"] == []


def test_invalid_project_path_rejected(client) -> None:
    resp = client.post(
        "/api/projects",
        json={
            "name": "Missing",
            "source_type": "LOCAL_PATH",
            "root_path": "/definitely/nonexistent/impactguard/path_12345",
        },
    )
    assert resp.status_code == 400


def test_scan_excludes_secrets_and_prevents_duplicates(client, tmp_path: Path) -> None:
    proj_dir = tmp_path / "sample_repo"
    (proj_dir / "src").mkdir(parents=True)
    (proj_dir / "node_modules" / "pkg").mkdir(parents=True)
    (proj_dir / ".env").write_text("SECRET_KEY=supersecretvalue123", encoding="utf-8")
    (proj_dir / ".env.local").write_text("API_KEY=sk-1234567890abcdef123456", encoding="utf-8")
    (proj_dir / "private.pem").write_text("PRIVATE KEY", encoding="utf-8")
    (proj_dir / "node_modules" / "pkg" / "index.js").write_text("export const x = 1;", encoding="utf-8")
    (proj_dir / "src" / "helper.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (proj_dir / "src" / "main.py").write_text(
        "from src.helper import add\n\ndef run():\n    return add(1, 2)\n",
        encoding="utf-8",
    )

    create_resp = client.post(
        "/api/projects",
        json={
            "name": "Sample Repo",
            "source_type": "LOCAL_PATH",
            "root_path": str(proj_dir),
        },
    )
    assert create_resp.status_code == 201
    pid = create_resp.json()["id"]

    scan1 = client.post(f"/api/projects/{pid}/scan")
    assert scan1.status_code == 200
    s1 = scan1.json()
    assert s1["version"] == 1
    assert s1["files_scanned"] == 2
    assert s1["files_excluded"] >= 4

    comps = client.get(f"/api/projects/{pid}/components").json()
    file_paths = {c["file_path"] for c in comps}
    assert ".env" not in file_paths
    assert ".env.local" not in file_paths
    assert "private.pem" not in file_paths
    assert all("node_modules" not in fp for fp in file_paths)

    # Re-scan increments version cleanly without duplicating component counts
    scan2 = client.post(f"/api/projects/{pid}/scan")
    assert scan2.status_code == 200
    s2 = scan2.json()
    assert s2["version"] == 2
    assert s2["components_found"] == s1["components_found"]


def test_zip_upload_and_zip_slip_rejection(client) -> None:
    bad_buf = io.BytesIO()
    with zipfile.ZipFile(bad_buf, "w") as zf:
        zf.writestr("../../evil.py", "print('pwned')")
    bad_buf.seek(0)

    bad_resp = client.post(
        "/api/projects/upload-zip",
        files={"file": ("evil.zip", bad_buf, "application/zip")},
    )
    assert bad_resp.status_code == 400

    good_buf = io.BytesIO()
    with zipfile.ZipFile(good_buf, "w") as zf:
        zf.writestr("myproj/app.py", "def hello():\n    return 'world'\n")
        zf.writestr("myproj/.env", "TOKEN=secret")
    good_buf.seek(0)

    good_resp = client.post(
        "/api/projects/upload-zip",
        files={"file": ("myproj.zip", good_buf, "application/zip")},
        data={"name": "Uploaded Project"},
    )
    assert good_resp.status_code == 201
    pid = good_resp.json()["id"]
    scan = client.post(f"/api/projects/{pid}/scan")
    assert scan.status_code == 200
    assert scan.json()["files_scanned"] == 1
