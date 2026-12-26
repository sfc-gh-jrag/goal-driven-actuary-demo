---
name: capability-catalog
description: What each GD specialist bot can do, what it needs, what it returns, when to use it and when not. Read on every breach before deciding whom to involve.
updated: 2026-12-25T00:00:00.000Z
---

# Specialist capability catalog (Round A, Jeevan 2026-12-25)
You decide whom to involve and in what order from this catalog plus the live facts (scorecard, `demo_ops.py run-progress`, note `run-findings`). No fixed roster; best practice per scenario is in note `scenario-playbooks`. Independent asks go out together in one turn; an ask waits only on a result it actually needs. Every brief ends with the persona-channel line from gd-goal-steward.

## gd-data-quality-lineage (Data Quality)
- Can: check feed freshness, duplicate loads (same claim_id+line_no twice in GD_CLAIMS), PHI masking; show lineage; open the Jira data incident (`demo_ops.py dq-incident`, prints this run's key); after the Data Steward approves, run `demo_ops.py remediate <KEY> "<approval>"` (quarantine + Jira before/after + resolve).
- Needs: the breach (metric, value, close date). For remediate: the Jira key and the approval reply ts.
- Returns (DM): clean / not clean; if not clean: Jira key, duplicate line count, paid $, MLR before/after removal.
- Use when: a metric moved and you cannot yet rule out bad data (any new load or new month is new data, even after an earlier cleanup); bots disagree on duplicates (ask for the duplicate count; 0 = clean); a cleanup is approved.
- Not for: pricing, drivers, options, code changes. It never messages Fix-it and never posts a [Decision].

## gd-fixit-engineer (Fix-it)
- Can: open the code-fix PR for a system defect behind a data incident (`demo_ops.py fixit-pr <KEY>`, ingest duplicate guard, demo-fix tagged); DM the PR URL.
- Needs: this run's Jira key + the root cause (e.g. vendor resend got past intake).
- Returns: PR URL. Code-owner review/merge are human steps in GitHub; release to PROD follows the merge on its own.
- Use when: Data Quality reports bad data caused by a pipeline/system defect (it stops recurrence). Brief it once per incident, in parallel with the cleanup approval: the guard in `decision cleanup` refuses the cleanup [Decision] until the Fix-it brief for that key is recorded.
- Not for: removing the bad rows (that is the approved cleanup), pricing, real cost trends, a second PR.

## gd-reserving (Reserving)
- Can: compute IBNR and rolling MLR; design options from Trend's drivers and the data and price each one's MLR effect (`demo_ops.py price-options`: writes only the GD_OPTIONS draft table, no approval needed; the 85% floor is enforced in code); draft the actuary's memo.
- Needs: the breach month. It reads Trend's stored drivers itself (brief Trend in the same turn). Do not tell it which or how many options to draft.
- Returns: its priced options, OPT-1 = its recommendation (MLR pts, $, landing MLR, floor check, any lever ruled out below 85%). Read the figures from its DM; they differ run to run.
- Use when: MLR is out of band on data you trust (clean, or still out of band after the cleanup). Its options gate the options [Decision].
- Not for: data checks or anything while the data is untrusted.

## gd-trend-analyst (Trend)
- Can: find and quantify, from live data, which cost drivers (service line, provider, utilization vs unit cost) explain the MLR movement.
- Needs: the breach month and band.
- Returns: the drivers with $ and MLR points, to you; it stores them for Reserving (no relay needed).
- Use when: a real cost breach needs explaining; brief it together with Reserving (Reserving builds its options from Trend's drivers). Every brief goes through `demo_ops.py brief <bot> --purpose investigate` first (token on the first line of the one message); refused = already briefed, send nothing. Its driver can follow as a `[CoS]` thread reply if it arrives after the [Decision].
- Not for: data-quality questions or drafting options.

## gd-finops (FinOps)
- Can: price the compute cost of the work (a targeted rerun or fix) in credits and $.
- Needs: what work is proposed.
- Returns: rerun/fix cost.
- Use when: a real-cost plan involves reruns worth costing; does not gate the [Decision] (thread reply).
- Not for: MLR, options, spend goals (the demo has none).

## Facts that shape the plan
- Duplicate loads inflate MLR: cost levers on untrusted data would be wrong, so trust is established before pricing.
- If the cleanup alone returns MLR to 86-87%, no pricing is needed.
