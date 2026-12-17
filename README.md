# subscription-agent-hub

Event-driven subscription management with agent workflows. This first release implements **workflow 1: sign-up and churn prediction**. It scores each user's 3-month churn risk from usage signals and keeps an at-risk watchlist dashboard.

It runs with no credentials (mock mode). Retention, dunning and trial-conversion workflows plug into the same router.

```mermaid
flowchart TD
    A[Billing, usage, CRM events] --> B[POST /events - App Platform web service]
    B --> C{Router}
    C -->|subscription.created / usage.daily| D[Churn risk workflow]
    D --> E[(SQLite state)]
    D --> F[Watchlist dashboard]
    D --> G[Actions: watchlist, CSM task]
```

## Quickstart

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

In a second terminal:

```bash
python scripts/simulate_events.py        # posts 30 days of events for 20 users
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

How scoring works: [docs/workflow-churn-risk.md](docs/workflow-churn-risk.md).

## Deploy to DigitalOcean App Platform

This repo was built in a DigitalOcean Harness Runtime session with the App Builder pack, which pushes to GitHub and creates the app. To deploy your own copy:

1. Fork this repo and update `github.repo` in `.do/app.yaml`.
2. In the Control Panel choose **Create App**, pick your fork, or run `doctl apps create --spec .do/app.yaml`.
3. Autodeploy is on, so every push to `main` redeploys.

SQLite lives on the instance's ephemeral disk, so state resets on each deploy. Use a Managed Database for anything beyond a demo.

## Optional LLM rationales

Copy `.env.example` to `.env`, set `INFERENCE_API_KEY` and `LLM_MODE=live`. Scores and decisions stay rule-based. Only the rationale text changes.

## License

MIT
