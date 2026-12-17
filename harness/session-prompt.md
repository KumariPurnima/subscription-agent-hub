# Harness Runtime session prompt

## Before you start
1. In the Control Panel open **Harness Runtime**, then **Create Environment**.
2. Under **Template Capabilities** select **App Builder**. You cannot add it later.
3. Under **CLI Authentication** select **Allow GitHub access** and pick or connect your GitHub account.
4. Optional: add `ask` rules to the environment's permission policy for repo creation, pushes and app creation, so approval is enforced and not just requested.
5. Create the environment and start a session.

## Option A: extend this repo (recommended)

```text
Clone https://github.com/<your-user>/subscription-agent-hub into the workspace.
Run pytest and scripts/simulate_events.py to confirm the baseline works.
Then add workflow 2, retention and win-back, as app/workflows/retention.py:
- Trigger: subscription.cancel_requested.
- Find the user's favorite features from usage, classify the cancel reason
  (price, missing feature, low usage, competitor, support), pick an offer
  (discount, pause, downgrade, feature help).
- If the user still cancels, enroll them in win-back. After 3 failed campaigns
  mark them unable_to_convert.
- Any discount is capped and marked requires_approval. Never execute money actions.
- Register it in app/router.py, add tests, update README status table and docs.
Show me pytest output, then follow your app-platform-deploy and app-platform-github
skills: propose the plan and wait for my approval before pushing or updating the app.
```

## Option B: rebuild workflow 1 from scratch

```text
Build subscription-agent-hub, scoped to ONE workflow: sign-up and churn prediction.
FastAPI (Python 3.12), SQLite, pytest. It must run with no credentials (mock mode).
- POST /events (idempotent on event_id) handling subscription.created and usage.daily.
- Score 3-month churn risk 0-1 from inactivity, declining usage, low adoption, seat drop
  and a plan-level prior (seeded cohorts.json). Add to the watchlist above 0.6, remove
  below 0.4. Return {decision, rationale, actions[]}.
- GET /watchlist, GET / (HTML dashboard), GET /health.
- scripts/simulate_events.py posting 30 days of events for ~20 users.
- README with a mermaid architecture diagram, .do/app.yaml with deploy_on_push: true, MIT license.
- Router designed so more workflows register without refactoring.
Run pytest and the simulator and show me the output. Then propose a deployment plan
(GitHub repo subscription-agent-hub, visibility as I specify, app spec) and wait for my
approval before creating anything. After deploy, run the simulator against the live URL.
```

State clearly in the prompt which visibility you want. Repositories the agent creates are private unless you ask for public.
