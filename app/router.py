"""Event router: maps event_type to a workflow handler.

Add retention / dunning / trial-conversion later by registering more handlers here.
"""
from collections.abc import Callable

from .schemas import Event, WorkflowResult
from .store import Store
from .workflows import churn_risk

Handler = Callable[[Store, Event], WorkflowResult]

REGISTRY: dict[str, Handler] = {
    "subscription.created": churn_risk.run,
    "usage.daily": churn_risk.run,
}


def dispatch(store: Store, event: Event) -> WorkflowResult:
    cached = store.get_event_result(event.event_id)
    if cached is not None:
        cached["duplicate"] = True
        return WorkflowResult(**cached)
    handler = REGISTRY.get(event.event_type)
    if handler is None:
        result = WorkflowResult(decision="ignored", rationale=f"No workflow for {event.event_type}")
    else:
        result = handler(store, event)
    store.save_event(event, result.model_dump())
    return result
