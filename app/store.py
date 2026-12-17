"""SQLite state: events (idempotency), accounts, daily usage, watchlist, outcomes."""
import json
import os
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
  event_id TEXT PRIMARY KEY, event_type TEXT, user_id TEXT, ts TEXT, result_json TEXT);
CREATE TABLE IF NOT EXISTS accounts (
  user_id TEXT PRIMARY KEY, plan TEXT, seats INTEGER, created_at TEXT);
CREATE TABLE IF NOT EXISTS usage (
  user_id TEXT, day TEXT, logins INTEGER, key_actions INTEGER, seats INTEGER,
  PRIMARY KEY (user_id, day));
CREATE TABLE IF NOT EXISTS watchlist (
  user_id TEXT PRIMARY KEY, score REAL, drivers_json TEXT, rationale TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS outcomes (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, event_id TEXT, score REAL,
  decision TEXT, rationale TEXT, actions_json TEXT, ts TEXT);
"""


class Store:
    def __init__(self, path: str | None = None):
        self.path = path or os.getenv("DB_PATH", "data/app.db")
        if self.path != ":memory:":
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)

    @contextmanager
    def tx(self):
        with self._lock:
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    def get_event_result(self, event_id: str):
        with self.tx() as c:
            row = c.execute("SELECT result_json FROM events WHERE event_id=?", (event_id,)).fetchone()
        return json.loads(row["result_json"]) if row else None

    def save_event(self, event, result: dict):
        with self.tx() as c:
            c.execute(
                "INSERT OR IGNORE INTO events VALUES (?,?,?,?,?)",
                (event.event_id, event.event_type, event.user_id, event.timestamp, json.dumps(result)),
            )

    def upsert_account(self, user_id, plan, seats, created_at):
        with self.tx() as c:
            c.execute(
                "INSERT INTO accounts VALUES (?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET "
                "plan=excluded.plan, seats=excluded.seats",
                (user_id, plan, seats, created_at),
            )

    def get_account(self, user_id):
        with self.tx() as c:
            row = c.execute("SELECT * FROM accounts WHERE user_id=?", (user_id,)).fetchone()
        return dict(row) if row else None

    def upsert_usage(self, user_id, day, logins, key_actions, seats):
        with self.tx() as c:
            c.execute(
                "INSERT OR REPLACE INTO usage VALUES (?,?,?,?,?)",
                (user_id, day, logins, key_actions, seats),
            )

    def usage_rows(self, user_id):
        with self.tx() as c:
            rows = c.execute("SELECT * FROM usage WHERE user_id=? ORDER BY day", (user_id,)).fetchall()
        return [dict(r) for r in rows]

    def in_watchlist(self, user_id) -> bool:
        with self.tx() as c:
            return c.execute("SELECT 1 FROM watchlist WHERE user_id=?", (user_id,)).fetchone() is not None

    def set_watchlist(self, user_id, score, drivers, rationale, updated_at):
        with self.tx() as c:
            c.execute(
                "INSERT OR REPLACE INTO watchlist VALUES (?,?,?,?,?)",
                (user_id, score, json.dumps(drivers), rationale, updated_at),
            )

    def remove_watchlist(self, user_id):
        with self.tx() as c:
            c.execute("DELETE FROM watchlist WHERE user_id=?", (user_id,))

    def watchlist(self):
        with self.tx() as c:
            rows = c.execute("SELECT * FROM watchlist ORDER BY score DESC, user_id").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["drivers"] = json.loads(d.pop("drivers_json"))
            out.append(d)
        return out

    def add_outcome(self, user_id, event_id, score, decision, rationale, actions, ts):
        with self.tx() as c:
            c.execute(
                "INSERT INTO outcomes (user_id,event_id,score,decision,rationale,actions_json,ts) "
                "VALUES (?,?,?,?,?,?,?)",
                (user_id, event_id, score, decision, rationale, json.dumps(actions), ts),
            )

    def outcome_count(self, user_id=None):
        with self.tx() as c:
            if user_id:
                return c.execute("SELECT COUNT(*) n FROM outcomes WHERE user_id=?", (user_id,)).fetchone()["n"]
            return c.execute("SELECT COUNT(*) n FROM outcomes").fetchone()["n"]
