"""Workflow 1: sign-up and churn prediction.

Triggers: subscription.created, usage.daily
Steps: build usage baseline -> compare to cohort patterns -> score 3-month churn risk
       -> add/remove from the watchlist (with hysteresis) -> return decision + actions.
"""
import json
from datetime import datetime, timedelta
from pathlib import Path

from .. import llm
from ..schemas import Event, WorkflowResult
from ..store import Store

COHORTS = json.loads((Path(__file__).resolve().parent.parent / "cohorts.json").read_text())


def _ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).replace(tzinfo=None)


def _clamp(x: float) -> float:
    return max(0.0, min(1.0, x))


def compute_features(account: dict, rows: list[dict], as_of: datetime) -> dict:
    """Return each risk signal scaled to 0..1 (higher = riskier)."""
    plan = COHORTS["plans"].get(account["plan"], COHORTS["plans"]["starter"])
    today = as_of.date()

    def window(start_days_ago: int, end_days_ago: int):
        lo = today - timedelta(days=start_days_ago)
        hi = today - timedelta(days=end_days_ago)
        return [r for r in rows if lo < datetime.fromisoformat(r["day"]).date() <= hi]

    last7 = sum(r["key_actions"] for r in window(7, 0))
    prev7 = sum(r["key_actions"] for r in window(14, 7))
    last14_actions = sum(r["key_actions"] for r in window(14, 0))

    active_days = [
        datetime.fromisoformat(r["day"]).date() for r in rows if r["key_actions"] > 0 or r["logins"] > 0
    ]
    created = _ts(account["created_at"]).date()
    last_active = max(active_days) if active_days else created
    days_idle = max(0, (today - last_active).days)
    age_days = max(0, (today - created).days)

    inactivity = _clamp(days_idle / 14)
    declining = _clamp(1 - last7 / prev7) if prev7 > 0 else 0.0
    if age_days >= 3:
        avg = last14_actions / min(14, age_days)
        low_adoption = _clamp(1 - avg / plan["target_key_actions_per_day"])
    else:
        low_adoption = 0.0
    latest_seats = rows[-1]["seats"] if rows and rows[-1]["seats"] else account["seats"]
    seat_drop = _clamp((account["seats"] - latest_seats) / account["seats"]) if account["seats"] else 0.0

    return {
        "plan_prior": plan["prior_churn_3m"],
        "inactivity": inactivity,
        "declining_usage": declining,
        "low_adoption": low_adoption,
        "seat_drop": seat_drop,
    }


def score_features(f: dict) -> tuple[float, list[dict]]:
    w = COHORTS["weights"]
    parts = {
        "plan_prior": w["prior"] * f["plan_prior"],
        "inactivity": w["inactivity"] * f["inactivity"],
        "declining_usage": w["declining_usage"] * f["declining_usage"],
        "low_adoption": w["low_adoption"] * f["low_adoption"],
        "seat_drop": w["seat_drop"] * f["seat_drop"],
    }
    score = round(_clamp(sum(parts.values())), 3)
    drivers = sorted(
        ({"name": k, "contribution": round(v, 3)} for k, v in parts.items() if v > 0.01),
        key=lambda d: -d["contribution"],
    )[:3]
    return score, drivers


def run(store: Store, event: Event) -> WorkflowResult:
    payload = event.payload
    if event.event_type == "subscription.created":
        store.upsert_account(event.user_id, payload.get("plan", "starter"), int(payload.get("seats", 1)), event.timestamp)
    elif event.event_type == "usage.daily":
        if not store.get_account(event.user_id):
            store.upsert_account(event.user_id, payload.get("plan", "starter"), int(payload.get("seats", 1)), event.timestamp)
        store.upsert_usage(
            event.user_id,
            _ts(event.timestamp).date().isoformat(),
            int(payload.get("logins", 0)),
            int(payload.get("key_actions", 0)),
            int(payload.get("seats", 0)),
            payload.get("features") if isinstance(payload.get("features"), dict) else {},
        )

    account = store.get_account(event.user_id)
    features = compute_features(account, store.usage_rows(event.user_id), _ts(event.timestamp))
    score, drivers = score_features(features)
    text = llm.rationale(event.user_id, score, drivers)

    th = COHORTS["thresholds"]
    on_list = store.in_watchlist(event.user_id)
    actions: list[dict] = []
    if score > th["add_to_watchlist"]:
        store.set_watchlist(event.user_id, score, drivers, text, event.timestamp)
        decision = "watchlist_updated" if on_list else "added_to_watchlist"
        if not on_list:
            actions.append({"type": "add_to_watchlist", "user_id": event.user_id})
            actions.append({"type": "create_csm_task", "suggested_play": llm.suggested_play(drivers)})
    elif on_list and score < th["remove_from_watchlist"]:
        store.remove_watchlist(event.user_id)
        decision = "removed_from_watchlist"
        actions.append({"type": "remove_from_watchlist", "user_id": event.user_id})
    elif on_list:
        store.set_watchlist(event.user_id, score, drivers, text, event.timestamp)
        decision = "kept_on_watchlist"
    else:
        decision = "no_action"

    store.add_outcome(event.user_id, event.event_id, score, decision, text, actions, event.timestamp)
    return WorkflowResult(decision=decision, rationale=text, actions=actions, score=score)
