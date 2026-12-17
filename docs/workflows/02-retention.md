# 2. Retention and win-back

| | |
|---|---|
| **Trigger** | `subscription.cancel_requested`, `subscription.cancelled`, `winback.campaign_failed`, `subscription.reactivated` |
| **Inputs** | Cancel-reason text, stored feature usage, 30-day activity, per-user win-back state |
| **Output** | Root-cause classification, favorite features, a targeted save offer, win-back enrollment or suppression |
| **Code** | [`app/workflows/retention.py`](../../app/workflows/retention.py), tests in [`tests/test_retention.py`](../../tests/test_retention.py) |
| **UI** | `/workflows/retention` |

## Flow

```mermaid
flowchart TD
    A[cancel_requested] --> F[Find favorite features from usage]
    F --> R{Classify root cause}
    R -->|price| O1[Capped discount - needs approval]
    R -->|low usage| O2[Pause offer]
    R -->|missing feature| O3[Feature help]
    R -->|competitor| O4[Downgrade offer]
    R -->|support| O5[Support escalation]
    O1 & O2 & O3 & O4 & O5 --> X[Show offer in the cancel flow]
    X -->|customer stays| S[Saved]
    X -->|customer leaves| C[cancelled]
    C --> W[Enroll in win-back campaign]
    W -->|campaign failed, fewer than 3| W
    W -->|3 failed| U[Unable to convert - suppress outreach]
    W -->|reactivated| B[State cleared, welcome back]
```

## Agent steps
1. **Favorite features:** sum per-feature usage from stored `usage.daily` events and take the top three.
2. **Root cause:** keyword match on the cancel reason text (price, missing feature, low usage, competitor, support). With no text, 2 or fewer active days in the last 30 means `low_usage`, otherwise `price`.
3. **Offer:** match the offer to the cause (table below).
4. **Win-back:** on `subscription.cancelled`, enroll in campaign 1. Each `winback.campaign_failed` advances to the next campaign. The third failure marks the user `unable_to_convert` and suppresses outreach.
5. **Reactivation:** clears all state.

## Cause to offer
| Root cause | Offer | Money action |
|---|---|---|
| price | `discount_offer`, 30% for 3 months | yes: capped at 30, `requires_approval` |
| low_usage | `pause_offer`, 1 month | no |
| missing_feature | `feature_help` with favorite features | no |
| competitor | `downgrade_offer` to starter | no |
| support | `support_escalation`, high priority | no |

## Guardrails
The discount can never exceed 30%, is marked `requires_approval`, and `executed` is always `false`.
