from .helpers import send


def cross(store, user, plan, used, limit, elapsed):
    return send(store, "usage.threshold_crossed", user,
                {"plan": plan, "used": used, "limit": limit, "days_elapsed": elapsed, "days_in_period": 30})


def test_on_track_usage_is_only_monitored(store):
    assert cross(store, "u", "starter", 3000, 10000, 15).decision == "monitor"


def test_upgrade_recommended_when_cheaper_than_overage(store):
    r = cross(store, "u", "starter", 9500, 10000, 10)
    assert r.decision == "upgrade_recommended"
    offer = r.actions[0]
    assert offer["to_plan"] == "pro" and offer["amount"] == 60.0
    assert offer["requires_approval"] is True and offer["executed"] is False


def test_overage_cheaper_than_upgrade(store):
    assert cross(store, "u", "pro", 85000, 100000, 20).decision == "overage_cheaper"


def test_beyond_top_plan_goes_to_sales(store):
    assert cross(store, "u", "team", 900000, 1000000, 20).decision == "contact_sales"


def test_unknown_plan_defaults_to_starter(store):
    assert cross(store, "u", "mystery", 9500, 10000, 10).decision == "upgrade_recommended"
