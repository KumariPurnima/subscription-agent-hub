from .helpers import money_actions, send


def fail(store, user, code="insufficient_funds", amount=80, day=0):
    return send(store, "invoice.payment_failed", user, {"failure_code": code, "amount": amount}, day=day)


def test_expired_card_waits_for_update_instead_of_retrying(store):
    r = fail(store, "u", "card_expired")
    assert r.decision == "awaiting_card_update"
    assert not money_actions(r)


def test_retry_is_a_capped_money_action_needing_approval(store):
    r = fail(store, "u", "insufficient_funds")
    assert r.decision == "retry_scheduled"
    retry = money_actions(r)[0]
    assert retry["type"] == "retry_charge" and retry["retry_in_days"] == 3
    assert retry["requires_approval"] is True and retry["executed"] is False


def test_bank_declined_retries_next_day(store):
    assert money_actions(fail(store, "u", "bank_declined"))[0]["retry_in_days"] == 1


def test_escalates_after_three_failures(store):
    assert fail(store, "u").decision == "retry_scheduled"
    assert fail(store, "u").decision == "retry_scheduled"
    r = fail(store, "u")
    assert r.decision == "escalated_to_human"
    assert any(a["type"] == "escalate_to_human" for a in r.actions)


def test_high_value_escalates_immediately(store):
    assert fail(store, "u", amount=900).decision == "escalated_to_human"


def test_fourth_failure_recommends_suspension(store):
    for _ in range(3):
        fail(store, "u")
    r = fail(store, "u")
    assert r.decision == "suspension_recommended"
    assert next(a for a in r.actions if a["type"] == "suspend_after_grace")["requires_approval"] is True


def test_success_clears_state(store):
    fail(store, "u")
    assert send(store, "invoice.payment_succeeded", "u", {"amount": 80}).decision == "recovered"
    assert send(store, "invoice.payment_succeeded", "u", {"amount": 80}).decision == "no_action"
    assert fail(store, "u").decision == "retry_scheduled"  # counter restarted
