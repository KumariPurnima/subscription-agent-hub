"""Workflow catalog: drives the UI pages, event forms and sample payloads."""

WORKFLOWS = [
    {
        "number": 1, "slug": "churn-risk", "key": "churn_risk", "name": "Sign-up and churn prediction",
        "doc": "docs/workflows/01-churn-risk.md",
        "summary": "Scores 3-month churn risk from usage signals and keeps an at-risk watchlist.",
        "events": [
            {"type": "subscription.created", "label": "Sign-up", "payload": {"plan": "pro", "seats": 3}},
            {"type": "usage.daily", "label": "Daily usage (quiet user)",
             "payload": {"logins": 0, "key_actions": 0, "seats": 3, "features": {"reports": 0}}},
        ],
    },
    {
        "number": 2, "slug": "retention", "key": "retention", "name": "Retention and win-back",
        "doc": "docs/workflows/02-retention.md",
        "summary": "Finds the root cause of a cancellation, offers a save, then runs win-back campaigns.",
        "events": [
            {"type": "subscription.cancel_requested", "label": "Cancel requested",
             "payload": {"reason_text": "Too expensive for our budget right now"}},
            {"type": "subscription.cancelled", "label": "Cancelled (offer declined)", "payload": {}},
            {"type": "winback.campaign_failed", "label": "Win-back campaign failed", "payload": {"campaign": "winback-1"}},
            {"type": "subscription.reactivated", "label": "Reactivated", "payload": {}},
        ],
    },
    {
        "number": 3, "slug": "payment-recovery", "key": "dunning", "name": "Payment recovery",
        "doc": "docs/workflows/03-payment-recovery.md",
        "summary": "Classifies failed payments, picks retry timing and messaging, escalates when needed.",
        "events": [
            {"type": "invoice.payment_failed", "label": "Payment failed (card expired)",
             "payload": {"failure_code": "card_expired", "amount": 80, "plan": "pro"}},
            {"type": "invoice.payment_failed", "label": "Payment failed (insufficient funds)",
             "payload": {"failure_code": "insufficient_funds", "amount": 80, "plan": "pro"}},
            {"type": "invoice.payment_succeeded", "label": "Payment succeeded", "payload": {"amount": 80}},
        ],
    },
    {
        "number": 4, "slug": "trial-to-paid", "key": "trial_conversion", "name": "Trial to paid",
        "doc": "docs/workflows/04-trial-to-paid.md",
        "summary": "Tracks trial activation, nudges stalled users and flags high-intent trials to sales.",
        "events": [
            {"type": "trial.started", "label": "Trial started",
             "payload": {"plan": "pro", "trial_days": 14, "company_size": 120, "seats": 5}},
            {"type": "trial.checkpoint", "label": "Day 7 checkpoint",
             "payload": {"checkpoint": "day_7", "key_actions": 40,
                         "milestones": {"first_key_action": True, "team_invite": True, "integration": False}}},
            {"type": "trial.checkpoint", "label": "Pre-end checkpoint",
             "payload": {"checkpoint": "pre_end", "key_actions": 12,
                         "milestones": {"first_key_action": True, "team_invite": False, "integration": False}}},
        ],
    },
    {
        "number": 5, "slug": "upsell", "key": "upsell", "name": "Upsell",
        "doc": "docs/workflows/05-upsell.md",
        "summary": "Projects usage against plan limits and recommends the cheaper of overage or an upgrade.",
        "events": [
            {"type": "usage.threshold_crossed", "label": "80% of limit (heavy)",
             "payload": {"metric": "api_calls", "plan": "starter", "used": 9500, "limit": 10000,
                         "days_elapsed": 10, "days_in_period": 30}},
            {"type": "usage.threshold_crossed", "label": "80% of limit (moderate)",
             "payload": {"metric": "api_calls", "plan": "pro", "used": 85000, "limit": 100000,
                         "days_elapsed": 20, "days_in_period": 30}},
        ],
    },
    {
        "number": 6, "slug": "refund-triage", "key": "refund_triage", "name": "Refund triage",
        "doc": "docs/workflows/06-refund-triage.md",
        "summary": "Checks policy and abuse risk, recommends auto-approve or routes to a person.",
        "events": [
            {"type": "refund.requested", "label": "Small refund",
             "payload": {"amount": 19, "days_since_purchase": 5, "usage_key_actions": 3, "prior_refunds": 0,
                         "reason": "Bought by mistake"}},
            {"type": "refund.requested", "label": "Larger refund",
             "payload": {"amount": 120, "days_since_purchase": 10, "usage_key_actions": 60, "prior_refunds": 1,
                         "reason": "Not what we needed"}},
            {"type": "dispute.opened", "label": "Dispute opened",
             "payload": {"amount": 300, "reason": "Unrecognized charge"}},
        ],
    },
]

BY_SLUG = {w["slug"]: w for w in WORKFLOWS}
NAME_BY_KEY = {w["key"]: f'{w["number"]}. {w["name"]}' for w in WORKFLOWS}
