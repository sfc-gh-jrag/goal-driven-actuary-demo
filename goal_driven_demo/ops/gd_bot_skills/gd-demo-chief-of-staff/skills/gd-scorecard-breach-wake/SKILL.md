---
name: gd-scorecard-breach-wake
description: Handle a '[GD run] Scorecard changed: on_track -> breach' (or back to on_track) heartbeat wake for the Goal-Driven Actuary demo: claim the wake, run the goal plan (team chosen from note capability-catalog), and park the task as waiting. Use whenever such a heartbeat task arrives.
---

# Scorecard-change heartbeat (Goal-Driven Actuary demo)

Use when a '[GD run] Scorecard changed: X#n -> Y#m' task arrives.

## Steps
1. Run `python3 demo_ops.py claim wake` (in goal_driven_demo/ops). If claimed is false, another turn owns this change: end silently.
2. Read the scorecard. Out of band = breach; back in band = recovery (verify and close, no new plan).
3. `demo_ops.py goals` for live approved [GD demo] goals. None: end silently.
4. Run goal-check, then `run-progress`. Trust ONLY run-progress about what this run already briefed, never earlier chat lines (they may be from a previous run).
5. Follow gd-goal-steward steps 2-3: read note `capability-catalog`, decide which specialists to involve now and later from it and the facts, post the `[CoS] Plan: ...` + `Why: ...` lines in #demo-gd-chief-of-staff, and send the briefs you chose in this turn.
6. If a finding shows bad data: log the Jira incident, post the cleanup [Decision] in #demo-gd-data-steward, and brief gd-fixit-engineer in parallel (gd-fixit-brief-parallel).
7. Mark the task waiting (snowbots_task_manage update status waiting with a note naming the pending human steps: Data Steward reply, PR merge). Do not end the turn without reporting a status; if prompted to carry on, check run-progress and only mark done when it reads finished.

## Pitfalls
- Do not claim MLR is restored until duplicates are removed and the scorecard is re-read.
- Do not describe PR contents you have not opened.
- Heartbeat may be capped at 48 AI runs a day; the console agent can wake you instead.
