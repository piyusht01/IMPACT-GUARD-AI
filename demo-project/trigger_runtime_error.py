"""Trigger a real runtime ZeroDivisionError in PulseLedger and send it to ImpactGuard AI."""

from __future__ import annotations

import argparse
import sys
import traceback
from pathlib import Path

import httpx

DEMO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(DEMO_ROOT))

from backend.services.user_service import fetch_user_profile  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Trigger real PulseLedger runtime error")
    parser.add_argument("--project-id", required=True, help="ImpactGuard project ID")
    parser.add_argument(
        "--api-url",
        default="http://127.0.0.1:8000",
        help="ImpactGuard backend base URL",
    )
    args = parser.parse_args()

    try:
        fetch_user_profile(3)
        print("No error raised (user 3 calculation succeeded).")
        return 0
    except Exception as exc:
        tb_text = traceback.format_exc()
        payload = {
            "project_id": args.project_id,
            "source": "pulseledger-demo-cli",
            "environment": "demo",
            "error_type": type(exc).__name__,
            "message": str(exc),
            "stack_trace": tb_text,
            "context": {"user_id": 3, "operation": "fetch_user_profile"},
        }
        resp = httpx.post(
            f"{args.api_url.rstrip('/')}/api/monitoring/events",
            json=payload,
            timeout=10.0,
        )
        print(f"Sent monitoring event -> HTTP {resp.status_code}")
        print(resp.text)
        return 0 if resp.status_code in (200, 201) else 1


if __name__ == "__main__":
    raise SystemExit(main())
