"""Pytest fixtures providing isolated temporary SQLite DB and FastAPI TestClient."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from app.database.session import Base, get_db
from app.main import app as fastapi_app


@pytest.fixture()
def client(tmp_path: Path):
    db_file = tmp_path / "test_impactguard.db"
    test_engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )

    @event.listens_for(test_engine, "connect")
    def _fk_on(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=test_engine, expire_on_commit=False
    )
    import app.models.entities  # noqa: F401

    Base.metadata.create_all(bind=test_engine)

    prev_wt = settings.WORKTREE_ROOT
    prev_up = settings.UPLOAD_ROOT
    settings.WORKTREE_ROOT = tmp_path / "worktrees"
    settings.UPLOAD_ROOT = tmp_path / "uploads"
    settings.WORKTREE_ROOT.mkdir(parents=True, exist_ok=True)
    settings.UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    fastapi_app.dependency_overrides[get_db] = override_get_db
    with TestClient(fastapi_app) as tc:
        yield tc

    fastapi_app.dependency_overrides.clear()
    settings.WORKTREE_ROOT = prev_wt
    settings.UPLOAD_ROOT = prev_up
    test_engine.dispose()
