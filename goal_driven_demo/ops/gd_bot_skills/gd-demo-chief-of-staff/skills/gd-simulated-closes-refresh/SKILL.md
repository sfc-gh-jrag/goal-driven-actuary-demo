---
name: gd-simulated-closes-refresh
description: Reply in the '[CoS] Draft for next month's review' thread with a '[CoS] Simulated: 3 months later' update for the Goal-Driven Actuary demo. Use whenever a '[GD run] Simulated 3 closes: refresh the review draft' task arrives, or the presenter fast-forwards closes and wants realized vs expected savings and rolling MLR.
---

# Simulated closes: refresh the review draft

Use when the presenter fast-forwards closes (SIMULATED) and the Chief of Staff must update the review draft thread.

## Steps
1. Pull data with `snow sql -c hcls_demo` (run from `~`):
   - `select * from GOAL_DRIVEN_DEMO.CORE.GD_V_REALIZATION_MONITOR` for realized vs expected ramp per month.
   - `select * from GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT` (filter on MLR rows, newest first) for the rolling MLR now.
2. Find the thread parent: in `~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py`, use `d.slack('conversations.history', channel='C0CURBWSFQC', limit=40)` and pick the message whose text contains 'Draft for next month'. Its `ts` is the thread ts.
3. Post the reply with `python3 demo_ops.py say C0CURBWSFQC <thread_ts> "<text>"`. Do NOT use the Slack MCP draft/send tools here: the draft tool failed with a missing-message error, and `say` posts as the right persona.
4. Mark the task done with a one-line note via task_manage.

## Post format
- Starts with `[CoS] Simulated: 3 months later ...`; clearly labeled simulated.
- 3-6 lines, business point first: realized vs expected ramp per month in dollars, and rolling MLR in points against the band/floor.
- No view, table, SQL, batch-ID or JSON names. Use 'we'. Sign `— Chief of Staff`.
- Why: standing Slack style rule; leaders read money and MLR points, not systems.
