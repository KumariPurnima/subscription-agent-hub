"""Event router: maps event_type to a workflow handler.

To add a workflow, write a handler `run(store, event) -> WorkflowResult` and register its events here.
"""
from collections.abc import Callable

from .schemas import Event, WorkflowResult
from .store import Store
from .workflows import (
    churn_risk,
    dunning,
    refund_triage,
    retention,
    trial_conversion,
    upsell,
)

Handler = Callable[[Store, Event], WorkflowResult]

REGISTRY: dict[str, Handler] = {
    # 1. churn risk
    "subscription.created": churn_risk.run,
    "usage.daily": churn_risk.run,
    # 2. retention and win-back
    "subscription.cancel_requested": retention.run,
    "subscription.cancelled": retention.run,
    "winback.campaign_failed": retention.run,
    "subscription.reactivated": retention.run,
    # 3. payment recovery
    "invoice.payment_failed": dunning.run,
    "invoice.payment_succeeded": dunning.run,
    # 4. trial to paid
    "trial.started": trial_conversion.run,
    "trial.checkpoint": trial_conversion.run,
    # 5. upsell
    "usage.threshold_crossed": upsell.run,
    # 6. refund triage
    "refund.requested": refund_triage.run,
    "dispute.opened": refund_triage.run,
}


class InvalidEvent(ValueError):
    """The event payload could not be processed. Surfaced to clients as HTTP 422."""


_BAD_INPUT = (ValueError, TypeError, KeyError, AttributeError, ArithmeticError)


def dispatch(store: Store, event: Event) -> WorkflowResult:
    # One transaction: the duplicate check, the handler's writes and the stored result commit
    # together, so concurrent duplicates cannot both run and a failing handler leaves no partial state.
    with store.atomic():
        cached = store.get_event_result(event.event_id)
        if cached is not None:
            cached["duplicate"] = True
            return WorkflowResult(**cached)
        handler = REGISTRY.get(event.event_type)
        if handler is None:
            result = WorkflowResult(decision="ignored", rationale=f"No workflow for {event.event_type}")
        else:
            try:
                result = handler(store, event)
            except _BAD_INPUT as exc:
                raise InvalidEvent(f"Invalid payload for {event.event_type}: {exc!r}") from exc
        store.save_event(event, result.model_dump())
        return result
