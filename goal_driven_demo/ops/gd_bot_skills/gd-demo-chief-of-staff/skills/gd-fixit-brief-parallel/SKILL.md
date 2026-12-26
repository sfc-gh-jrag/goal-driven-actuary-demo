---
name: gd-fixit-brief-parallel
description: Brief the gd-fixit-engineer on a data incident (e.g. COCD-67) in parallel with the data fix for the Goal-Driven Actuary demo. Use whenever a '[GD run] Brief Fix-it now for COCD-n' task arrives or the user asks to start the code fix track for a logged data incident.
---

# Brief Fix-it in parallel (GD demo)

Task: '[GD run] Brief Fix-it now for COCD-n (parallel code fix)'. Do only this; the cleanup [Decision] is handled in another conversation.

1. Run `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py brief gd-fixit-engineer --purpose fix` (Round C2 2026-12-26: briefs are blocked in code; one key per specialist per run per purpose). Exit 3 / `briefed: false` ("already briefed at hh:mm:ss"): Fix-it already has it, send nothing, end the task.
2. On `briefed: true`, send gd-fixit-engineer ONE message (snowbots_teammate_manage action=message) whose first line is the `[brief <token>]` line it printed, then the incident id and root cause from the task (e.g. duplicate claim lines from vendor resend got past intake; add a duplicate guard to intake), asking it to open the PR now. Fix-it refuses any message without a fresh token.
3. Append 'Fix-it briefed COCD-n' to `run-findings` (snowbots_memory append, name=run-findings).
4. Complete the task with snowbots_task_manage action=update status=done AND a note (one-line result). `complete` without a note errors. The board may still show Working after success; do not retry repeatedly, just tell the user.

Reply briefly, in plain words: 'Fix-it is on the code fix for COCD-n (briefed HH:MM)'. Never mention claims or other turns.
