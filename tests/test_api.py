def body(eid="e1", etype="subscription.created", user="u1", payload=None):
    return {"event_id": eid, "event_type": etype, "user_id": user,
            "timestamp": "2026-11-01T09:00:00Z", "payload": payload or {"plan": "pro", "seats": 1}}


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_event_is_idempotent(client):
    first = client.post("/events", json=body()).json()
    again = client.post("/events", json=body()).json()
    assert first["duplicate"] is False
    assert again["duplicate"] is True
    assert again["decision"] == first["decision"]


def test_unknown_event_type_ignored(client):
    r = client.post("/events", json=body(eid="x", etype="invoice.paid")).json()
    assert r["decision"] == "ignored"


def test_invalid_event_rejected(client):
    assert client.post("/events", json={"event_id": "x"}).status_code == 422


def test_dashboard_and_watchlist_render(client):
    assert client.get("/watchlist").json()["count"] == 0
    page = client.get("/")
    assert page.status_code == 200
    assert "Churn watchlist" in page.text
