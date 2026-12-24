---
name: gd-goal-approval-handler
description: Handle an owner's approve reply to a [Goal proposal] (G1, G2...) in the persona channel for the Goal-Driven Actuary demo. Use whenever a '[GD run] Goal approval: approve' task arrives, or the user says the Chief Actuary approved the goal proposal.
---

# Goal approval handler (Goal-Driven Actuary demo)

Use when a task titled `[GD run] Goal approval: <approve|...> (<reply_ts>)` arrives: the owner replied in their channel (e.g. #demo-gd-chief-actuary) to a `[Goal proposal] Gn` post made at Scene 0. Decision/OPT replies belong to gd-approval-reply-handler, not here.

## Steps
1. Read the task: note the goal key (G1), approver Slack user id, reply ts, and the proposal text (title, target, guardrails). Confirm the reply really is an approval; if it is reject/adjust, do not create the goal, and ask or follow the owner's wording.
2. Create the goal with `snowbots_goal_manage` action=create. Title: `[GD demo] <proposal title>`. Put the target and guardrails from the proposal in criteria verbatim. Cadence: weekly, Monday 9:00 (matches the same-week alert guardrail). The first check sets the baseline. Strategy: follow gd-goal-steward.
3. Record the acknowledgement and flip the goal to LIVE with the demo ops CLI (it also posts the ack in the thread):
   `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py goal-ack <Gn> approve <reply_ts> <goal_id> "<Owner name (Role)>"`
   Expect JSON with ok true, status LIVE.
4. Mark the task done with `snowbots_task_manage` update, with a one-line note: goal, cadence, ack posted.
5. Reply briefly: goal is live, check cadence, ack posted in thread, task done.

## Pitfalls
- Use the goal id returned by step 2 as the CLI argument; do it before the ack, or the ack has nothing to link.
- Do not create the goal at proposal time; it is created only after the owner approves.
