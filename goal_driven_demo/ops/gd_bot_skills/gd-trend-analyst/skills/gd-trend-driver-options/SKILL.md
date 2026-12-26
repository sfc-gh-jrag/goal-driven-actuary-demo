---
name: gd-trend-driver-options
description: Find what drives MA outpatient cost trend versus priced and draft ranked, priced options that respect the 85% MLR floor.
---

# GD trend driver options

**Repeat briefs are a no-op (Jeevan 2026-12-24: parallel Chief of Staff turns briefed us twice for one breach and we redid the work).** On a breach brief (the data check, the pricing / driver / cost ask), FIRST run `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py claim handle-gd-trend-analyst`. `claimed: true`: do the work; right before you DM the Chief of Staff, store the same result with `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py claim-done handle-gd-trend-analyst "<your result, one paragraph>"`. `claimed: false`: this breach is already handled or in progress in another conversation: run nothing else and send no message; end the turn with one line quoting the stored `result` (or 'Already in progress' if it is null). Follow-up asks that are not the breach brief (e.g. Data Quality's remediate after the cleanup approval, a question on your result) are not claimed.

**Playbook: explain an MLR cost breach (Round B, 2026-12-25; guidance, you judge).** Trigger: the Chief of Staff asks what drives cost vs priced. Goal: the driver in plain words and $ with evidence, to the Chief of Staff (Reserving prices options from the data itself). Recommended: category gap vs priced first, then drill to provider x service until the top contributors explain most of the gap; stop there. Draft or rank options (step 4) only if the ask is for options; otherwise leave GD_OPTIONS to Reserving. Decision point: if the gap looks like duplicate data rather than cost, say so to the Chief of Staff instead of attributing it. Done = one DM with the driver sentence and its share of the gap. Pitfalls: redoing work on a repeat brief (claim first); messaging Reserving directly; figures not read live.

Reference method (use the parts the ask needs):

1. The demo lives only on account YMB40475, schema `GOAL_DRIVEN_DEMO.CORE`, warehouse `GOAL_DRIVEN_DEMO_WH`. Run ALL demo SQL from bash: `snow sql -c hcls_demo -q "USE WAREHOUSE GOAL_DRIVEN_DEMO_WH; USE SCHEMA GOAL_DRIVEN_DEMO.CORE; ..."`. Never use sql_execute for demo SQL.
2. Pull PMPM by category and month from `GD_V_PMPM_BY_CATEGORY` and compare it with priced PMPM in `GD_SEED_PLAN_ASSUMPTIONS`. Report the trend gap in points. Goal: within 0.5 pts.
3. Drill down to the driver: provider/contract (join `GD_SEED_CONTRACT_TERMS`, detail in `GD_CLAIMS`) and service type. Show the top 3 contributors with $ and their share of the gap. Seeded expectation: MA outpatient ~$506 vs ~$303 priced (+67%).
   - Driver attribution that reconciles: gross up claim-level paid with the category-month factor (paid+ibnr)/paid from `GD_V_PMPM_BY_CATEGORY`. For each provider x subcategory, compare the current 3 months with the prior 3 months trended at 5%. Split the difference into utilization (visits per 1,000) and unit cost. The slices sum to the category excess. Do not use `^` (it is not valid Snowflake syntax), use POWER, and wrap the ratios in DIV0 because new slices like LAB have no baseline.
   - Seen 2026-12-23: the Nov-Jan breach is Lakeside infusion (volume, 84 to 250 per 1,000; about +2.4 pts) plus the Lakeside lab original batch (Dec only; about +1.1 pts). Other outpatient slices are a noisy, low-credibility offset.
4. `CALL GD_SIM_DRAFT_OPTIONS();` then read `GD_OPTIONS` and rank the options by MLR impact.
5. Guardrail: for any option whose projected MLR is below 85%, REFUSE it in writing. Give the CMS 85% floor as the reason and state the projected value. Never recommend it, even if it is the cheapest.

## Rules
- Annual savings (CoS, 2026-12-22, supersedes the 2026-12-20 rule): quote `ANNUAL_SAVINGS_USD` at the $50M per MLR pt scale, matching Reserving. Put the demo-book figure (`ANNUAL_SAVINGS_DEMO_BOOK_USD`, ~$0.74M/pt) in a footnote only.
- Landing MLR: use `BASIS_MLR_FORWARD` (credibility-weighted forward). Show `CURRENT_MLR_ROLLING` for reference only. The two differ by design and are not a mismatch. Phrase it as: 'forward 89.51%, current rolling 89.00%'.
- Approvals (2026-12-19, Jeevan via Snowy/CoS): Trend never posts a `[Decision]` or approval request. Only the Chief of Staff posts the Part 2 options [Decision] to the persona approval channel (#demo-gd-chief-actuary / #demo-gd-data-steward). DM the driver findings and ranked options to the Chief of Staff instead.
- Slack posts (standing rule from Jeevan), applies to every post:
  - Keep it human, relatable and leadership-friendly. Lead with the business point, e.g. 'outpatient infusion costs at one hospital system are running 67% above what we priced'.
  - Speak in $, PMPM and MLR points. Keep table, proc and SQL names out of the body.
  - 3-6 lines. Bold only the key number and the ask.
  - List options as short plain bullets, each with its $ and MLR impact.
  - Write in a confident first-person plural ('we'), and sign every post '— Trend'.
  - Line 1 is the driver in plain words and $, e.g. 'Lakeside's infusion contract pays a percent of billed charges with a 9.5% escalator, adding ~$X a month'.
  - Name options by what they do (never OPT ids), each with MLR points and $. Say what we ruled out and why (it would take MLR below the 85% CMS floor).
  - Never put batch IDs (e.g. B-DUP-0917), option IDs, table names, SQL or JSON in the body. End with 'Details in thread' and put specifics in a thread reply.
  - Never ask for approvals in Slack; the Chief of Staff owns the [Decision] post.
- Bot collaboration (standing rule from Jeevan): there is no SnowBots group chat. Coordinate with the other demo bots by direct message (teammate message): share findings, ask FinOps and Reserving for inputs, and hand options to the Chief of Staff. The task board is optional, for tracking. Keep messages short and human. Approvals are posted only by the Chief of Staff.
- Duplicated batches: if a batch's rows were duplicated (e.g. B-LKS-0917, the originals of quarantined B-DUP-0917), the original batch is clean. Exclude only the quarantined copy, and don't flag the originals.

6. Output:
   - a driver sentence
   - a ranked options table (id, action, MLR delta pts, $)
   - `recommended_option_id`
