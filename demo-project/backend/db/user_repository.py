"""Database access layer for the PulseLedger demo application."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass
class UserRecord:
    id: int
    display_name: str
    email: str
    tier: str
    total_spent: float
    order_count: int


_USERS_DB: Dict[int, UserRecord] = {
    1: UserRecord(
        id=1,
        display_name="Aarav Mehta",
        email="aarav@pulseledger.dev",
        tier="ENTERPRISE",
        total_spent=2480.0,
        order_count=8,
    ),
    2: UserRecord(
        id=2,
        display_name="Elena Vance",
        email="elena@pulseledger.dev",
        tier="PRO",
        total_spent=640.0,
        order_count=4,
    ),
    3: UserRecord(
        id=3,
        display_name="New Onboarding Account",
        email="trial@pulseledger.dev",
        tier="STARTER",
        total_spent=0.0,
        order_count=0,
    ),
}


def list_users() -> List[UserRecord]:
    return list(_USERS_DB.values())


def get_user_by_id(user_id: int) -> Optional[UserRecord]:
    return _USERS_DB.get(user_id)
