"""Post a deterministic 30-day event stream for 20 synthetic users.

Usage: python scripts/simulate_events.py [--base-url http://localhost:8000]
"""
import argparse
import random
from datetime import datetime, timedelta

import httpx

START = datetime(2026, 11, 1, 9, 0, 0)
DAYS = 30
TARGET = {"starter": 2, "pro": 5, "team": 10}


def personas():
    plans = ["starter", "pro", "team"]
    users = []
    for i in range(8):
        users.append((f"healthy-{i}", plans[i % 3], "healthy"))
    for i in range(6):
        users.append((f"fading-{i}", plans[i % 3], "fading"))
    for i in range(4):
        users.append((f"dormant-{i}", plans[i % 3], "dormant"))
    for i in range(2):
        users.append((f"shrinking-{i}", "team", "shrinking"))
    return users


def daily(rng, persona, plan, day):
    base = TARGET[plan]
    seats = 5 if plan == "team" else 1
    if persona == "healthy":
        actions = max(1, round(base * rng.uniform(0.9, 1.6)))
    elif persona == "fading":
        actions = 0 if day >= 22 else max(0, round(base * (1.4 - day / 20) * rng.uniform(0.8, 1.1)))
    elif persona == "dormant":
        actions = 0 if day >= 6 else max(1, round(base * rng.uniform(0.5, 1.0)))
    else:  # shrinking: seat count drops and activity thins out
        actions = max(0, round(base * rng.uniform(0.2, 0.5)))
        seats = 5 if day < 10 else 2
    return actions, seats


def build_events():
    rng = random.Random(42)
    events = []
    for user, plan, persona in personas():
        seats = 5 if plan == "team" else 1
        events.append({
            "event_id": f"{user}-created", "event_type": "subscription.created", "user_id": user,
            "timestamp": START.isoformat() + "Z", "payload": {"plan": plan, "seats": seats},
        })
        for day in range(DAYS):
            actions, seats_today = daily(rng, persona, plan, day)
            ts = START + timedelta(days=day, hours=12)
            events.append({
                "event_id": f"{user}-d{day:02d}", "event_type": "usage.daily", "user_id": user,
                "timestamp": ts.isoformat() + "Z",
                "payload": {"plan": plan, "logins": 1 if actions else 0,
                            "key_actions": actions, "seats": seats_today},
            })
    return sorted(events, key=lambda e: (e["timestamp"], e["event_id"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://localhost:8000")
    args = ap.parse_args()
    events = build_events()
    decisions: dict[str, int] = {}
    with httpx.Client(base_url=args.base_url, timeout=15) as client:
        for e in events:
            r = client.post("/events", json=e)
            r.raise_for_status()
            d = r.json()["decision"]
            decisions[d] = decisions.get(d, 0) + 1
        wl = client.get("/watchlist").json()
    print(f"Posted {len(events)} events. Decisions: {decisions}")
    print(f"Watchlist ({wl['count']} users):")
    for u in wl["users"]:
        drivers = ", ".join(d["name"] for d in u["drivers"])
        print(f"  {u['user_id']:<14} risk={u['score']:.2f}  drivers: {drivers}")


if __name__ == "__main__":
    main()
