# 4. Trial to paid

| | |
|---|---|
| **Trigger** | `trial.started`, `trial.checkpoint` (`day_3`, `day_7`, `pre_end` = 2 days before the end) |
| **Inputs** | Activation milestones, key-action count, company size, seats, trial length |
| **Output** | Activation score, nudge, plan recommendation, conversion offer or extension, sales lead flag |
| **Code** | [`app/workflows/trial_conversion.py`](../../app/workflows/trial_conversion.py), tests in [`tests/test_trial_conversion.py`](../../tests/test_trial_conversion.py) |
| **UI** | `/workflows/trial-to-paid` |

## Flow

```mermaid
flowchart TD
    S[trial.started] --> T[Track trial, send welcome]
    T --> CP[trial.checkpoint]
    CP --> A[Score activation 0 to 1]
    A --> H{High intent? score 0.7+ and 50+ people or 5+ seats}
    H -->|yes| L[Flag sales lead]
    H -->|no| E{Checkpoint}
    E -->|day 3 or day 7, score below 0.4| N[Nudge toward next milestone]
    E -->|day 3 or day 7, otherwise| OT[On track, send a tip]
    E -->|pre_end, score 0.6+| O1[Conversion offer on the fitting plan]
    E -->|pre_end, score 0.4 to 0.6| O2[Offer plus capped 10% discount]
    E -->|pre_end, below 0.4| O3[One 7-day extension, then last call]
```

## Agent steps
1. **Score activation:** first key action 0.4, team invite 0.3, integration 0.3.
2. **Fit a plan** from average key actions per day: up to 2 starter, up to 5 pro, otherwise team.
3. **Decide** per checkpoint (flow above). High-intent trials from larger teams go to sales regardless of checkpoint.
4. **Extension** is offered at most once per trial.

## Guardrails
The conversion discount is capped at 10%, marked `requires_approval`, and never executed.
