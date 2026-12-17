from .helpers import send

FULL = {"first_key_action": True, "team_invite": True, "integration": True}
TWO = {"first_key_action": True, "team_invite": True, "integration": False}
ONE = {"first_key_action": True, "team_invite": False, "integration": False}
NONE = {"first_key_action": False, "team_invite": False, "integration": False}


def start(store, user, company=10, seats=1):
    send(store, "trial.started", user, {"plan": "pro", "trial_days": 14, "company_size": company, "seats": seats})


def cp(store, user, checkpoint, milestones, actions=10):
    return send(store, "trial.checkpoint", user, {"checkpoint": checkpoint, "milestones": milestones,
                                                   "key_actions": actions})


def test_stalled_trial_gets_nudge_for_next_milestone(store):
    start(store, "u")
    r = cp(store, "u", "day_3", NONE, 0)
    assert r.decision == "nudge_sent"
    assert r.actions[0]["next_milestone"] == "first_key_action"


def test_high_intent_large_team_flagged_to_sales(store):
    start(store, "u", company=200, seats=8)
    r = cp(store, "u", "day_7", FULL, 90)
    assert r.decision == "high_intent_sales_lead"
    assert any(a["type"] == "flag_sales_lead" for a in r.actions)


def test_small_but_activated_trial_gets_conversion_offer_not_sales(store):
    start(store, "u", company=3, seats=1)
    r = cp(store, "u", "pre_end", TWO, 70)
    assert r.decision == "conversion_offer"
    assert not any(a["type"] == "flag_sales_lead" for a in r.actions)


def test_mid_activation_gets_capped_discount(store):
    start(store, "u")
    r = cp(store, "u", "pre_end", ONE, 35)
    assert r.decision == "conversion_offer_with_discount"
    disc = next(a for a in r.actions if a["type"] == "discount_offer")
    assert disc["amount"] <= 10 and disc["requires_approval"] is True


def test_low_activation_gets_one_extension_then_last_call(store):
    start(store, "u")
    assert cp(store, "u", "pre_end", NONE, 1).decision == "extension_offered"
    assert cp(store, "u", "pre_end", NONE, 1).decision == "likely_to_lapse"


def test_plan_fit_follows_usage(store):
    start(store, "u")
    r = cp(store, "u", "pre_end", TWO, 120)
    assert next(a for a in r.actions if a["type"] == "conversion_offer")["plan"] == "team"
