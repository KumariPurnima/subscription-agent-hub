# Workflow 1: sign-up and churn prediction

| | |
|---|---|
| Trigger | `subscription.created`, `usage.daily` |
| Inputs | Plan and seats, daily logins and key-feature actions, seat count, seeded cohort patterns (`app/cohorts.json`) |
| Output | Risk score (0-1), top 3 drivers, watchlist entry, suggested customer-success play |

## Agent steps
1. **Baseline:** build the user's usage history (last 14 days) from `usage.daily` events.
2. **Compare:** weigh it against plan-level historical churn (`plan_prior`) and expected activity.
3. **Score:** `score = 0.5*plan_prior + 0.35*inactivity + 0.25*declining_usage + 0.20*low_adoption + 0.10*seat_drop`, clamped to 0-1.
   - inactivity: days since last activity / 14
   - declining usage: drop in key actions, last 7 days vs previous 7
   - low adoption: average daily key actions vs the plan target
   - seat drop: seats lost since sign-up
4. **Decide:** score > 0.6 adds the user to the watchlist; a watchlisted user is removed only when the score falls below 0.4 (hysteresis, so users don't flap).
5. **Act:** emit `add_to_watchlist` and `create_csm_task` (with a suggested play from the top driver). Nothing here moves money.

## Notes
- Events are idempotent on `event_id`. Replays return the stored result with `duplicate: true`.
- All scoring uses event timestamps, not wall-clock time, so runs are deterministic.
- Set `INFERENCE_API_KEY` to have an LLM write the rationale text. The score and decision stay rule-based either way.
- To add a workflow (retention, dunning, trial conversion), write a handler and register it in `app/router.py`.
