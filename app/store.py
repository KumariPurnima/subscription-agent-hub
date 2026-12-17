"""SQLite state: events (idempotency), accounts, usage, watchlist, workflow state, outcomes."""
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
  features_json TEXT DEFAULT '{}',
  PRIMARY KEY (user_id, day));
CREATE TABLE IF NOT EXISTS watchlist (
  user_id TEXT PRIMARY KEY, score REAL, drivers_json TEXT, rationale TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS workflow_state (
  workflow TEXT, user_id TEXT, state_json TEXT, updated_at TEXT,
  PRIMARY KEY (workflow, user_id));
CREATE TABLE IF NOT EXISTS outcomes (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, event_id TEXT, workflow TEXT,
  score REAL, decision TEXT, rationale TEXT, actions_json TEXT, ts TEXT);
"""


class Store:
    def __init__(self, path: str | None = None):
        self.path = path or os.getenv("DB_PATH", "data/app.db")
        if self.path != ":memory:":
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        self._lock = threading.RLock()
        self._depth = 0
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)

    @contextmanager
    def tx(self):
        """Commit on exit unless nested inside `atomic()`, which owns the commit."""
        with self._lock:
            try:
                yield self._conn
                if self._depth == 0:
                    self._conn.commit()
            except Exception:
                if self._depth == 0:
                    self._conn.rollback()
                raise

    @contextmanager
    def atomic(self):
        """Run several store calls as one transaction, serialized across threads.

        Everything is rolled back if the block raises.
        """
        with self._lock:
            self._depth += 1
            try:
                yield self._conn
            except Exception:
                self._conn.rollback()
                raise
            finally:
                self._depth -= 1
            if self._depth == 0:
                self._conn.commit()

    # events (idempotency)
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

    # accounts and usage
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

    def upsert_usage(self, user_id, day, logins, key_actions, seats, features=None):
        with self.tx() as c:
            c.execute(
                "INSERT OR REPLACE INTO usage VALUES (?,?,?,?,?,?)",
                (user_id, day, logins, key_actions, seats, json.dumps(features or {}, sort_keys=True)),
            )

    def usage_rows(self, user_id):
        with self.tx() as c:
            rows = c.execute("SELECT * FROM usage WHERE user_id=? ORDER BY day", (user_id,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["features"] = json.loads(d.pop("features_json") or "{}")
            out.append(d)
        return out

    # watchlist (workflow 1)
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

    # per-user workflow state (workflows 2-6)
    def get_state(self, workflow, user_id) -> dict:
        with self.tx() as c:
            row = c.execute(
                "SELECT state_json FROM workflow_state WHERE workflow=? AND user_id=?", (workflow, user_id)
            ).fetchone()
        return json.loads(row["state_json"]) if row else {}

    def set_state(self, workflow, user_id, state, updated_at):
        with self.tx() as c:
            c.execute(
                "INSERT OR REPLACE INTO workflow_state VALUES (?,?,?,?)",
                (workflow, user_id, json.dumps(state, sort_keys=True), updated_at),
            )

    def clear_state(self, workflow, user_id):
        with self.tx() as c:
            c.execute("DELETE FROM workflow_state WHERE workflow=? AND user_id=?", (workflow, user_id))

    # outcomes
    def add_outcome(self, user_id, event_id, score, decision, rationale, actions, ts, workflow="churn_risk"):
        with self.tx() as c:
            c.execute(
                "INSERT INTO outcomes (user_id,event_id,workflow,score,decision,rationale,actions_json,ts) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (user_id, event_id, workflow, score, decision, rationale, json.dumps(actions), ts),
            )

    def outcomes(self, limit=50, workflow=None, user_id=None):
        clauses, params = [], []
        if workflow:
            clauses.append("workflow=?")
            params.append(workflow)
        if user_id:
            clauses.append("user_id=?")
            params.append(user_id)
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(max(1, min(int(limit), 500)))
        with self.tx() as c:
            rows = c.execute(f"SELECT * FROM outcomes{where} ORDER BY id DESC LIMIT ?", params).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["actions"] = json.loads(d.pop("actions_json"))
            d["needs_approval"] = any(a.get("requires_approval") for a in d["actions"])
            out.append(d)
        return out

    def outcome_count(self, user_id=None):
        with self.tx() as c:
            if user_id:
                return c.execute("SELECT COUNT(*) n FROM outcomes WHERE user_id=?", (user_id,)).fetchone()["n"]
            return c.execute("SELECT COUNT(*) n FROM outcomes").fetchone()["n"]

    def summary(self):
        with self.tx() as c:
            rows = c.execute(
                "SELECT workflow, decision, COUNT(*) n FROM outcomes GROUP BY workflow, decision"
            ).fetchall()
        out: dict[str, dict] = {}
        for r in rows:
            w = out.setdefault(r["workflow"], {"total": 0, "decisions": {}})
            w["total"] += r["n"]
            w["decisions"][r["decision"]] = r["n"]
        return out
