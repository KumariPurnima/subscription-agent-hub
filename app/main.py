from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from .catalog import BY_SLUG, NAME_BY_KEY, WORKFLOWS
from .demo import build_events
from .router import InvalidEvent, dispatch
from .schemas import Event, WorkflowResult
from .store import Store

BASE = Path(__file__).resolve().parent


def create_app(db_path: str | None = None) -> FastAPI:
    app = FastAPI(title="subscription-agent-hub", version="0.2.0")
    store = Store(db_path)
    templates = Jinja2Templates(directory=str(BASE / "templates"))

    def page(request: Request, name: str, **ctx):
        return templates.TemplateResponse(
            request, name, {"workflows": WORKFLOWS, "names": NAME_BY_KEY, **ctx}
        )

    @app.exception_handler(InvalidEvent)
    def invalid_event(_: Request, exc: InvalidEvent):
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    # --- API ---
    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/events", response_model=WorkflowResult)
    def post_event(event: Event):
        return dispatch(store, event)

    @app.get("/watchlist")
    def watchlist():
        users = store.watchlist()
        return {"count": len(users), "users": users}

    @app.get("/outcomes")
    def outcomes(workflow: str | None = None, user_id: str | None = None, limit: int = 50):
        rows = store.outcomes(limit=limit, workflow=workflow, user_id=user_id)
        return {"count": len(rows), "outcomes": rows}

    @app.get("/api/summary")
    def summary():
        return store.summary()

    @app.get("/api/workflows")
    def workflow_catalog():
        return WORKFLOWS

    @app.post("/demo/seed")
    def seed_demo():
        """Run the deterministic demo stream. Idempotent: replays are deduplicated by event_id."""
        new = duplicates = 0
        for raw in build_events():
            result = dispatch(store, Event(**raw))
            duplicates += 1 if result.duplicate else 0
            new += 0 if result.duplicate else 1
        return {"posted": new + duplicates, "new": new, "duplicates": duplicates}

    # --- UI ---
    @app.get("/", response_class=HTMLResponse)
    def overview(request: Request):
        summary = store.summary()
        return page(request, "overview.html", active="overview", summary=summary,
                    watchlist=store.watchlist()[:10], recent=store.outcomes(limit=15))

    @app.get("/workflows/{slug}", response_class=HTMLResponse)
    def workflow_page(request: Request, slug: str):
        wf = BY_SLUG.get(slug)
        if wf is None:
            raise HTTPException(status_code=404, detail="Unknown workflow")
        extra = {"watchlist": store.watchlist()} if wf["key"] == "churn_risk" else {}
        return page(request, "workflow.html", active=slug, wf=wf,
                    stats=store.summary().get(wf["key"], {"total": 0, "decisions": {}}), **extra)

    return app


app = create_app()
