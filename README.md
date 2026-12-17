# subscription-agent-hub

Event-driven subscription management with agent workflows, built and deployed with **DigitalOcean Harness Runtime** (agent sandboxes) and **App Platform**.

App Platform listens for subscription events (sign-ups, trials, payment failures, cancellations) and routes each one to an agent workflow. Harness Runtime is where the agent builds, deploys and debugs the service, and where the workflow agents are designed to run.

| # | Workflow | Status |
|---|---|---|
| 1 | Sign-up and churn prediction | **Built** (this repo) |
| 2 | Retention and win-back | Designed |
| 3 | Payment recovery (dunning) | Designed |
| 4 | Trial to paid | Designed |
| 5 | Upsell | Designed |
| 6 | Refund triage | Designed |

## Architecture

```mermaid
flowchart TD
    subgraph SRC[Event sources]
        S1[Billing events<br/>sign-up, cancel, payment]
        S2[Product usage<br/>logins, features, limits]
        S3[Support and CRM<br/>tickets, refunds, NPS]
    end
    S1 --> R
    S2 --> R
    S3 --> R
    R[App Platform event router<br/>validate, dedupe, route by event type]
    subgraph HR[Harness Runtime - agent sandbox]
        W1[1. Churn risk<br/>BUILT]
        W2[2. Retention and win-back]
        W3[3. Payment recovery]
        W4[4. Trial to paid]
        W5[5. Upsell]
        W6[6. Refund triage]
        T[Shared tools: usage data, billing API, CRM, LLM]
    end
    R --> W1 & W2 & W3 & W4 & W5 & W6
    W1 & W2 & W3 & W4 & W5 & W6 --> O1[Customer comms<br/>email, in-app, offers]
    W1 & W2 & W3 & W4 & W5 & W6 --> O2[Billing actions<br/>discount, retry, refund]
    W1 & W2 & W3 & W4 & W5 & W6 --> O3[Dashboards and CRM<br/>watchlist, alerts, tasks]
    G[Guardrails: human approval for money, idempotent events, audit log]
    O2 -.-> G
    classDef built fill:#d1fae5,stroke:#065f46,color:#064e3b;
    class W1 built;
```

## Customer lifecycle

```mermaid
flowchart TD
    A[Sign-up] --> B[Trial] --> C[Active paid] --> D[Cancelling]
    A --> W1[Churn risk<br/>runs daily]
    B --> W4[Trial to paid<br/>day 3, day 7, 2 days before end]
    C --> W3[On events:<br/>payment recovery, upsell, refund triage]
    D --> W2[Retention<br/>offer before exit]
    W1 --> WL[Watchlist dashboard<br/>at-risk users, CSM tasks]
    W2 --> SV[Saved: returns to active]
    W2 --> CX[Cancelled: offer declined]
    CX --> WB[Win-back<br/>up to 3 campaigns]
    WB --> RE[Reactivated: welcome back]
    WB --> UN[Unable to convert<br/>suppress outreach]
    classDef built fill:#d1fae5,stroke:#065f46,color:#064e3b;
    class W1,WL built;
```

## How Harness Runtime is used

1. **Build.** Create a Harness Runtime environment with the **App Builder** pack and GitHub access, start a session, and paste [`harness/session-prompt.md`](harness/session-prompt.md). The agent builds the service in its sandbox, runs the tests and the simulator.
2. **Deploy.** The agent proposes a plan (repo, visibility, app spec), waits for your approval, pushes to GitHub and creates the App Platform app with `deploy_on_push: true`. See [Deploy apps from Harness Runtime sessions](https://docs.digitalocean.com/products/app-platform/how-to/deploy-from-harness-runtime/).
3. **Iterate.** Ask the same session for changes. It pushes to GitHub and App Platform redeploys. Add workflows 2-6 this way.
4. **Debug.** If a deployment fails, use **Debug with agent** on the deployment page. A Harness Runtime session reads the logs and proposes a fix.
5. **Run workflow agents in sandboxes (planned).** Today the workflows run as code inside the App Platform service. The design moves LLM-driven steps into Harness Runtime sandboxes.

> Note: workflow 1 in this repo was written locally with Claude Code, not inside a Harness Runtime session. It has not been deployed yet. The Harness Runtime path above is the intended way to deploy it, extend it and debug it.

## Quickstart (local, no credentials)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

In a second terminal:

```bash
python scripts/simulate_events.py        # 30 days of events for 20 users
open http://localhost:8000               # watchlist dashboard
```

Run the tests with `pytest`.

## API

| Endpoint | Purpose |
|---|---|
| `POST /events` | Event envelope `{event_id, event_type, user_id, timestamp, payload}`. Idempotent on `event_id`. |
| `GET /watchlist` | At-risk users with score and top drivers |
| `GET /` | HTML dashboard |
| `GET /health` | Health check |

Scoring details: [docs/workflow-churn-risk.md](docs/workflow-churn-risk.md).

## Deploy to App Platform

Either use the Harness Runtime path above, or deploy a fork directly:

1. Update `github.repo` in `.do/app.yaml`.
2. In the Control Panel choose **Create App** and pick your fork, or run `doctl apps create --spec .do/app.yaml`.

SQLite lives on the instance's ephemeral disk, so state resets on each deploy. Use a Managed Database beyond a demo.

## Optional LLM rationales

Copy `.env.example` to `.env`, set `INFERENCE_API_KEY` and `LLM_MODE=live`. Scores and decisions stay rule-based. Only the rationale text changes.

## License

MIT
