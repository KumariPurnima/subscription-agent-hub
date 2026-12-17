"""Workflow 4: trial to paid conversion.

Triggers: trial.started, trial.checkpoint (day_3, day_7, pre_end)
"""
from ..schemas import Event, WorkflowResult
from ..store import Store
from .common import action, finish, money_action

WORKFLOW = "trial_conversion"
WEIGHTS = {"first_key_action": 0.4, "team_invite": 0.3, "integration": 0.3}
CHECKPOINT_DAYS = {"day_3": 3, "day_7": 7}


def activation_score(milestones: dict) -> float:
    return round(sum(w for name, w in WEIGHTS.items() if milestones.get(name)), 2)


def next_milestone(milestones: dict) -> str | None:
    return next((name for name in WEIGHTS if not milestones.get(name)), None)


def fit_plan(key_actions: int, days: int) -> str:
    per_day = key_actions / max(1, days)
    return "starter" if per_day <= 2 else "pro" if per_day <= 5 else "team"


def run(store: Store, event: Event) -> WorkflowResult:
    state = store.get_state(WORKFLOW, event.user_id)
    p = event.payload
    if event.event_type == "trial.started":
        state = {"plan": p.get("plan", "pro"), "trial_days": int(p.get("trial_days", 14)),
                 "company_size": int(p.get("company_size", 1)), "seats": int(p.get("seats", 1)),
                 "extension_used": False}
        store.set_state(WORKFLOW, event.user_id, state, event.timestamp)
        return finish(store, event, WORKFLOW, "trial_tracking_started",
                      f"Tracking {state['trial_days']}-day trial. Checkpoints at day 3, day 7 and 2 days before the end.",
                      [action("send_message", template="trial_welcome")])
    if event.event_type != "trial.checkpoint":
        return finish(store, event, WORKFLOW, "ignored", f"No trial handling for {event.event_type}.")

    checkpoint = p.get("checkpoint", "day_3")
    milestones = p.get("milestones", {})
    score = activation_score(milestones)
    trial_days = state.get("trial_days", 14)
    elapsed = CHECKPOINT_DAYS.get(checkpoint, max(1, trial_days - 2))
    plan = fit_plan(int(p.get("key_actions", 0)), elapsed)
    company = state.get("company_size", int(p.get("company_size", 1)))
    seats = state.get("seats", int(p.get("seats", 1)))
    high_intent = score >= 0.7 and (company >= 50 or seats >= 5)
    missing = next_milestone(milestones)
    actions: list[dict] = []

    if high_intent:
        decision = "high_intent_sales_lead"
        actions.append(action("flag_sales_lead", company_size=company, seats=seats, activation=score))
        if checkpoint != "day_3":
            actions.append(action("conversion_offer", plan=plan))
    elif checkpoint == "pre_end":
        if score >= 0.6:
            decision = "conversion_offer"
            actions.append(action("conversion_offer", plan=plan))
        elif score >= 0.4:
            decision = "conversion_offer_with_discount"
            actions += [action("conversion_offer", plan=plan),
                        money_action("discount_offer", 10, 10, "percent", duration_months=1)]
        elif not state.get("extension_used"):
            decision = "extension_offered"
            actions.append(action("extension_offer", days=7))
            state["extension_used"] = True
        else:
            decision = "likely_to_lapse"
            actions.append(action("send_message", template="trial_last_call"))
    elif score < 0.4:
        decision = "nudge_sent"
        actions.append(action("send_nudge", next_milestone=missing))
    else:
        decision = "on_track"
        actions.append(action("send_message", template="trial_tip", next_milestone=missing))

    state.update({"last_checkpoint": checkpoint, "activation": score})
    store.set_state(WORKFLOW, event.user_id, state, event.timestamp)
    text = (f"{checkpoint}: activation {score:.2f}, next milestone {missing or 'none'}, "
            f"fit plan {plan}. Decision: {decision}.")
    return finish(store, event, WORKFLOW, decision, text, actions, score)
