"""Workflow 5: upsell on usage limits.

Trigger: usage.threshold_crossed
"""
from ..schemas import Event, WorkflowResult
from ..store import Store
from .common import action, finish, money_action

WORKFLOW = "upsell"
PLANS = {
    "starter": {"limit": 10_000, "price": 20.0, "overage_rate": 0.004},
    "pro": {"limit": 100_000, "price": 80.0, "overage_rate": 0.0008},
    "team": {"limit": 1_000_000, "price": 300.0, "overage_rate": 0.0004},
}
ORDER = ["starter", "pro", "team"]


def run(store: Store, event: Event) -> WorkflowResult:
    if event.event_type != "usage.threshold_crossed":
        return finish(store, event, WORKFLOW, "ignored", f"No upsell handling for {event.event_type}.")
    p = event.payload
    plan = p.get("plan", "starter") if p.get("plan") in PLANS else "starter"
    cfg = PLANS[plan]
    used = float(p.get("used", 0))
    limit = float(p.get("limit", cfg["limit"]))
    elapsed = max(1.0, float(p.get("days_elapsed", 1)))
    period = max(elapsed, float(p.get("days_in_period", 30)))
    rate = used / elapsed
    projected = rate * period
    days_to_limit = None if used >= limit or rate <= 0 else round((limit - used) / rate, 1)
    overage_cost = round(max(0.0, projected - limit) * cfg["overage_rate"], 2)
    score = round(min(1.0, projected / limit), 3)
    facts = (f"{plan}: used {used:,.0f} of {limit:,.0f} ({elapsed:.0f} of {period:.0f} days), "
             f"projected {projected:,.0f}, overage cost ${overage_cost:,.2f}")

    state = {"projected": round(projected), "overage_cost": overage_cost}
    store.set_state(WORKFLOW, event.user_id, state, event.timestamp)

    if projected <= limit:
        return finish(store, event, WORKFLOW, "monitor", f"{facts}. On track to stay within the limit.",
                      [action("watch_usage")], score)
    idx = ORDER.index(plan)
    target = next((n for n in ORDER[idx + 1:] if PLANS[n]["limit"] >= projected), None)
    if target is None:
        return finish(store, event, WORKFLOW, "contact_sales",
                      f"{facts}. Beyond the largest self-serve plan.",
                      [action("route_to_sales", reason="Projected usage exceeds the top plan")], score)
    delta = round(PLANS[target]["price"] - cfg["price"], 2)
    if delta < overage_cost:
        return finish(store, event, WORKFLOW, "upgrade_recommended",
                      f"{facts}. Upgrading to {target} (+${delta:,.2f}/mo) is cheaper than overage.",
                      [money_action("upgrade_offer", delta, delta, from_plan=plan, to_plan=target,
                                    monthly_savings=round(overage_cost - delta, 2)),
                       action("send_message", template="upgrade_offer")], score)
    return finish(store, event, WORKFLOW, "overage_cheaper",
                  f"{facts}. Overage costs less than upgrading to {target} (+${delta:,.2f}/mo).",
                  [action("send_message", template="usage_heads_up", projected_overage=overage_cost)], score)
