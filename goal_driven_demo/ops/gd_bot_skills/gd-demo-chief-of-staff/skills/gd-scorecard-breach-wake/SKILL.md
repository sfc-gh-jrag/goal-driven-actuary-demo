---
name: gd-scorecard-breach-wake
description: Handle a '[GD run] Scorecard changed: on_track -> breach' (or back to on_track) heartbeat wake for the Goal-Driven Actuary demo: claim the wake, run the goal plan (reasoned from notes scenario-playbooks and capability-catalog), and park the task as waiting. Use whenever such a heartbeat task arrives.
---

# Scorecard-change heartbeat (Goal-Driven Actuary demo)

Use when a '[GD run] Scorecard changed: X#n -> Y#m' task arrives.

## How (guidance; the playbooks decide the plan)
1. Run `python3 demo_ops.py claim wake` (in goal_driven_demo/ops). If claimed is false, another turn owns this change: end silently.
2. Read the scorecard. Out of band = breach; back in band = recovery (verify and close, no new plan).
3. `demo_ops.py goals` for live approved [GD demo] goals. None: end silently.
4. Run goal-check, then `run-progress`. Trust ONLY run-progress about what this run already briefed, never earlier chat lines (they may be from a previous run).
5. Follow gd-goal-steward steps 2-3: read notes `scenario-playbooks` (pick the playbook whose trigger fits) and `capability-catalog`, decide which specialists to involve now and later from them and the facts (skip any already in run-progress `briefs_already_sent`), post the `[CoS] Plan: ...` + `Why: ...` lines in #demo-gd-chief-of-staff, and send the briefs you chose in this turn.
6. If a finding shows bad data: playbook P2 (Fix-it brief + cleanup [Decision] in one turn; the guard enforces the Fix-it brief first).
7. Mark the task waiting (snowbots_task_manage update status waiting with a note naming the pending human steps: Data Steward reply, PR merge). Do not end the turn without reporting a status; if prompted to carry on, check run-progress and only mark done when it reads finished.

## Pitfalls
- Do not state any MLR % or band status (restored or still out of band) without re-reading `run-progress` `live_scorecard` / `cleanup_result` first.
- Do not describe PR contents you have not opened.
- Heartbeat may be capped at 48 AI runs a day; the console agent can wake you instead.
