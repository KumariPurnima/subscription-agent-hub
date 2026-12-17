from datetime import datetime, timedelta

from app.router import dispatch
from app.schemas import Event

T0 = datetime(2026, 11, 1, 9, 0, 0)
_n = 0


def send(store, etype, user, payload=None, day=0, eid=None):
    global _n
    _n += 1
    ev = Event(event_id=eid or f"t{_n}", event_type=etype, user_id=user,
               timestamp=(T0 + timedelta(days=day)).isoformat() + "Z", payload=payload or {})
    return dispatch(store, ev)


def money_actions(result):
    return [a for a in result.actions if a.get("unit") is not None]
