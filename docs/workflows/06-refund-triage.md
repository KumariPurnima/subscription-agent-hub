# 6. Refund and dispute triage

| | |
|---|---|
| **Trigger** | `refund.requested`, `dispute.opened` |
| **Inputs** | Amount, days since purchase, usage since purchase, prior refunds, reason |
| **Output** | Abuse-risk score, auto-approve recommendation or a human hand-off with a summary |
| **Code** | [`app/workflows/refund_triage.py`](../../app/workflows/refund_triage.py), tests in [`tests/test_refund_triage.py`](../../tests/test_refund_triage.py) |
| **UI** | `/workflows/refund-triage` |

## Flow

```mermaid
flowchart TD
    R[refund.requested] --> W{Within 30 days?}
    W -->|no| H1[Route to human: outside policy]
    W -->|yes| A{25 USD or less and risk below 0.3?}
    A -->|yes| AP[Recommend auto-approve - capped at 25, needs approval]
    A -->|no| H2[Route to human with summary]
    D[dispute.opened] --> H3[Route to human, urgent + assemble evidence]
```

## Agent steps
1. **Policy check:** refunds are in policy within 30 days of purchase.
2. **Abuse risk:** 0.25 per prior refund (max 0.5), plus 0.3 for 50 or more key actions since purchase, plus 0.2 for amounts over 200.
3. **Decide:** auto-approve is only recommended for 25 USD or less with risk below 0.3. Everything else goes to a person with a one-line summary.
4. **Disputes** always go to a person, marked urgent, with a list of evidence to assemble.

## Guardrails
The agent never issues a refund. `refund` actions carry a cap, `requires_approval: true` and `executed: false`.
