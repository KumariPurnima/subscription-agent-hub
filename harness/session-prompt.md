# Harness Runtime session prompts

## Before you start
1. In the Control Panel open **Harness Runtime**, then **Create Environment**.
2. Under **Template Capabilities** select **App Builder**. It cannot be added later, and only in the Control Panel.
3. Under **CLI Authentication** select **Allow GitHub access** and pick or connect your GitHub account.
4. Optional but recommended: add `ask` rules to the environment's permission policy for repository creation, pushes and app creation. The skills only *ask* the agent to wait for approval; `ask` rules enforce it.
5. Create the environment and start a session.

## Option A: deploy this repo to App Platform

```text
Clone https://github.com/<your-user>/subscription-agent-hub into the workspace. Create a venv, pip install -r requirements.txt, run pytest and show me the output, then start uvicorn and run scripts/simulate_events.py against it. Do not push or change anything yet.
Then follow your app-platform-deploy and app-platform-github skills: propose a deployment plan (existing repo, app spec based on .do/app.yaml with deploy_on_push true, smallest instance, nearest region) and wait for my approval in this chat before creating or updating any app. After deploy, open the live URL's /health, then use POST /demo/seed and report the per-workflow summary from /api/summary.
```

## Option B: extend the app (add a seventh workflow)

```text
Clone https://github.com/<your-user>/subscription-agent-hub and read docs/architecture.md and app/workflows/refund_triage.py for the pattern. On a new branch add workflow 7, <describe it>: a handler in app/workflows/, registered in app/router.py, an entry in app/catalog.py (so it gets a UI page), demo events in app/demo.py, tests in tests/, and docs/workflows/07-<name>.md with a mermaid flow. Any action that moves money must use money_action (capped, requires_approval, never executed). Run pytest and show me the output. Do not push until I approve.
```

## Option C: debug a failed deployment
On the failed deployment's page choose **Debug with agent**. The session reads the logs and app spec and proposes a fix; it only changes the app spec or opens a pull request after you approve.

State clearly in any prompt which repository visibility you want. Repositories the agent creates are private unless you ask for public.
