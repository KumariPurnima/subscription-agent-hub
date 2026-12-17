# 1. Sign-up and churn prediction

| | |
|---|---|
| **Trigger** | `subscription.created`, `usage.daily` |
| **Inputs** | Plan and seats, daily logins and key-feature actions, seat count, seeded cohort patterns (`app/cohorts.json`) |
| **Output** | Churn-risk score (0 to 1), top 3 drivers, watchlist entry, suggested customer-success play |
| **Code** | [`app/workflows/churn_risk.py`](../../app/workflows/churn_risk.py), tests in [`tests/test_churn_risk.py`](../../tests/test_churn_risk.py) |
| **UI** | `/workflows/churn-risk` |

## Flow

```mermaid
flowchart TD
    E[subscription.created / usage.daily] --> B[Build 14-day usage baseline]
    B --> C[Compare with plan cohort pattern]
    C --> S[Score 3-month churn risk]
    S --> D{Score}
    D -->|above 0.6| W[Add to watchlist + CSM task]
    D -->|below 0.4 and listed| R[Remove from watchlist]
    D -->|otherwise| K[Keep current state]
```

## Agent steps
1. **Baseline:** build the user's recent usage history from `usage.daily` events.
2. **Compare:** weigh it against plan-level historical churn (`plan_prior`) and the plan's expected daily activity.
3. **Score:** `0.5*plan_prior + 0.35*inactivity + 0.25*declining_usage + 0.20*low_adoption + 0.10*seat_drop`, clamped to 0 to 1.
   - inactivity: days since last activity / 14
   - declining usage: drop in key actions, last 7 days vs the previous 7
   - low adoption: average daily key actions vs the plan target
   - seat drop: seats lost since sign-up
4. **Decide:** above 0.6 adds the user to the watchlist. A listed user is removed only when the score falls below 0.4, so users don't flap.
5. **Act:** emit `add_to_watchlist` and `create_csm_task` with a suggested play taken from the top driver.

## Decisions
| Decision | When |
|---|---|
| `added_to_watchlist` | score above 0.6 and not yet listed |
| `watchlist_updated` / `kept_on_watchlist` | already listed, score still high or in between |
| `removed_from_watchlist` | listed and score below 0.4 |
| `no_action` | otherwise |

## Sample
```json
{"event_type": "usage.daily", "user_id": "u1",
 "payload": {"plan": "pro", "logins": 0, "key_actions": 0, "seats": 3, "features": {"reports": 0}}}
```

## Guardrails
No money actions. Replayed events return the stored result (`duplicate: true`).
