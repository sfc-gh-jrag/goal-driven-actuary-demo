---
name: gd-fixit-brief-parallel
description: Brief the gd-fixit-engineer on a data incident (e.g. COCD-67) in parallel with the data fix for the Goal-Driven Actuary demo. Use whenever a '[GD run] Brief Fix-it now for COCD-n' task arrives or the user asks to start the code fix track for a logged data incident.
---

# Brief Fix-it in parallel (GD demo)

Task: '[GD run] Brief Fix-it now for COCD-n (parallel code fix)'. Do only this; the cleanup [Decision] is handled in another conversation.

1. Run `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py claim brief-gd-fixit-engineer --key COCD-n` (2026-12-24: a run-findings check alone let two parallel turns both brief Fix-it, 6 s apart). `claimed: false`, or a 'Fix-it briefed COCD-n' line already in note `run-findings`: Fix-it already has it, end the task.
2. Otherwise send gd-fixit-engineer ONE message (snowbots_teammate_manage action=message) with the incident id and root cause from the task (e.g. duplicate claim lines from vendor resend got past intake; add a duplicate guard to intake), asking it to open the PR now.
3. Append 'Fix-it briefed COCD-n' to `run-findings` (snowbots_memory append, name=run-findings). Do it only after the message is queued.
4. Complete the task with snowbots_task_manage action=update status=done AND a note (one-line result). `complete` without a note errors. The board may still show Working after success; do not retry repeatedly, just tell the user.

Reply briefly: who was briefed, that the reply is pending.
