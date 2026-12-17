"""Deterministic demo event stream covering all six workflows."""
import random
from datetime import datetime, timedelta

START = datetime(2026, 11, 1, 9, 0, 0)
TARGET = {"starter": 2, "pro": 5, "team": 10}


def _ev(eid, etype, user, ts, payload):
    return {"event_id": eid, "event_type": etype, "user_id": user,
            "timestamp": ts.isoformat() + "Z", "payload": payload}


def churn_events():
    rng = random.Random(42)
    plans = ["starter", "pro", "team"]
    users = ([(f"healthy-{i}", plans[i % 3], "healthy") for i in range(8)]
             + [(f"fading-{i}", plans[i % 3], "fading") for i in range(6)]
             + [(f"dormant-{i}", plans[i % 3], "dormant") for i in range(4)]
             + [(f"shrinking-{i}", "team", "shrinking") for i in range(2)])
    events = []
    for user, plan, persona in users:
        seats0 = 5 if plan == "team" else 1
        events.append(_ev(f"{user}-created", "subscription.created", user, START,
                          {"plan": plan, "seats": seats0}))
        for day in range(30):
            base, seats = TARGET[plan], seats0
            if persona == "healthy":
                actions = max(1, round(base * rng.uniform(0.9, 1.6)))
            elif persona == "fading":
                actions = 0 if day >= 22 else max(0, round(base * (1.4 - day / 20) * rng.uniform(0.8, 1.1)))
            elif persona == "dormant":
                actions = 0 if day >= 6 else max(1, round(base * rng.uniform(0.5, 1.0)))
            else:
                actions = max(0, round(base * rng.uniform(0.2, 0.5)))
                seats = 5 if day < 10 else 2
            events.append(_ev(f"{user}-d{day:02d}", "usage.daily", user,
                              START + timedelta(days=day, hours=12),
                              {"plan": plan, "logins": 1 if actions else 0, "key_actions": actions, "seats": seats}))
    return events


def retention_events():
    rng = random.Random(7)
    cases = [
        ("cancel-price", "pro", "Too expensive for our budget now", ["cancelled", "fail", "fail", "fail"]),
        ("cancel-lowuse", "starter", "We barely use it anymore", ["cancelled", "fail", "reactivated"]),
        ("cancel-feature", "pro", "Missing the Salesforce integration we need", []),
        ("cancel-competitor", "team", "We are switching to another vendor", ["cancelled", "fail", "fail"]),
        ("cancel-support", "pro", "Support never responded to our ticket", []),
    ]
    events = []
    for user, plan, text, tail in cases:
        events.append(_ev(f"{user}-created", "subscription.created", user, START, {"plan": plan, "seats": 3}))
        for day in range(10):
            events.append(_ev(f"{user}-d{day:02d}", "usage.daily", user,
                              START + timedelta(days=day, hours=13),
                              {"plan": plan, "logins": 1, "key_actions": rng.randint(1, 8), "seats": 3,
                               "features": {"reports": rng.randint(0, 9), "exports": rng.randint(0, 5),
                                            "dashboards": rng.randint(0, 3)}}))
        t = START + timedelta(days=12)
        events.append(_ev(f"{user}-cancel-req", "subscription.cancel_requested", user, t, {"reason_text": text}))
        fails = 0
        for i, step in enumerate(tail, start=1):
            t = t + timedelta(days=2)
            if step == "cancelled":
                events.append(_ev(f"{user}-cancelled", "subscription.cancelled", user, t, {}))
            elif step == "fail":
                fails += 1
                events.append(_ev(f"{user}-wb-fail-{fails}", "winback.campaign_failed", user, t,
                                  {"campaign": f"winback-{fails}"}))
            else:
                events.append(_ev(f"{user}-reactivated", "subscription.reactivated", user, t, {}))
    return events


