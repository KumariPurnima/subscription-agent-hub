# Architecture

One FastAPI service runs on App Platform. Events come in over HTTP, a router picks the workflow, the workflow reads and writes per-user state, and every decision lands in the outcomes table that the UI reads.

```mermaid
flowchart TD
    subgraph SRC[Event sources]
        S1[Billing events<br/>sign-up, cancel, payment]
        S2[Product usage<br/>logins, features, limits]
        S3[Support and CRM<br/>tickets, refunds, disputes]
    end
    S1 --> API
    S2 --> API
    S3 --> API
    subgraph APP[App Platform web service]
        API[POST /events<br/>validate, dedupe by event_id]
        API --> RT{Router}
        subgraph WF[Agent workflows]
            W1[W1: Churn risk]
            W2[W2: Retention and win-back]
            W3[W3: Payment recovery]
            W4[W4: Trial to paid]
            W5[W5: Upsell]
            W6[W6: Refund triage]
        end
        RT --> W1 & W2 & W3 & W4 & W5 & W6
        W1 & W2 & W3 & W4 & W5 & W6 <--> ST[(SQLite state:<br/>accounts, usage, workflow state)]
        W1 & W2 & W3 & W4 & W5 & W6 --> OUT[(Outcomes)]
        OUT --> UI[Demo console UI<br/>overview + one page per workflow]
    end
    OUT -.-> ACT[Recommended actions:<br/>customer messages, offers,<br/>billing changes, CRM tasks]
    GUARD[Guardrails: money actions are capped,<br/>need approval, are never executed]
    ACT -.- GUARD
```

## Request path

```mermaid
sequenceDiagram
    participant Src as Event source
    participant API as POST /events
    participant R as Router
    participant W as Workflow
    participant DB as SQLite
    Src->>API: event {event_id, event_type, user_id, timestamp, payload}
    API->>DB: seen event_id?
    alt replay
        DB-->>API: stored result
        API-->>Src: result, duplicate=true
    else new
        API->>R: dispatch by event_type
        R->>W: run(store, event)
        W->>DB: read usage + per-user state
        W->>DB: write state + outcome
        W-->>API: decision, rationale, actions
        API->>DB: save result for idempotency
        API-->>Src: result
    end
```

## Components
| Component | File | Role |
|---|---|---|
| API and UI | `app/main.py`, `app/templates/` | Endpoints, demo console, one page per workflow |
| Router | `app/router.py` | `event_type` to workflow handler, idempotency |
| Workflows | `app/workflows/*.py` | Six independent handlers |
| Shared helpers | `app/workflows/common.py` | `money_action` (cap + approval), `action`, `finish` |
| State | `app/store.py` | SQLite tables for events, usage, workflow state, outcomes |
| Catalog | `app/catalog.py` | Drives the UI pages and sample payloads |
| Demo data | `app/demo.py` | Deterministic event stream for all six workflows |
| LLM (optional) | `app/llm.py` | Rationale text only when `INFERENCE_API_KEY` is set |

## Design rules
- **Deterministic:** decisions are rule-based and use event timestamps, so runs are repeatable.
- **Idempotent:** every event has an `event_id`; replays return the stored result.
- **Recommendation-only:** actions describe what should happen. Nothing calls a billing system.
- **Money is gated:** anything that would move money is built by `money_action`, which caps the amount and sets `requires_approval: true`, `executed: false`.
