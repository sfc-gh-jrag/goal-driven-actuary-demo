---
name: gd-part1-goal-met-post
description: Post the Part 1 'goal met' Chief of Staff message in #demo-gd-chief-of-staff for the Goal-Driven Actuary demo. Use whenever a '[GD run] Part 1 goal met: post it' presenter-console task arrives, or the user asks to announce that MLR is back in band after the double-count fix.
---

# GD Part 1 goal-met post

Use when a presenter-console task says Part 1 is complete and asks to post ONE message in #demo-gd-chief-of-staff (C0CURBWSFQC).

## Steps
1. Post exactly one message with the supplied text (use the user's wording verbatim, including the MLR figure, PR link and Jira reference (it changes per run, e.g. COCD-68)):
   `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py say C0CURBWSFQC - "[CoS] Part 1 done: ... — Chief of Staff"`
2. Confirm the script returned ok.
3. Mark the task done with snowbots_task_manage (update, status done, one-line result).

## Rules
- Do not draft options and do not open new tasks. The presenter asked for one post only.
- Slack style: business point first, money/members/MLR points, no table/view/SQL/batch-ID jargon, 3-6 lines, sign by role (— Chief of Staff), use 'we'.
- This is an informational post to the Chief of Staff channel; no approval is requested, so it does not go to the actuary or steward channels.
