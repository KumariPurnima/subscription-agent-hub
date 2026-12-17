from .helpers import send


def refund(store, user, amount, days=5, usage=3, prior=0):
    return send(store, "refund.requested", user, {"amount": amount, "days_since_purchase": days,
                                                   "usage_key_actions": usage, "prior_refunds": prior})


def test_small_low_risk_refund_recommended_for_auto_approval(store):
    r = refund(store, "u", 19)
    assert r.decision == "auto_approve_recommended"
    a = r.actions[0]
    assert a["type"] == "refund" and a["auto_approve_eligible"] is True
    assert a["requires_approval"] is True and a["executed"] is False and a["cap"] == 25


def test_larger_refund_goes_to_a_person(store):
    r = refund(store, "u", 120)
    assert r.decision == "route_to_human"
    assert any(a["type"] == "route_to_human" for a in r.actions)
    assert next(a for a in r.actions if a["type"] == "refund")["auto_approve_eligible"] is False


def test_repeat_refunders_are_not_auto_approved(store):
    assert refund(store, "u", 20, prior=2).decision == "route_to_human"


def test_refunds_are_counted_across_requests(store):
    assert refund(store, "u", 10).decision == "auto_approve_recommended"
    assert refund(store, "u", 10).decision == "auto_approve_recommended"
    assert refund(store, "u", 10).decision == "route_to_human"  # two prior refunds now on record


def test_outside_policy_window(store):
    assert refund(store, "u", 40, days=45).decision == "route_to_human_outside_policy"


def test_dispute_is_urgent_and_never_auto_handled(store):
    r = send(store, "dispute.opened", "u", {"amount": 300, "reason": "Unrecognized charge"})
    assert r.decision == "route_to_human_dispute"
    assert r.actions[0]["priority"] == "urgent"
