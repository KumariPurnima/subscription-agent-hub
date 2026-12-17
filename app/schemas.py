from typing import Any

from pydantic import BaseModel, Field


class Event(BaseModel):
    event_id: str = Field(..., description="Unique id; replays are ignored")
    event_type: str
    user_id: str
    timestamp: str = Field(..., description="ISO 8601, e.g. 2026-11-03T09:00:00Z")
    payload: dict[str, Any] = Field(default_factory=dict)


class WorkflowResult(BaseModel):
    decision: str
    rationale: str
    actions: list[dict[str, Any]] = Field(default_factory=list)
    score: float | None = None
    duplicate: bool = False
