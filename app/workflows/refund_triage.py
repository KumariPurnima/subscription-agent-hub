"""Workflow 6: refund and dispute triage.

Triggers: refund.requested, dispute.opened
"""
from ..schemas import Event, WorkflowResult
from ..store import Store
from .common import action, finish, money_action

WORKFLOW = "refund_triage"
POLICY_DAYS = 30
AUTO_APPROVE_MAX = 25.0
AUTO_APPROVE_MAX_RISK = 0.3


def abuse_risk(prior_refunds: int, usage_actions: int, amount: float) -> float:
    risk = min(0.5, 0.25 * prior_refunds)
    if usage_actions >= 50:
        risk += 0.3
    if amount > 200:
        risk += 0.2
    return round(min(1.0, risk), 2)


def run(store: Store, event: Event) -> WorkflowResult:
    p = event.payload
    amount = float(p.get("amount", 0))
    state = store.get_state(WORKFLOW, event.user_id)

    if event.event_type == "dispute.opened":
        store.set_state(WORKFLOW, event.user_id, {**state, "open_dispute": True}, event.timestamp)
        return finish(store, event, WORKFLOW, "route_to_human_dispute",
                      f"Chargeback dispute for ${amount:,.2f} ({p.get('reason', 'no reason given')}). Evidence needed.",
                      [action("route_to_human", priority="urgent", reason="dispute"),
                       action("assemble_evidence", items=["invoices", "usage_history", "terms_acceptance"])], 1.0)
    if event.event_type != "refund.requested":
        return finish(store, event, WORKFLOW, "ignored", f"No refund handling for {event.event_type}.")

    days = int(p.get("days_since_purchase", 0))
    usage_actions = int(p.get("usage_key_actions", 0))
    prior = max(int(p.get("prior_refunds", 0)), int(state.get("refund_count", 0)))
    risk = abuse_risk(prior, usage_actions, amount)
    store.set_state(WORKFLOW, event.user_id, {**state, "refund_count": prior + 1}, event.timestamp)
    facts = (f"${amount:,.2f} refund, {days} days after purchase, {usage_actions} key actions, "
             f"{prior} prior refund(s), abuse risk {risk:.2f}")

    if days > POLICY_DAYS:
        return finish(store, event, WORKFLOW, "route_to_human_outside_policy",
                      f"{facts}. Outside the {POLICY_DAYS}-day policy.",
                      [action("route_to_human", summary=facts, reason="outside refund window")], risk)
    if amount <= AUTO_APPROVE_MAX and risk < AUTO_APPROVE_MAX_RISK:
        return finish(store, event, WORKFLOW, "auto_approve_recommended",
                      f"{facts}. Low value and low risk.",
                      [money_action("refund", amount, AUTO_APPROVE_MAX, auto_approve_eligible=True)], risk)
    return finish(store, event, WORKFLOW, "route_to_human",
                  f"{facts}. Needs a person to review.",
                  [action("route_to_human", summary=facts, reason="value or risk above auto-approve limits"),
                   money_action("refund", amount, amount, auto_approve_eligible=False)], risk)
