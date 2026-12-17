# subscription-agent-hub

Event-driven subscription management with six agent workflows and a demo console UI. Built to show **Harness Runtime + App Builder** (build and ship with an agent) and **App Platform** (run the app).

App Platform hosts one web service that listens for subscription events (sign-ups, trials, payment failures, cancellations, refunds) and routes each one to an agent workflow. Every workflow returns a decision, a rationale and recommended actions. Nothing here moves money: those actions are capped, need approval, and are never executed.

## The six workflows

| # | Workflow | Trigger events | Doc |
|---|---|---|---|
| 1 | Sign-up and churn prediction | `subscription.created`, `usage.daily` | [01-churn-risk](docs/workflows/01-churn-risk.md) |
| 2 | Retention and win-back | `subscription.cancel_requested`, `subscription.cancelled`, `winback.campaign_failed`, `subscription.reactivated` | [02-retention](docs/workflows/02-retention.md) |
| 3 | Payment recovery | `invoice.payment_failed`, `invoice.payment_succeeded` | [03-payment-recovery](docs/workflows/03-payment-recovery.md) |
| 4 | Trial to paid | `trial.started`, `trial.checkpoint` | [04-trial-to-paid](docs/workflows/04-trial-to-paid.md) |
| 5 | Upsell on usage limits | `usage.threshold_crossed` | [05-upsell](docs/workflows/05-upsell.md) |
| 6 | Refund and dispute triage | `refund.requested`, `dispute.opened` | [06-refund-triage](docs/workflows/06-refund-triage.md) |

All six are built and tested. Each has its own page in the UI and its own doc with trigger, inputs, agent steps, outputs and a flow diagram.

## Architecture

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
        W1 & W2 & W3 & W4 & W5 & W6 <--> ST[(SQLite state)]
        W1 & W2 & W3 & W4 & W5 & W6 --> OUT[(Outcomes)]
        OUT --> UI[Demo console UI]
    end
    OUT -.-> ACT[Recommended actions:<br/>messages, offers, billing changes, CRM tasks]
    GUARD[Guardrails: money actions are capped,<br/>need approval, are never executed]
    ACT -.- GUARD
```

More detail: [docs/architecture.md](docs/architecture.md).

## Customer flow

```mermaid
flowchart TD
    A[Sign-up] --> B[Trial] --> C[Active paid] --> D[Cancelling]
    A -.-> W1[W1: Churn risk<br/>scores daily]
    B -.-> W4[W4: Trial to paid<br/>day 3, day 7, 2 days before end]
    C -.-> W3[W3: Payment recovery<br/>on payment failure]
    C -.-> W5[W5: Upsell<br/>near plan limits]
    C -.-> W6[W6: Refund triage<br/>on refund or dispute]
    D -.-> W2[W2: Retention<br/>offer before exit]
    W1 --> WL[Watchlist and CSM tasks]
    W4 --> SL[Sales lead or conversion offer]
    W2 --> SV[Saved: back to active]
    W2 --> CX[Cancelled]
    CX --> WB[Win-back campaigns, up to 3]
    WB --> RE[Reactivated: welcome back]
    WB --> UN[Unable to convert: suppress outreach]
```

More detail: [docs/customer-flow.md](docs/customer-flow.md).

## Demo console UI

The same service serves a UI. No build step.

- **Overview** (`/`): workflow cards with outcome counts, churn watchlist, recent decisions, and a **Load demo data** button that replays a deterministic event stream (~50 synthetic customers, 724 events).
- **One page per workflow** (`/workflows/<slug>`): pick an event, edit the JSON payload, send it, see the decision and recommended actions, and browse that workflow's recent outcomes. Actions that need approval are badged.

## Harness Runtime, App Builder and App Platform

```mermaid
sequenceDiagram
    actor You
    participant HR as Harness Runtime session<br/>(sandbox + App Builder pack)
    participant GH as GitHub repo
    participant AP as App Platform
    You->>HR: Ask the agent to build or change the app
    HR->>HR: Write code, run tests in the sandbox
    HR->>You: Propose plan (repo, visibility, app spec)
    You->>HR: Approve in chat
    HR->>GH: Push code
    HR->>AP: Create or update app, deploy_on_push true
    GH-->>AP: Every push redeploys
    AP-->>You: Live URL (Deployed App on the session page)
```

1. **Build** in a Harness Runtime session whose environment has the **App Builder** pack and GitHub access.
2. **Deploy:** the agent proposes a plan, waits for approval, pushes to GitHub and creates the App Platform app with autodeploy.
3. **Iterate:** ask the same session for changes. Pushes redeploy automatically.
4. **Debug:** on a failed deployment, use **Debug with agent**.

Details and the session prompt: [docs/app-builder-and-app-platform.md](docs/app-builder-and-app-platform.md), [harness/session-prompt.md](harness/session-prompt.md).

**Status:** the code is complete and tested locally. It has **not been deployed yet**. The first version of this code was written with Claude Code on a laptop; the App Builder deployment is the next step.

## Quickstart (local, no credentials)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

Open http://localhost:8000 and click **Load demo data**. Or from a second terminal:

```bash
python scripts/simulate_events.py     # posts the same stream, prints a per-workflow summary
pytest                                # 47 tests
```

## API

| Endpoint | Purpose |
|---|---|
| `POST /events` | Event `{event_id, event_type, user_id, timestamp, payload}`. Idempotent on `event_id`. |
| `GET /outcomes?workflow=&user_id=&limit=` | Decisions with recommended actions |
| `GET /watchlist` | At-risk users (workflow 1) |
| `GET /api/summary` | Outcome counts per workflow and decision |
| `GET /api/workflows` | Workflow catalog with sample payloads |
| `POST /demo/seed` | Load the demo stream (idempotent) |
| `GET /`, `GET /workflows/{slug}` | UI |
| `GET /health` | Health check |

## Safety model
- **Recommendation only:** actions describe what should happen; nothing calls a billing system.
- **Money is gated:** discounts, retries, upgrade offers and refunds are built with `money_action`: amount capped, `requires_approval: true`, `executed: false`. A test asserts this for every outcome produced by the demo stream.
- **Idempotent:** replayed events return the stored result.
- **Demo-grade:** no authentication on the endpoints (including `/demo/seed`). Put it behind auth before using real data.

## Repository layout

```
app/            FastAPI service: main, router, store, catalog, demo data, templates
app/workflows/  churn_risk, retention, dunning, trial_conversion, upsell, refund_triage, common
docs/           architecture, customer flow, one page per workflow
harness/        Harness Runtime session prompt
scripts/        simulate_events.py
tests/          47 tests
.do/app.yaml    App Platform spec (autodeploy on push)
```

## Deploy to App Platform

Use the Harness Runtime path above, or deploy directly: update `github.repo` in `.do/app.yaml`, then **Create App** in the Control Panel or `doctl apps create --spec .do/app.yaml`.

SQLite lives on the instance's ephemeral disk, so state resets on each deploy. That is fine for the demo; use a Managed Database for anything real.

## Optional LLM rationales

Copy `.env.example` to `.env`, set `INFERENCE_API_KEY` and `LLM_MODE=live`. Scores and decisions stay rule-based; only the churn-risk rationale text changes.

## License

MIT
