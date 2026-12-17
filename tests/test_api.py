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
    assert "Subscription Agent Hub" in page.text


def test_seed_runs_all_workflows_and_is_idempotent(client):
    first = client.post("/demo/seed").json()
    assert first["new"] == first["posted"] > 600
    again = client.post("/demo/seed").json()
    assert again["new"] == 0 and again["duplicates"] == first["posted"]
    summary = client.get("/api/summary").json()
    assert set(summary) == {"churn_risk", "retention", "dunning", "trial_conversion", "upsell", "refund_triage"}
    assert client.get("/watchlist").json()["count"] == 10


def test_outcomes_endpoint_filters_by_workflow(client):
    client.post("/demo/seed")
    rows = client.get("/outcomes?workflow=dunning&limit=5").json()["outcomes"]
    assert rows and all(r["workflow"] == "dunning" for r in rows)
    assert any(r["needs_approval"] for r in client.get("/outcomes?workflow=dunning&limit=50").json()["outcomes"])


def test_every_ui_page_renders(client):
    client.post("/demo/seed")
    for slug in ["churn-risk", "retention", "payment-recovery", "trial-to-paid", "upsell", "refund-triage"]:
        r = client.get(f"/workflows/{slug}")
        assert r.status_code == 200 and "Fire an event" in r.text
    assert client.get("/workflows/unknown").status_code == 404


def test_money_actions_are_never_executed(client):
    client.post("/demo/seed")
    for r in client.get("/outcomes?limit=500").json()["outcomes"]:
        for a in r["actions"]:
            assert a.get("executed", False) is False
            if "cap" in a:
                assert a["amount"] <= a["cap"] and a["requires_approval"] is True
