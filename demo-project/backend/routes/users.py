"""FastAPI routes for PulseLedger demo application."""

from __future__ import annotations

import os
import traceback
from typing import Any, Dict, List

import httpx
from fastapi import APIRouter, HTTPException

from backend.services.user_service import fetch_all_user_summaries, fetch_user_profile

router = APIRouter(prefix="/api")


def _emit_monitoring_event(
    *,
    exc: Exception,
    tb_text: str,
    project_id: str | None = None,
    impactguard_url: str | None = None,
) -> Dict[str, Any]:
    target_url = (
        impactguard_url
        or os.getenv("IMPACTGUARD_API_URL", "http://127.0.0.1:8000")
    ).rstrip("/")
    pid = project_id or os.getenv("IMPACTGUARD_PROJECT_ID", "")
    if not pid:
        return {"sent": False, "reason": "IMPACTGUARD_PROJECT_ID not configured"}

    payload = {
        "project_id": pid,
        "source": "pulseledger-demo-backend",
        "environment": "demo",
        "error_type": type(exc).__name__,
        "message": str(exc),
        "stack_trace": tb_text,
        "context": {"endpoint": "/api/users/3/loyalty"},
    }
    resp = httpx.post(
        f"{target_url}/api/monitoring/events", json=payload, timeout=5.0
    )
    return {"sent": resp.status_code in (200, 201), "status_code": resp.status_code, "event": resp.json()}


@router.get("/users")
def get_users() -> List[Dict[str, Any]]:
    return fetch_all_user_summaries()


@router.get("/users/{user_id}/loyalty")
def get_user_loyalty(user_id: int) -> Dict[str, Any]:
    profile = fetch_user_profile(user_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="User not found")
    return profile


@router.post("/demo/trigger-error")
def trigger_demo_error(
    project_id: str | None = None,
    impactguard_url: str | None = None,
) -> Dict[str, Any]:
    """Execute user 3 (order_count=0) loyalty lookup to produce a real ZeroDivisionError event."""
    try:
        fetch_user_profile(3)
        return {"triggered": False, "message": "No error occurred (already repaired)."}
    except Exception as exc:
        tb_text = traceback.format_exc()
        delivery = _emit_monitoring_event(
            exc=exc,
            tb_text=tb_text,
            project_id=project_id,
            impactguard_url=impactguard_url,
        )
        return {
            "triggered": True,
            "error_type": type(exc).__name__,
            "message": str(exc),
            "monitoring_delivery": delivery,
        }
