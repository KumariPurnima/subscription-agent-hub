from datetime import datetime, timedelta

from app.schemas import Event
from app.workflows import churn_risk

START = datetime(2026, 11, 1, 9, 0, 0)


def ev(eid, etype, user, ts, payload):
    return Event(event_id=eid, event_type=etype, user_id=user, timestamp=ts.isoformat() + "Z", payload=payload)


def feed(store, user, plan, actions_by_day, seats=1):
    churn_risk.run(store, ev(f"{user}-c", "subscription.created", user, START, {"plan": plan, "seats": seats}))
    result = None
    for day, actions in enumerate(actions_by_day):
        result = churn_risk.run(
            store,
            ev(f"{user}-d{day}", "usage.daily", user, START + timedelta(days=day, hours=3),
               {"logins": 1 if actions else 0, "key_actions": actions, "seats": seats}),
        )
    return result


def test_new_signup_not_flagged(store):
    r = churn_risk.run(store, ev("a-c", "subscription.created", "a", START, {"plan": "pro", "seats": 1}))
    assert r.decision == "no_action"
    assert r.score < 0.6


def test_healthy_user_not_on_watchlist(store):
    feed(store, "healthy", "pro", [6] * 30)
    assert not store.in_watchlist("healthy")


def test_dormant_user_added_to_watchlist(store):
    r = feed(store, "dormant", "starter", [2, 2, 1, 1, 1] + [0] * 25)
    assert store.in_watchlist("dormant")
    assert r.score > 0.6
    assert any(d["name"] == "inactivity" for d in store.watchlist()[0]["drivers"])


def test_watchlist_add_action_emitted_once(store):
    churn_risk.run(store, ev("d-c", "subscription.created", "d", START, {"plan": "starter", "seats": 1}))
    adds = 0
    for day, actions in enumerate([2, 2, 1, 1, 1] + [0] * 25):
        r = churn_risk.run(
            store,
            ev(f"d-d{day}", "usage.daily", "d", START + timedelta(days=day, hours=3),
               {"logins": 1 if actions else 0, "key_actions": actions, "seats": 1}),
        )
        adds += sum(1 for a in r.actions if a["type"] == "add_to_watchlist")
    assert adds == 1


def test_user_removed_when_usage_recovers(store):
    feed(store, "u", "starter", [2, 2, 1, 1, 1] + [0] * 25)
    assert store.in_watchlist("u")
    last = None
    for day in range(30, 50):
        last = churn_risk.run(
            store,
            ev(f"u-r{day}", "usage.daily", "u", START + timedelta(days=day, hours=3),
               {"logins": 1, "key_actions": 6, "seats": 1}),
        )
    assert not store.in_watchlist("u")
    assert last.score < 0.4


def test_seat_drop_is_a_driver(store):
    churn_risk.run(store, ev("t-c", "subscription.created", "t", START, {"plan": "team", "seats": 5}))
    acct = store.get_account("t")
    rows = [{"day": (START + timedelta(days=i)).date().isoformat(), "logins": 1, "key_actions": 10, "seats": 2}
            for i in range(14)]
    f = churn_risk.compute_features(acct, rows, START + timedelta(days=13))
    assert f["seat_drop"] == 0.6
