from app.catalog import WORKFLOWS
from app.router import REGISTRY


def test_every_catalog_event_is_routed():
    for wf in WORKFLOWS:
        for ev in wf["events"]:
            assert ev["type"] in REGISTRY, ev["type"]


def test_all_six_workflows_registered():
    modules = {fn.__module__.rsplit(".", 1)[-1] for fn in REGISTRY.values()}
    assert modules == {"churn_risk", "retention", "dunning", "trial_conversion", "upsell", "refund_triage"}
