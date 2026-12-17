from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from .router import dispatch
from .schemas import Event, WorkflowResult
from .store import Store

BASE = Path(__file__).resolve().parent


def create_app(db_path: str | None = None) -> FastAPI:
    app = FastAPI(title="subscription-agent-hub", version="0.1.0")
    store = Store(db_path)
    templates = Jinja2Templates(directory=str(BASE / "templates"))

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/events", response_model=WorkflowResult)
    def post_event(event: Event):
        return dispatch(store, event)

    @app.get("/watchlist")
    def watchlist():
        return {"count": len(store.watchlist()), "users": store.watchlist()}

    @app.get("/", response_class=HTMLResponse)
    def dashboard(request: Request):
        return templates.TemplateResponse(request, "dashboard.html", {"users": store.watchlist()})

    return app


app = create_app()
