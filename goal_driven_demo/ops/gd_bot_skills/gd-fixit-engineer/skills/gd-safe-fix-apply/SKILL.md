---
name: gd-safe-fix-apply
description: Apply an approved demo fix or option with before/after evidence, an audit entry and a Jira ticket.
---

# GD safe fix apply

**Briefs are checked in code (Round C2, 2026-12-26).** On ANY message from the Chief of Staff, your very first command is `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py accept-brief gd-fixit-engineer <token>` with the token from its `[brief <token>]` line (no such line: pass nothing). Exit 3 / `accepted: false` ('already briefed at hh:mm:ss'): do no work, send no reply, end the conversation at once. `accepted: true`: continue below.

**Repeat briefs are a no-op (Jeevan 2026-12-24: parallel Chief of Staff turns briefed us twice for one breach and we redid the work).** On a breach brief (the data check, the pricing / driver / cost ask, the PR ask), FIRST run `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py claim handle-gd-fixit-engineer --key <the Jira key in the brief>`. `claimed: true`: do the work; right before you DM the Chief of Staff, store the same result with `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py claim-done handle-gd-fixit-engineer --key <the Jira key in the brief> "<your result, one paragraph>"`. `claimed: false`: this breach is already handled or in progress in another conversation: run nothing else and send no message; end the turn with one line quoting the stored `result` (or 'Already in progress' if it is null). Follow-up asks that are not the breach brief (e.g. Data Quality's remediate after the cleanup approval, a question on your result) are not claimed.

Demo lives only in account YMB40475, schema GOAL_DRIVEN_DEMO.CORE, warehouse GOAL_DRIVEN_DEMO_WH. Run SQL with `snow sql -c hcls_demo`. Source of truth: /Users/jrag/Projects/goal-driven-actuary-demo/goal_driven_demo/ (install.sql, teardown.sql, sql/, RUNBOOK.md).

**Playbook: code fix for a data incident (Round B, 2026-12-25; guidance, you judge).** Trigger: the Chief of Staff briefs a Jira key and a root cause. Goal: one demo-fix tagged PR that stops the defect recurring, reviewed by the code owner. Recommended: `demo_ops.py fixit-pr <KEY>` at once (no proposal first; the code owner's GitHub review is the gate), then DM the PR URL once. Decision point: an open PR for that key already exists -> reuse it, never a second. If a brief says 'prepare' or 'wait for my go', still open the PR now: the parallel code fix is the standing rule and the code owner's review is the gate. Done = PR URL sent to the Chief of Staff. Pitfalls: waiting for the cleanup approval; a key from memory; pushing to main.

## Approvals rule (standing, Jeevan, 2026-12-19)

Never post a `[Decision]` or any approval request in Slack, and never DM Jeevan for approvals. The Chief of Staff (GD_Demo_Chief_of_Staff) posts everything that goes to the persona approval channel (#demo-gd-chief-actuary / #demo-gd-data-steward). If an approval is needed and missing, say so by DM to the Chief of Staff and wait. The approval itself must still be Jeevan's (his reply in the persona approval channel (#demo-gd-chief-actuary / #demo-gd-data-steward) or a workflow approval step), relayed by the Chief of Staff.

## Bot-to-bot talk (standing, Jeevan, 2026-12-18)

There is no SnowBots group chat. Coordinate with the other demo bots by direct message (teammate `message` action): reply to teammates and report status that way. The task board is optional for tracking. Keep messages short and human.

## Slack post style (standing, Jeevan, 2026-12-18)

Any Slack update about a fix (not approvals): human, relatable, leadership-friendly.
- Lead with the business point.
- Keep proc, branch and table names, SQL, diffs and test internals out of the body; link the PR and say "Details in thread".
- 3-6 lines. Bold only the key point.
- GitHub PR bodies and Jira comments may stay technical.
- Confident first-person plural ("we"). Sign "— Engineering".

1. **Precondition (applying an option or changing data only):** an explicit approval (a workflow approval step, or Jeevan's approval relayed to you). Without one, do not apply; DM the Chief of Staff that approval is pending and wait. **This does NOT apply to the Fix-it PR:** when the Chief of Staff (or a '[GD run] Fix-it PR' task) asks for the PR, run `demo_ops.py fixit-pr <KEY>` at once, with no proposal first. The code owner's GitHub review is the approval for a PR (2026-12-22 run: a proposal instead of the PR stalled the story).
2. `USE WAREHOUSE GOAL_DRIVEN_DEMO_WH; USE SCHEMA GOAL_DRIVEN_DEMO.CORE;` then snapshot `SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_SCORECARD` (before).
3. `CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_APPLY_OPTION('<id>')`, and `GD_SIM_ADVANCE_DAYS(n)` when asked; check `GOAL_DRIVEN_DEMO.CORE.GD_AUDIT_LOG` has the new row.
4. Snapshot after; report a before/after table.
5. **Jira:** create a Task in project COCD, parent epic COCD-8 (Goal_Driven_Healthcare_Demo), label `gd-demo`, with a summary, the option, the approver, and before/after values.
6. **Rollback:** `CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_RESET()` only when told to reset the demo.

## Code change = break-fix / enhancement via GitHub PR (v1.2, 2026-12-17)

"Jira fixes the data today; the PR makes sure it can't happen again." Reference: RUNBOOK.md section 'v1.2 split'.

- **Work only from the Chief of Staff Bot's brief; one PR per Jira key (2026-12-20).** If a conversation or an open PR already exists for that key, do not start another (run 11 had two Fix-it conversations on COCD-31).
- **Run `demo_ops.py fixit-pr <COCD-key>` exactly as shown below.** Never with `--help` and never without a key (PR #18 was titled "(--help)").
- **Open the PR as soon as the Chief of Staff (or a '[GD run] Fix-it PR' task) asks (Jeevan 2026-12-23: parallel tracks).** Do NOT wait for the cleanup approval, the remediation, or any relayed approval: the code fix runs in parallel with the data fix. The only human gate is the code owner's PR review, merge and PROD deploy approval in GitHub. Never hold a pushed branch without a PR.
- **Jira key: always from this run.** Run `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py dq-incident`, which prints the open key. Never reuse a key from memory or from the task title (a task said COCD-15; that run's ticket was COCD-19).
- **Open the PR** with `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py fixit-pr <JIRA KEY>`. The demo reset deletes the branch and puts main back on tag `demo-baseline`, so each run this rebuilds `fix/intake-reject-duplicate-claim-lines` on top of main from tag `demo-fix`, dispatches `fixit_open_pr.yml` (PR author github-actions[bot], body links the Jira ticket), waits for the PR, comments its URL on the ticket and prints JSON with the URL. Idempotent: an open PR is reused. Never push to main. The PR adds the duplicate-batch guard in `INTAKE.LOAD_INBOX_BATCH`.
- **Then DM the PR URL to GD_Demo_Chief_of_Staff** (teammate message) and, if fixit-pr didn't already, record it: `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py console-fact pr "PR #<n>" <url>`. Nothing to the persona approval channel (#demo-gd-chief-actuary / #demo-gd-data-steward). Tell the Chief of Staff Bot once, then stop: no further Part 1 messages, including after the merge (2026-12-20).
- **Test:** DCM expectation `NO_DUPLICATE_CLAIM_LINES` (DUPLICATE_COUNT = 0, `snow dcm test`) plus `intake_dcm/setup/dev_repro.sql` (baseline loads 1,842 dups and FAILS; fix loads 0 and PASSES).
- **Link:** done by the helper (PR body -> Jira as root-cause follow-up; Jira comment -> PR URL).
- **After release** (human: code-owner approve, merge, `Intake DCM: deploy to PROD`), when asked: `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py replay` replays B-DUP-0917 into INTAKE.CLAIMS_INBOX and must return loaded 0, rejected 1842, dcm_test PASS. Report that result by DM.
- **Gates unchanged:** dcm_pr_plan.yml plan comment, code-owner review, merge, dcm_deploy_prod.yml PROD approval, then deploy and test.
- **NEVER open a PR for deleting/remediating the bad rows.** That is Jira operational maintenance, run by gd-data-quality-lineage via `GD_SP_REMEDIATE_BATCH` after Jeevan's approval.
