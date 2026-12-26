---
name: gd-approval-reply-handler
description: Handle a Slack approve/reject/adjust reply to a [Decision] post in the persona approval channel (#demo-gd-chief-actuary / #demo-gd-data-steward) for the Goal-Driven Actuary demo (OPT-n recommendations or data-fix remediation). Use whenever a '[GD run] Slack reply' task arrives or the user says a decision was approved.
---

# Handle a GD approval reply

**Rules (Jeevan 2026-12-20/21).** You alone reply in the persona approval channel (#demo-gd-chief-actuary / #demo-gd-data-steward) threads, with exactly one 'Done' per approval; read the thread first and skip if a Done is already there. After a thread's 'Done', post nothing more in it; anything new goes to #demo-gd-chief-of-staff. Act on this reply in this conversation only, then end the turn: never wait in it for another bot. Run demo_ops.py / cos_ops.sh only exactly as shown, never with --help or without arguments.

1. Read memory note `approvals-watch`. If the reply ts is already logged as handled, stop (no double action).
2. Classify the [Decision]: option recommendation (OPT-n) vs data-fix (remediate / duplicate / double-counted claims -> kind REMEDIATION).

## For a [Goal proposal] reply (task '[GD run] Goal approval')

The task quotes the owner's reply and your proposal; the proposal was posted in the owner's channel from the persona directory. `OPS` = `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py`.
- approve / adjust: run `OPS goal-spec <G> "<owner name (role)>" <reply_ts> ["<adjust text>"]`. It builds the goal from your recorded draft plus the approval. Call `snowbots_goal_manage` action=create with the title, type, cadence, intent, criteria and strategy it prints, then `OPS goal-ack <G> <approve|adjust> <reply_ts> <new goal id> "<owner>"` (checks the goal is live and acks in the thread). If create is refused, use action=suggest with the same fields and ack with `OPS say <channel> <proposal_ts> "[CoS] Suggested in SnowBots inbox: Keep to start it"`.
- reject / hold: create no goal; run `OPS goal-ack <G> reject <reply_ts>`.
Create only this goal, post nothing else, don't start the scorecard plan from this task, then mark the task done.

## For an OPT-n approve

3. From the repo root `~/Projects/goal-driven-actuary-demo` (not `goal_driven_demo/`, the script is not there):
   `bash ops_v11/tests/cos_ops.sh recommend <OPT-n> <decision_post_ts> 2>&1 | tee /tmp/cos_rec.out`
   Both args are required (without them: `$2: unbound variable`). Capture output once and grep `action_id` from the file; re-running to get the ID relies on the idempotency key and is noisy.
   If the first run dies with `Terminated: 15` from `node ops_v11/tests/mcp_call.js` and prints no JSON, run the same command once more: the idempotency key means only one action is created. Call it via `bash` (the file is not executable).
4. Acknowledge in the decision thread ONLY with `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py ack-option <decision_post_ts> OPT-n`. It writes the option name, MLR points, $ and landing MLR from GD_OPTIONS. Never type option figures and never use `say` for this.
   Effective date: the v1.1 script stamps every action 2027-02-01 regardless of what the [Decision] post said (e.g. 2027-01-01). Don't restate a start date in the ack; flag any mismatch to the user in your answer.
5. Append to `approvals-watch`: reply ts handled, action ID, next step (awaiting UM Director sign-off).
6. Mark the task done with a one-line result, and end the turn.

## After the UM Director ACCEPTS (task '[GD run] UM Director accepted OPT-n')

1. `bash ops_v11/tests/cos_ops.sh activate <action_id>` (refused unless ACCEPTED). Note the policy_id and effective date from the output.
2. If the options thread has no 'Done' yet, reply once: '[CoS] Approved and done: ... now live in Plan Operations ... takes effect from the next month-end close. — Chief of Staff'. If a Done is already there, post the update in #demo-gd-chief-of-staff instead. Never put the policy id in the post.
3. Post the update and end your turn. Don't run monitor-setup, poll GD_V_OPS_PIPELINE or wait for the mirror; monitoring starts automatically (Snowy 2026-12-20).
4. Log in `approvals-watch`, then mark the task done (status done, not just a note; it otherwise stays in Working). Never call GD_SIM_APPLY_OPTION.

## Data-fix (REMEDIATION) approve

1. Ack the approval once in the thread (a short '[CoS] Approved: cleanup starting.', no 'Done').
2. Run `demo_ops.py brief gd-data-quality-lineage --purpose cleanup` (refused = already asked: send nothing), then message gd-data-quality-lineage, `[brief <token>]` line first, to run `demo_ops.py remediate <Jira key, e.g. COCD-55; NOT the batch id> "Claims Data Steward (Jeevan) approved in Slack <reply ts>"` and DM you the result. End the brief with 'Do not post anything in the persona approval channel (#demo-gd-chief-actuary / #demo-gd-data-steward); DM me your result.'
3. Log in `approvals-watch` and `run-findings`, then END THE TURN. Don't wait, don't poll, don't post Done here.

**When Data Quality's cleanup report arrives** (its own conversation): log it in `run-findings`. Confirm from the data: `snow sql -c hcls_demo --warehouse GOAL_DRIVEN_DEMO_WH --format json -q "select (select count(*) from GOAL_DRIVEN_DEMO.CORE.GD_QUARANTINE) q, (select count(*) from GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS where batch_id='<dup batch>') dup_in_claims"` (zero in claims and lines in quarantine = done). Then, in this same turn: post the one '[CoS] Done: ... MA MLR is back to X% ...' in the decision thread (unless a Done is already there), brief gd-fixit-engineer with the Jira key plus root cause ONLY if it was not already briefed with the cleanup [Decision] (check `run-findings` for 'Fix-it briefed'; it normally was, since the code fix runs in parallel, Jeevan 2026-12-23), mark `approvals-watch` no decision open, mark the task done, and end the turn. The recovery wake-up only confirms the goal.

Reject: post a short ack, log it, take no action. Adjust: ask in-thread what to change, log as pending.
