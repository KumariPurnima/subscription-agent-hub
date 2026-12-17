"""Workflow 2: cancellation, retention and win-back.

Triggers: subscription.cancel_requested, subscription.cancelled,
          winback.campaign_failed, subscription.reactivated
"""
from datetime import timedelta

from ..schemas import Event, WorkflowResult
from ..store import Store
from .common import action, finish, money_action, parse_ts

WORKFLOW = "retention"
MAX_DISCOUNT_PCT = 30
MAX_WINBACK_FAILURES = 3
REASONS = ("price", "missing_feature", "low_usage", "competitor", "support")
KEYWORDS = {
    "price": ("price", "expensive", "cost", "budget", "afford", "cheaper"),
    "missing_feature": ("missing", "feature", "integration", "doesn't support", "need export"),
    "low_usage": ("barely", "rarely", "don't use", "not using", "no time", "inactive"),
    "competitor": ("competitor", "switching", "another vendor", "alternative", "rival"),
    "support": ("support", "ticket", "no response", "never responded", "bug", "broken"),
}


def favorite_features(store: Store, user_id: str) -> list[str]:
    totals: dict[str, int] = {}
    for row in store.usage_rows(user_id):
        for name, count in row["features"].items():
            totals[name] = totals.get(name, 0) + int(count)
    ranked = sorted(totals.items(), key=lambda kv: (-kv[1], kv[0]))
    return [name for name, count in ranked if count > 0][:3]


def recent_activity(store: Store, user_id: str, as_of) -> dict:
    cutoff = (as_of - timedelta(days=30)).date().isoformat()
    rows = [r for r in store.usage_rows(user_id) if r["day"] >= cutoff]
    return {
        "key_actions_30d": sum(r["key_actions"] for r in rows),
        "active_days_30d": sum(1 for r in rows if r["key_actions"] > 0 or r["logins"] > 0),
    }


def classify_reason(text: str, activity: dict) -> str:
    text = (text or "").lower()
    scores = {r: sum(1 for k in KEYWORDS[r] if k in text) for r in REASONS}
    if max(scores.values()) > 0:
        return max(REASONS, key=lambda r: (scores[r], -REASONS.index(r)))
    return "low_usage" if activity["active_days_30d"] <= 2 else "price"


def choose_offer(reason: str, features: list[str]) -> dict:
    if reason == "price":
        return money_action("discount_offer", MAX_DISCOUNT_PCT, MAX_DISCOUNT_PCT, "percent",
                            duration_months=3, note="Capped retention discount")
    if reason == "low_usage":
        return action("pause_offer", months=1, note="Pause while onboarding is completed")
    if reason == "missing_feature":
        return action("feature_help", favorite_features=features, note="Roadmap call and workaround")
    if reason == "competitor":
        return action("downgrade_offer", target_plan="starter", note="Lower-cost plan instead of leaving")
    return action("support_escalation", priority="high", note="Escalate open support issues")


def run(store: Store, event: Event) -> WorkflowResult:
    state = store.get_state(WORKFLOW, event.user_id)
    et = event.event_type
    if et == "subscription.cancel_requested":
        as_of = parse_ts(event.timestamp)
        activity = recent_activity(store, event.user_id, as_of)
        features = favorite_features(store, event.user_id)
        reason = classify_reason(event.payload.get("reason_text", ""), activity)
        offer = choose_offer(reason, features)
        store.set_state(WORKFLOW, event.user_id,
                        {"status": "retention_offered", "cancel_reason": reason, "winback_failures": 0},
                        event.timestamp)
        text = (f"Reason: {reason}. Favorite features: {', '.join(features) or 'none recorded'}. "
                f"Offer: {offer['type']}.")
        return finish(store, event, WORKFLOW, "retention_offer_recommended", text,
                      [offer, action("show_offer_in_cancel_flow", reason=reason)])
    if et == "subscription.cancelled":
        state.update({"status": "winback_enrolled", "winback_failures": 0, "cancelled_at": event.timestamp})
        store.set_state(WORKFLOW, event.user_id, state, event.timestamp)
        return finish(store, event, WORKFLOW, "enrolled_in_winback",
                      f"Offer declined. Enrolled in win-back (max {MAX_WINBACK_FAILURES} campaigns).",
                      [action("enroll_winback_campaign", campaign="winback-1")])
    if et == "winback.campaign_failed":
        failures = min(MAX_WINBACK_FAILURES, int(state.get("winback_failures", 0)) + 1)
        if failures >= MAX_WINBACK_FAILURES:
            state.update({"status": "unable_to_convert", "winback_failures": failures})
            store.set_state(WORKFLOW, event.user_id, state, event.timestamp)
            return finish(store, event, WORKFLOW, "unable_to_convert",
                          f"{failures} win-back campaigns failed. Marked unable to convert; outreach suppressed.",
                          [action("suppress_outreach")], 1.0)
        state.update({"status": "winback_enrolled", "winback_failures": failures})
        store.set_state(WORKFLOW, event.user_id, state, event.timestamp)
        return finish(store, event, WORKFLOW, "winback_retry_recommended",
                      f"Win-back failure {failures} of {MAX_WINBACK_FAILURES}. Try the next campaign.",
                      [action("enroll_winback_campaign", campaign=f"winback-{failures + 1}")],
                      round(failures / MAX_WINBACK_FAILURES, 2))
    if et == "subscription.reactivated":
        store.clear_state(WORKFLOW, event.user_id)
        return finish(store, event, WORKFLOW, "reactivated",
                      "Customer is back. Win-back state cleared.",
                      [action("send_message", template="welcome_back")])
    return finish(store, event, WORKFLOW, "ignored", f"No retention handling for {et}.")
