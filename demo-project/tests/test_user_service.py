"""Unit tests for PulseLedger user service."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.services.user_service import (
    calculate_average_order_value,
    fetch_all_user_summaries,
    fetch_user_profile,
)


def test_fetch_all_user_summaries_returns_display_name() -> None:
    users = fetch_all_user_summaries()
    assert len(users) >= 2
    assert "display_name" in users[0]


def test_fetch_user_profile_existing_customer() -> None:
    profile = fetch_user_profile(1)
    assert profile is not None
    assert profile["display_name"] == "Aarav Mehta"
    assert profile["average_order_value"] == 310.0


def test_calculate_average_order_value_positive() -> None:
    assert calculate_average_order_value(640.0, 4) == 160.0
