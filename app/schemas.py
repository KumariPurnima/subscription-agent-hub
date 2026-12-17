from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator


class Event(BaseModel):
    event_id: str = Field(..., description="Unique id; replays are ignored")
    event_type: str
    user_id: str
    timestamp: str = Field(..., description="ISO 8601, e.g. 2026-11-03T09:00:00Z")
    payload: dict[str, Any] = Field(default_factory=dict)

    @field_validator("event_id", "event_type", "user_id")
    @classmethod
    def _non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("must not be empty")
        return v

    @field_validator("timestamp")
    @classmethod
    def _iso_timestamp(cls, v: str) -> str:
        datetime.fromisoformat(v)  # raises ValueError -> HTTP 422
        return v


class WorkflowResult(BaseModel):
    decision: str
    rationale: str
    actions: list[dict[str, Any]] = Field(default_factory=list)
    score: float | None = None
    duplicate: bool = False
