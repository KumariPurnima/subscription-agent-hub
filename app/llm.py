"""Rationale writer. Mock (templated, deterministic) unless INFERENCE_API_KEY is set."""
import os

import httpx

PLAYS = {
    "inactivity": "reach out with a re-engagement check-in",
    "declining_usage": "offer a usage review or training session",
    "low_adoption": "send onboarding content for the core feature",
    "seat_drop": "ask about team changes and offer seat flexibility",
    "plan_prior": "monitor; plan has high historical churn",
}


def mock_rationale(user_id: str, score: float, drivers: list[dict]) -> str:
    if not drivers:
        return f"{user_id} shows healthy usage (risk {score:.2f})."
    parts = ", ".join(f"{d['name'].replace('_', ' ')} ({d['contribution']:.2f})" for d in drivers)
    return f"{user_id} has 3-month churn risk {score:.2f}. Top drivers: {parts}."


def suggested_play(drivers: list[dict]) -> str:
    return PLAYS.get(drivers[0]["name"], "monitor") if drivers else "none"


def rationale(user_id: str, score: float, drivers: list[dict]) -> str:
    base = mock_rationale(user_id, score, drivers)
    key = os.getenv("INFERENCE_API_KEY")
    if not key or os.getenv("LLM_MODE", "mock") == "mock":
        return base
    try:
        resp = httpx.post(
            os.getenv("INFERENCE_BASE_URL", "https://inference.do-ai.run/v1") + "/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": os.getenv("INFERENCE_MODEL", "llama3.3-70b-instruct"),
                "messages": [
                    {"role": "system", "content": "You write one-sentence churn-risk summaries for a customer success team."},
                    {"role": "user", "content": base},
                ],
                "max_tokens": 120,
            },
            timeout=10,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"].strip()
    except Exception:  # noqa: BLE001 - any LLM/network failure falls back to the deterministic rationale
        return base
