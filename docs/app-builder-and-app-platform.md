# Harness Runtime, App Builder and App Platform

This project is the demo for building an app with an agent in **Harness Runtime** and shipping it with **App Platform**.

```mermaid
sequenceDiagram
    actor You
    participant HR as Harness Runtime session<br/>(agent sandbox + App Builder pack)
    participant GH as GitHub repo
    participant AP as App Platform
    You->>HR: Ask the agent to build or change the app
    HR->>HR: Write code, run tests and the simulator in the sandbox
    HR->>You: Propose a plan (repo, visibility, app spec)
    You->>HR: Approve in chat
    HR->>GH: Push code
    HR->>AP: Create or update the app (deploy_on_push: true)
    GH-->>AP: Every push redeploys
    AP-->>You: Live URL, shown on the session page as Deployed App
    You->>HR: Ask for a change in the same session
    HR->>GH: Push, App Platform redeploys
    AP-->>You: Deployment fails? "Debug with agent" opens a Harness Runtime session
```

## What each piece does
| Piece | Role here |
|---|---|
| **Harness Runtime** | Managed sandboxes (microVMs) where an agent harness builds, tests and iterates on the code |
| **App Builder pack** | Adds App Platform tools and skills to the environment so the agent can deploy, read deploy logs and debug |
| **GitHub** | Source of truth. The agent pushes here and App Platform deploys from it |
| **App Platform** | Runs the FastAPI service (`.do/app.yaml`), autodeploys on push |

## Status of this repo
- The code and docs in this repository are complete and tested locally (`pytest`, simulator).
- It has **not been deployed yet**. Deployment is the next step and is done from a Harness Runtime session with the App Builder pack. See [`harness/session-prompt.md`](../harness/session-prompt.md).

## Reference
- [Deploy apps from Harness Runtime sessions](https://docs.digitalocean.com/products/app-platform/how-to/deploy-from-harness-runtime/)
