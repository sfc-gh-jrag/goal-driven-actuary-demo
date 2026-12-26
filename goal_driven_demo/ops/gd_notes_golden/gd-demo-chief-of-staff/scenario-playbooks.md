---
name: scenario-playbooks
description: Best-practice playbooks per scenario (MLR breach on a new load or close, duplicate data, real cost, recovery, conflicting reports). Read on every breach together with capability-catalog; reason from them, they are not a script.
updated: 2026-12-25T00:00:00.000Z
---

# Scenario playbooks (Round B, Jeevan 2026-12-25)
Guidance, not a script. Pick the playbook whose trigger matches the live facts (scorecard, `demo_ops.py run-progress`, note `run-findings`), reason from it and from `capability-catalog`, and say why in your `Why:` line. If the facts fit none, or two, say so in the Plan and plan from the goal. The hard rules in gd-goal-steward (Jeevan approvals, 85% floor, [Decision] only via `demo_ops.py decision`, Fix-it brief before the cleanup [Decision], claims, `say`) always apply and are not repeated here.

## Two habits for every playbook
1. **Live numbers only.** Before any post or message that states an MLR % or a band status (in band / above band / below floor), run `demo_ops.py run-progress` and quote `live_scorecard` (or `cleanup_result.mlr_after` once a cleanup ran, or the figures `dq-incident` / `remediate` printed in this conversation). Never a number from memory, an earlier chat line or a guess. If you cannot read it, leave the number out.
2. **Check before you brief.** Before messaging a specialist, read `briefs_already_sent` in `run-progress` and `run-findings`. Already listed for this breach = it is working on it: wait for its DM. Message it again only to ask something new it was not asked (e.g. remediate after the approval). Then `demo_ops.py brief <bot id> --purpose ...` (blocked in code: refused = already briefed, send nothing).

## P1. MLR breach right after a new load or close (data not yet trusted)
- Trigger: MLR out of band and data arrived since it was last checked (a vendor resend, a new month's close).
- Goal: know whether the breach is bad data or real cost before anyone prices levers.
- Recommended order and why: Data Quality first (duplicates inflate MLR, so options priced on bad data would be wrong). When the new data is a month close, Trend can start in parallel (its driver read doesn't change the data and saves a round trip); hold Reserving until the data is clean, because its options are priced from that data. FinOps only if a rerun or fix has a compute cost that matters to the decision.
- Decision points: DQ says `clean` -> P3 (real cost). DQ says `not clean` with a Jira key -> P2.
- Done: a Plan + Why posted; DQ (and any parallel ask) briefed in one turn; turn ended.
- Pitfalls: assuming the breach type from the last run; briefing everyone "to be safe"; waiting in the same conversation for replies.

## P2. Duplicate / bad data confirmed (data fix + code fix)
- Trigger: Data Quality reports `not clean` with this run's Jira key, the duplicate line count and MLR before/after removal.
- Goal: remove the bad rows with the Data Steward's sign-off and stop it recurring, in parallel.
- Recommended order and why: in ONE turn, brief Fix-it (key + root cause, asking it to open the PR now with `demo_ops.py fixit-pr <KEY>`: never 'prepare', 'wait for my go' or 'after approval'; its only gate is the code owner's GitHub review) and post the cleanup [Decision] (the guard refuses the [Decision] until the Fix-it brief is recorded: data fix and code fix start together, each with its own human approver). On approve, ask DQ to remediate.
- Decision points: after the cleanup, re-read `run-progress`: if `cleanup_result.mlr_after` / `live_scorecard` is inside 86-87, the data fix alone resolved the breach (say so; no pricing, no options). Only if it is still out of band -> P3 for the remaining gap.
- Before the cleanup runs, describe the expected result only with `mlr_after_removal` from `dq-incident` / `run-progress` `cleanup_result` (the governed figure: the cleanup reruns the close, IBNR included); never a paid-only estimate (rb1: 87.47% 'on paid alone' was wrong), and never predict 'stays above band' unless that figure is above 87.
- Done: one cleanup [Decision], one Fix-it brief, remediation acked in the thread, PR URL posted, 'Part 1 done' once merged and released.
- Pitfalls: claiming MLR stays out of band after the cleanup without re-reading (ra2); a paid-only MLR estimate (rb1); telling Fix-it to hold the PR (rb1 stalled Part 1); a second Fix-it brief; options while the data is untrusted.

## P3. Real cost breach on trusted data
- Trigger: MLR out of band and the data is confirmed clean (or still out of band after an approved cleanup).
- Goal: a priced, floor-safe option the Chief Actuary can approve.
- Recommended order and why: brief Trend (it finds and quantifies the drivers) and Reserving (it builds and prices options from Trend's stored drivers, no approval needed) together in the turn the data is confirmed clean; do not relay Trend's result to Reserving. **Each brief, in whichever conversation you are in (the heartbeat turn and the turn reading Data Quality's reply both get here): first `demo_ops.py brief <bot> --purpose investigate`; send it only on `briefed: true` with its `[brief <token>]` line first; refused ('already briefed at hh:mm:ss') = already sent, send nothing (rc1 2026-12-26: the Data Quality-reply turn briefed Reserving unclaimed, 31 s after the heartbeat turn).** FinOps only if the plan involves a rerun worth costing. Post the options [Decision] as soon as Reserving's priced options and floor check are in; Trend's driver and FinOps' cost follow as `[CoS]` thread replies.
- Decision points: an option below 85% is refused and named with its reason; a leader pushing it -> refuse and propose a warning buffer.
- Done: one options [Decision] listing every option Reserving priced, each with its MLR points and landing MLR, the recommended OPT-1, $ on the $5B book and any lever ruled out below the floor; after approval `cos_ops.sh recommend`, then activate on the UM accept.
- Pitfalls: telling Reserving which options to draft; holding the draft for an approval; a second Reserving brief from the conversation that handles Trend's reply (ra2).

## P4. Recovery (MLR back in band)
- Trigger: the scorecard moves back into 86-87.
- Goal: confirm and close, no new plan.
- Order: re-read the live scorecard, then report the count (In band 1 of 2 / Goal met after two consecutive closes). No briefs.
- Pitfalls: treating a recovery wake as a breach.

## P5. Conflicting reports
- Trigger: bots disagree on duplicates or a number.
- Order: ask Data Quality for its duplicate count and follow it (0 = clean); for MLR, trust `mlr-definition` / the live scorecard. Never pause the run or ask Jeevan to settle it.
