"""Post the deterministic demo event stream (all six workflows) to a running service.

Usage: python scripts/simulate_events.py [--base-url http://localhost:8000]
"""
import argparse
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.catalog import NAME_BY_KEY  # noqa: E402
from app.demo import build_events  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://localhost:8000")
    args = ap.parse_args()
    events = build_events()
    with httpx.Client(base_url=args.base_url, timeout=30) as client:
        for e in events:
            client.post("/events", json=e).raise_for_status()
        summary = client.get("/api/summary").json()
        wl = client.get("/watchlist").json()
    print(f"Posted {len(events)} events.\n")
    for key, name in NAME_BY_KEY.items():
        s = summary.get(key, {"total": 0, "decisions": {}})
        print(f"{name}: {s['total']} outcomes")
        for decision, n in sorted(s["decisions"].items(), key=lambda kv: -kv[1]):
            print(f"    {decision:<34} {n}")
    print(f"\nChurn watchlist ({wl['count']} users):")
    for u in wl["users"]:
        print(f"  {u['user_id']:<14} risk={u['score']:.2f}  drivers: " + ", ".join(d["name"] for d in u["drivers"]))


if __name__ == "__main__":
    main()
