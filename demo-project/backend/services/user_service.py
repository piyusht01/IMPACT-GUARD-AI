"""Business logic service for PulseLedger users and loyalty metrics."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from backend.db.user_repository import UserRecord, get_user_by_id, list_users


def calculate_average_order_value(total_spent: float, order_count: int) -> float:
    """Compute average order value. Intentionally unguarded when order_count == 0 for ImpactGuard demo."""
    return round(total_spent / order_count, 2)


def fetch_all_user_summaries() -> List[Dict[str, Any]]:
    users = list_users()
    return [
        {
            "id": u.id,
            "display_name": u.display_name,
            "email": u.email,
            "tier": u.tier,
        }
        for u in users
    ]


def fetch_user_profile(user_id: int) -> Optional[Dict[str, Any]]:
    user: Optional[UserRecord] = get_user_by_id(user_id)
    if user is None:
        return None
    avg_order = calculate_average_order_value(user.total_spent, user.order_count)
    return {
        "id": user.id,
        "display_name": user.display_name,
        "email": user.email,
        "tier": user.tier,
        "order_count": user.order_count,
        "average_order_value": avg_order,
    }
