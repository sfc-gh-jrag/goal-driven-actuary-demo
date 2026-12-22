---
name: gd-actuary-demo-reset
description: Reset the Goal-Driven Actuary (Chief Actuary MLR) demo to Day 0 and verify it. Use whenever the user asks to reset, clean up, or restart the actuarial goal-driven demo, even if they just say 'reset the demo'.
---

# Reset the Goal-Driven Actuary demo

The ops tool is `~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py` (run `python3 demo_ops.py --help` for the exact reset subcommand).

## Steps
1. Run the reset in the background, logging to a file (e.g. `/tmp/gd_reset.log`). It takes over 2 minutes and covers: simulation (GD_SIM_RESET), Slack, Jira, Drive, Plan Ops, the v1.2 duplicate-claims story (intake inbox, GitHub main, DCM PROD) and the heartbeat.
2. When it ends, grep the log for `FAIL|error`, then run `python3 demo_ops.py verify` and fix every FAIL before reporting.
3. Report: Day-0 state (clock 2027-01-05, MLR 86.83%, 0 options, 0 quarantined, 0 goals), what was fixed, and anything that may recur.

## Known pitfalls
- **Leftover `[GD run]` tasks:** done tasks from earlier scenes stay on the task board and fail the tasks check. The reset does not clear them. List them with `python3 -c "import demo_ops as d; [print(t.get('id'),t.get('status'),t['title']) for t in d.run_tasks()]"` and delete them with `snowbots_task_manage` action=delete. You can't set status to `archived`: the only valid values are working, waiting, needs_input, blocked and done.
- **Sim at Day 0 FAIL while the data is correct:** the scorecard is MLR-only, so the fingerprint looks like `on_track#<n>`. If the check expects the old five-goal form, fix the check in `c_sim` so it accepts both forms. Don't re-run the sim reset.
- Goals must be 0 after a reset. Goals are created only when the owner confirms a [Goal proposal] in the persona approval channel (#demo-gd-chief-actuary / #demo-gd-data-steward).
