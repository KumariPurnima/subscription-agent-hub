"""Malformed payloads must produce HTTP 422 (never 500) and leave no partial state."""
import pytest

BAD = [
    ("usage.daily", {"key_actions": "x"}),
    ("subscription.created", {"seats": "many"}),
    ("invoice.payment_failed", {"amount": "abc"}),
    ("invoice.payment_failed", {"amount": -5}),
    ("trial.checkpoint", {"milestones": "nope"}),
    ("usage.threshold_crossed", {"limit": 0, "used": 5}),
    ("usage.threshold_crossed", {"used": "x"}),
    ("refund.requested", {"amount": -10}),
    ("refund.requested", {"amount": 10, "days_since_purchase": "soon"}),
]


def body(etype, payload, eid="e1", ts="2026-11-03T09:00:00Z"):
    return {"event_id": eid, "event_type": etype, "user_id": "u1", "timestamp": ts, "payload": payload}


@pytest.mark.parametrize(("etype", "payload"), BAD)
def test_bad_payload_is_422_not_500(client, etype, payload):
    # an existing account/trial makes every handler path reachable
    client.post("/events", json=body("subscription.created", {"plan": "pro", "seats": 3}, eid="seed1"))
    client.post("/events", json=body("trial.started", {"plan": "pro"}, eid="seed2"))
    r = client.post("/events", json=body(etype, payload))
    assert r.status_code == 422, r.text


def test_bad_timestamp_rejected(client):
    assert client.post("/events", json=body("usage.daily", {}, ts="yesterday")).status_code == 422


def test_timezone_offset_timestamp_accepted(client):
    r = client.post("/events", json=body("usage.daily", {"logins": 1}, ts="2026-11-03T09:00:00+02:00"))
    assert r.status_code == 200


def test_empty_ids_rejected(client):
    assert client.post("/events", json=body("usage.daily", {}, eid="  ")).status_code == 422


def test_failed_event_leaves_no_state_and_can_be_retried(client):
    start = body("trial.started", {"plan": "pro"}, eid="s1")
    assert client.post("/events", json=start).status_code == 200
    before = client.get("/api/summary").json()
    bad = body("invoice.payment_failed", {"amount": "abc"}, eid="bad1")
    assert client.post("/events", json=bad).status_code == 422
    assert client.get("/api/summary").json() == before
    fixed = body("invoice.payment_failed", {"amount": 20}, eid="bad1")
    r = client.post("/events", json=fixed)
    assert r.status_code == 200 and r.json()["duplicate"] is False


def test_concurrent_duplicates_run_once(store):
    from concurrent.futures import ThreadPoolExecutor

    from app.router import dispatch
    from app.schemas import Event

    ev = Event(event_id="dup", event_type="invoice.payment_failed", user_id="u9",
               timestamp="2026-11-03T09:00:00Z", payload={"amount": 20, "failure_code": "card_declined"})
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda _: dispatch(store, ev), range(8)))
    assert sum(1 for r in results if not r.duplicate) == 1
    assert store.outcome_count("u9") == 1
