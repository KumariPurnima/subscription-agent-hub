from app.router import REGISTRY


def test_churn_workflow_registered_for_both_triggers():
    assert "subscription.created" in REGISTRY
    assert "usage.daily" in REGISTRY
