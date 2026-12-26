---
name: gd-um-director-accepted-activate
description: Activate a UM Director-accepted option (e.g. OPT-1) in Plan Operations and confirm in the Chief Actuary [Decision] thread for the Goal-Driven Actuary demo. Use whenever a '[GD run] UM Director accepted OPT-n: activate + monitor' task arrives, or the user says the UM Director accepted a policy and it should go live.
---

# GD: UM Director accepted OPT-n, activate

Use when a task says Plan Operations shows action RA-<date>-OPT-n ACCEPTED by the UM Director.

## Steps (in order)
1. Read the approvals-watch memory note to get the open options [Decision] post ts in the Chief Actuary channel (#demo-gd-chief-actuary, C0CUPHCPC0H).
2. Activate: `bash ~/Projects/goal-driven-actuary-demo/ops_v11/tests/cos_ops.sh activate RA-<date>-OPT-n`. It is refused unless the action is ACCEPTED, so a refusal means stop and report, not retry. Output includes the policy id (UMP-...).
3. Reply in the options [Decision] thread (not a new post) using `cd ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops && python3 demo_ops.py say <channel_id> <thread_ts> "<text>"` if no Slack tool is available:
   `[CoS] Approved and done: the UM Director accepted the <approved option's name from GD_OPTIONS, lower case> policy, and it is now live in Plan Operations. It takes effect from the next month-end close. Details in thread. — Chief of Staff`
4. Put the policy id in a second thread reply, never in the main message (Slack style: no ids, SQL or JSON in the post body).
5. Mark the task done via snowbots_task_manage and end the turn.

## Do not
- Do NOT run monitor-setup or wait for the mirror: savings monitoring starts automatically once the policy shows ACTIVE.
- Never call GD_SIM_APPLY_OPTION.

## Final answer
One or two lines: policy is ACTIVE with its effective date, confirmation posted in thread, nothing else run.
