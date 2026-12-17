"""Shared helpers. Every action is a recommendation: nothing here calls a billing system.

Actions that would move money go through `money_action`, which caps the amount and always sets
`requires_approval: true` and `executed: false`.
"""
from datetime import UTC, datetime
from typing import Any

from ..schemas import Event, WorkflowResult
from ..store import Store


def parse_ts(value: str) -> datetime:
    """Parse ISO 8601 (with Z or an offset) into a naive UTC datetime."""
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is not None:
        dt = dt.astimezone(UTC).replace(tzinfo=None)
    return dt


def money_action(action_type: str, amount: float, cap: float, unit: str = "usd", **details: Any) -> dict:
    if amount < 0 or cap < 0:
        raise ValueError("amount and cap must be non-negative")
    requested = round(float(amount), 2)
    maximum = round(float(cap), 2)
    return {
        "type": action_type,
        "amount": min(requested, maximum),
        "requested_amount": requested,
        "cap": maximum,
        "unit": unit,
        "requires_approval": True,
        "executed": False,
        **details,
    }


def action(action_type: str, requires_approval: bool = False, **details: Any) -> dict:
    return {"type": action_type, "requires_approval": requires_approval, "executed": False, **details}


def finish(store: Store, event: Event, workflow: str, decision: str, rationale: str,
           actions: list[dict] | None = None, score: float | None = None) -> WorkflowResult:
    actions = actions or []
    store.add_outcome(event.user_id, event.event_id, score, decision, rationale, actions, event.timestamp, workflow)
    return WorkflowResult(decision=decision, rationale=rationale, actions=actions, score=score)
