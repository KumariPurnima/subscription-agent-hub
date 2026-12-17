# 3. Payment recovery (dunning)

| | |
|---|---|
| **Trigger** | `invoice.payment_failed`, `invoice.payment_succeeded` |
| **Inputs** | `failure_code`, invoice `amount`, per-user attempt counter |
| **Output** | Failure classification, retry timing, customer message, escalation or suspension recommendation |
| **Code** | [`app/workflows/dunning.py`](../../app/workflows/dunning.py), tests in [`tests/test_dunning.py`](../../tests/test_dunning.py) |
| **UI** | `/workflows/payment-recovery` |

## Flow

```mermaid
flowchart TD
    F[invoice.payment_failed] --> C{failure_code}
    C -->|card_expired| M1[Ask customer to update card, no retry]
    C -->|insufficient_funds| M2[Retry in 3 days]
    C -->|bank_declined| M3[Retry in 1 day, ask to contact bank]
    C -->|other| M4[Retry in 2 days]
    M1 & M2 & M3 & M4 --> N{Attempts and value}
    N -->|3 or more failures, or invoice 500 USD or more| H[Escalate to a human]
    N -->|4 or more failures| Z[Recommend suspension after grace period]
    N -->|otherwise| W[Wait for retry]
    OK[invoice.payment_succeeded] --> CL[Clear state, send recovered message]
```

## Agent steps
1. **Classify** the failure code and pick a message template and retry delay.
2. **Count** attempts for this user.
3. **Recommend** the retry. The retry is a money action, so it is capped at the invoice amount and needs approval. Expired cards are never retried; the agent waits for a card update.
4. **Escalate** to a human at 3 failed attempts or an invoice of 500 USD or more.
5. **Suspend** (recommendation, needs approval) at the 4th failure, with a 7-day grace period.
6. **Recover:** a later success clears the counter and sends a confirmation.

## Guardrails
`retry_charge` and `suspend_after_grace` are recommendations: `requires_approval: true`, `executed: false`.
