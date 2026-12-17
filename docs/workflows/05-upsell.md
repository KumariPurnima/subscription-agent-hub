# 5. Upsell on usage limits

| | |
|---|---|
| **Trigger** | `usage.threshold_crossed` (for example 80% of a plan limit) |
| **Inputs** | Plan, used units, limit, days elapsed and days in period, plan price and overage rate |
| **Output** | Projected usage, days to limit, overage cost, and an upgrade offer, heads-up, or sales hand-off |
| **Code** | [`app/workflows/upsell.py`](../../app/workflows/upsell.py), tests in [`tests/test_upsell.py`](../../tests/test_upsell.py) |
| **UI** | `/workflows/upsell` |

## Flow

```mermaid
flowchart TD
    T[usage.threshold_crossed] --> P[Project usage to end of period]
    P --> Q{Projected above limit?}
    Q -->|no| M[Monitor]
    Q -->|yes| N{Next plan that fits?}
    N -->|none| S[Route to sales]
    N -->|found| C{Upgrade cost below overage cost?}
    C -->|yes| U[Recommend upgrade - capped, needs approval]
    C -->|no| H[Heads-up: overage is cheaper]
```

## Agent steps
1. **Project:** `used / days_elapsed * days_in_period`.
2. **Price the overage:** units above the limit times the plan's overage rate.
3. **Compare:** monthly price difference to the smallest plan that fits, against the overage cost.
4. **Offer** the upgrade only when it is cheaper than paying overage.

| Plan | Limit | Price | Overage |
|---|---|---|---|
| starter | 10,000 | 20 | 0.004 per unit |
| pro | 100,000 | 80 | 0.0008 per unit |
| team | 1,000,000 | 300 | 0.0004 per unit |

## Guardrails
`upgrade_offer` is a money action: capped at the price difference, `requires_approval: true`, `executed: false`.