def dunning_events():
    d = START + timedelta(days=15)
    plan = {"plan": "pro", "amount": 80}
    rows = [
        ("pay-card", [("card_expired", 80), ("ok", 80)]),
        ("pay-funds", [("insufficient_funds", 80)] * 3),
        ("pay-bank", [("bank_declined", 80)]),
        ("pay-big", [("insufficient_funds", 900)]),
        ("pay-dead", [("card_expired", 80)] * 4),
    ]
    events = []
    for user, steps in rows:
        for i, (code, amount) in enumerate(steps, start=1):
            ts = d + timedelta(days=i * 3, hours=len(user))
            if code == "ok":
                events.append(_ev(f"{user}-ok-{i}", "invoice.payment_succeeded", user, ts, {"amount": amount}))
            else:
                events.append(_ev(f"{user}-fail-{i}", "invoice.payment_failed", user, ts,
                                  {**plan, "failure_code": code, "amount": amount}))
    return events


def trial_events():
    d = START + timedelta(days=2)
    full = {"first_key_action": True, "team_invite": True, "integration": True}
    two = {"first_key_action": True, "team_invite": True, "integration": False}
    one = {"first_key_action": True, "team_invite": False, "integration": False}
    none = {"first_key_action": False, "team_invite": False, "integration": False}
    rows = [
        ("tr-strong", 200, 8, [("day_3", full, 25), ("day_7", full, 90)]),
        ("tr-solo", 3, 1, [("day_7", two, 40), ("pre_end", two, 70)]),
        ("tr-stalled", 10, 2, [("day_3", none, 0), ("pre_end", none, 1), ("pre_end", none, 1)]),
        ("tr-half", 12, 2, [("day_7", one, 20), ("pre_end", one, 35)]),
    ]
    events = []
    for user, company, seats, cps in rows:
        events.append(_ev(f"{user}-start", "trial.started", user, d,
                          {"plan": "pro", "trial_days": 14, "company_size": company, "seats": seats}))
        for i, (cp, ms, actions) in enumerate(cps, start=1):
            events.append(_ev(f"{user}-cp{i}", "trial.checkpoint", user, d + timedelta(days=i * 3),
                              {"checkpoint": cp, "milestones": ms, "key_actions": actions}))
    return events


def upsell_events():
    d = START + timedelta(days=18)
    rows = [
        ("up-heavy", "starter", 9500, 10000, 10),
        ("up-moderate", "starter", 8200, 10000, 15),
        ("up-pro", "pro", 85000, 100000, 20),
        ("up-quiet", "starter", 3000, 10000, 15),
        ("up-top", "team", 900000, 1000000, 20),
    ]
    return [_ev(f"{u}-threshold", "usage.threshold_crossed", u, d + timedelta(hours=i),
                {"metric": "api_calls", "plan": p, "used": used, "limit": lim, "days_elapsed": el,
                 "days_in_period": 30}) for i, (u, p, used, lim, el) in enumerate(rows)]


def refund_events():
    d = START + timedelta(days=20)
    rows = [
        ("rf-small", "refund.requested", {"amount": 19, "days_since_purchase": 5, "usage_key_actions": 3,
                                           "prior_refunds": 0, "reason": "Bought by mistake"}),
        ("rf-large", "refund.requested", {"amount": 120, "days_since_purchase": 10, "usage_key_actions": 12,
                                           "prior_refunds": 0, "reason": "Not what we needed"}),
        ("rf-repeat", "refund.requested", {"amount": 20, "days_since_purchase": 6, "usage_key_actions": 4,
                                            "prior_refunds": 2, "reason": "Changed my mind"}),
        ("rf-late", "refund.requested", {"amount": 40, "days_since_purchase": 45, "usage_key_actions": 8,
                                          "prior_refunds": 0, "reason": "Forgot to cancel"}),
        ("rf-dispute", "dispute.opened", {"amount": 300, "reason": "Unrecognized charge"}),
    ]
    return [_ev(f"{u}-{t.split('.')[0]}", t, u, d + timedelta(hours=i), p) for i, (u, t, p) in enumerate(rows)]


def build_events():
    events = (churn_events() + retention_events() + dunning_events()
              + trial_events() + upsell_events() + refund_events())
    return sorted(events, key=lambda e: (e["timestamp"], e["event_id"]))
