from .helpers import money_actions, send


def seed_usage(store, user):
    for day in range(5):
        send(store, "usage.daily", user,
             {"logins": 1, "key_actions": 4, "seats": 1, "features": {"reports": 5, "exports": 1}}, day=day)


def test_price_reason_gets_capped_discount_needing_approval(store):
    seed_usage(store, "u")
    r = send(store, "subscription.cancel_requested", "u", {"reason_text": "It is too expensive"}, day=6)
    assert r.decision == "retention_offer_recommended"
    offer = r.actions[0]
    assert offer["type"] == "discount_offer"
    assert offer["amount"] <= 30 and offer["cap"] == 30
    assert offer["requires_approval"] is True and offer["executed"] is False


def test_favorite_features_ranked_by_usage(store):
    seed_usage(store, "u")
    r = send(store, "subscription.cancel_requested", "u", {"reason_text": "Missing an integration"}, day=6)
    assert r.actions[0]["type"] == "feature_help"
    assert r.actions[0]["favorite_features"][0] == "reports"


def test_reason_classification(store):
    cases = {"switching to another vendor": "downgrade_offer", "support never responded": "support_escalation",
             "we barely use it": "pause_offer"}
    for i, (text, expected) in enumerate(cases.items()):
        r = send(store, "subscription.cancel_requested", f"c{i}", {"reason_text": text})
        assert r.actions[0]["type"] == expected


def test_no_text_and_no_usage_falls_back_to_low_usage(store):
    r = send(store, "subscription.cancel_requested", "quiet", {})
    assert r.actions[0]["type"] == "pause_offer"


def test_three_failed_winbacks_mark_unable_to_convert(store):
    send(store, "subscription.cancel_requested", "w", {"reason_text": "price"})
    assert send(store, "subscription.cancelled", "w").decision == "enrolled_in_winback"
    assert send(store, "winback.campaign_failed", "w").decision == "winback_retry_recommended"
    assert send(store, "winback.campaign_failed", "w").decision == "winback_retry_recommended"
    last = send(store, "winback.campaign_failed", "w")
    assert last.decision == "unable_to_convert"
    assert any(a["type"] == "suppress_outreach" for a in last.actions)
    # stays capped on further failures
    assert send(store, "winback.campaign_failed", "w").decision == "unable_to_convert"


def test_reactivation_clears_state(store):
    send(store, "subscription.cancelled", "r")
    send(store, "winback.campaign_failed", "r")
    assert send(store, "subscription.reactivated", "r").decision == "reactivated"
    assert store.get_state("retention", "r") == {}
    assert send(store, "winback.campaign_failed", "r").decision == "winback_retry_recommended"
