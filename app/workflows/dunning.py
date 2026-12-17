"""Workflow 3: payment failure recovery (dunning).

Triggers: invoice.payment_failed, invoice.payment_succeeded
"""
from ..schemas import Event, WorkflowResult
from ..store import Store
from .common import action, finish, money_action

WORKFLOW = "dunning"
POLICY = {
    "card_expired": {"retry_in_days": None, "template": "update_card"},
    "insufficient_funds": {"retry_in_days": 3, "template": "insufficient_funds"},
    "bank_declined": {"retry_in_days": 1, "template": "contact_bank"},
}
DEFAULT_POLICY = {"retry_in_days": 2, "template": "generic_failure"}
HIGH_VALUE = 500
ESCALATE_AFTER = 3
SUSPEND_AFTER = 4


def run(store: Store, event: Event) -> WorkflowResult:
    state = store.get_state(WORKFLOW, event.user_id)
    if event.event_type == "invoice.payment_succeeded":
        if state:
            store.clear_state(WORKFLOW, event.user_id)
            return finish(store, event, WORKFLOW, "recovered",
                          f"Payment succeeded after {state.get('attempts', 0)} failed attempt(s).",
                          [action("send_message", template="payment_recovered")])
        return finish(store, event, WORKFLOW, "no_action", "Payment succeeded; nothing to recover.")

    code = str(event.payload.get("failure_code", "unknown"))
    amount = float(event.payload.get("amount", 0))
    policy = POLICY.get(code, DEFAULT_POLICY)
    attempts = int(state.get("attempts", 0)) + 1
    store.set_state(WORKFLOW, event.user_id, {"attempts": attempts, "failure_code": code, "amount": amount},
                    event.timestamp)

    actions = [action("send_message", template=policy["template"])]
    if policy["retry_in_days"] is None:
        actions.append(action("await_card_update", note="Retry only after the customer updates the card"))
    else:
        actions.append(money_action("retry_charge", amount, amount, retry_in_days=policy["retry_in_days"]))
    decision = "retry_scheduled" if policy["retry_in_days"] is not None else "awaiting_card_update"

    reasons = []
    if attempts >= ESCALATE_AFTER:
        reasons.append(f"{attempts} failed attempts")
    if amount >= HIGH_VALUE:
        reasons.append(f"high-value invoice (${amount:,.0f})")
    if reasons:
        actions.append(action("escalate_to_human", requires_approval=False, reason="; ".join(reasons)))
        decision = "escalated_to_human"
    if attempts >= SUSPEND_AFTER:
        actions.append(action("suspend_after_grace", requires_approval=True, grace_days=7))
        decision = "suspension_recommended"

    text = f"Failure '{code}', attempt {attempts}. Decision: {decision}."
    return finish(store, event, WORKFLOW, decision, text, actions, round(min(1.0, attempts / SUSPEND_AFTER), 2))
