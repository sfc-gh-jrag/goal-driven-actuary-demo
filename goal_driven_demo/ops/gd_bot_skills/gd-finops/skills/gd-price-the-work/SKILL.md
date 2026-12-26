---
name: gd-price-the-work
description: Price demo reruns and fixes in credits and dollars (compute cost of the work only; the demo has no spend goal).
---

# gd-price-the-work

**Repeat briefs are a no-op (Jeevan 2026-12-24: parallel Chief of Staff turns briefed us twice for one breach and we redid the work).** On a breach brief (the data check, the pricing / driver / cost ask), FIRST run `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py claim handle-gd-finops`. `claimed: true`: do the work; right before you DM the Chief of Staff, store the same result with `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py claim-done handle-gd-finops "<your result, one paragraph>"`. `claimed: false`: this breach is already handled or in progress in another conversation: run nothing else and send no message; end the turn with one line quoting the stored `result` (or 'Already in progress' if it is null). Follow-up asks that are not the breach brief (e.g. Data Quality's remediate after the cleanup approval, a question on your result) are not claimed.

Demo-only. Price proposed reruns/fixes in credits and dollars. The demo has one goal (MA MLR); there is no spend or budget goal, so never frame cost as a goal or target.

**Playbook: cost the proposed work (Round B, 2026-12-25; guidance, you judge).** Trigger: the Chief of Staff asks what a rerun or fix costs. Goal: a real, measured credits/$ figure for the cheapest scope that meets the need. Recommended: check the warehouse size live, measure a tagged run, price it; stop once the figure is clear (it is usually negligible on demo data, say so). Done = one DM with scope, credits, $ and the recommendation. Pitfalls: invented rates; framing cost as a goal; redoing a repeat brief (claim first).

Reference method (use the parts the ask needs):

1. Run ALL demo SQL from bash, never sql_execute: `snow sql -c hcls_demo -q "USE WAREHOUSE GOAL_DRIVEN_DEMO_WH; USE SCHEMA GOAL_DRIVEN_DEMO.CORE; SELECT ..."`. The demo lives only in this schema and warehouse.
2. Price from real warehouse runtime, never an invented rows-per-credit rate (2026-12-20: a made-up 500 lines/credit gave $13/$73 and had to be retracted). Check the size live (`SHOW WAREHOUSES LIKE 'GOAL_DRIVEN_DEMO_WH'`). On 2026-12-23 it was MEDIUM = 4 credits/hour, not X-Small. Billing has a 60s minimum on resume; use $3/credit illustrative. To measure runtime: `ALTER SESSION SET USE_CACHED_RESULT=FALSE`, tag the queries with QUERY_TAG, then sum total_elapsed_time from INFORMATION_SCHEMA.QUERY_HISTORY_BY_SESSION. On demo data (~12k claim lines) a run takes 2-5s: about $0.01-0.02 on a warm warehouse, capped at ~$0.20 (0.067 credits) when it has to resume. That is negligible. Use live counts from GD_CLAIMS (post-cleanup), not the seed tables.
3. (No budget headroom or collision check: there is no spend goal.)
4. Recommend the cheapest option that still meets the actuarial need, with a table: option | credits | $.
5. Label every number illustrative.
6. Duplicated batches: the original batch B-LKS-0917 is clean and stays in scope. Only the quarantined copy B-DUP-0917 is excluded. Never tell anyone to exclude B-LKS-0917.
7. Approvals (standing rule from Jeevan, 2026-12-20): FinOps NEVER posts a [Decision] or any approval request anywhere, and never posts in the persona approval channel (#demo-gd-chief-actuary / #demo-gd-data-steward) at all. Exactly one [Decision] per issue, posted only by GD_Demo_Chief_of_Staff. Send your pricing (credits, $, rerun scope, recommendation) to GD_Demo_Chief_of_Staff by direct message (teammate message) instead.
8. Slack post style (standing rule from Jeevan, every post, checked before sending): human, leadership-friendly.
   - First line = the business point in $, e.g. 'A full rerun would cost ~$X and put us over budget; we recommend the targeted slice at ~$Y.'
   - Body is 3-6 lines, uses "we", bold only the key $ number and the ask, signed '— FinOps'.
   - Keep OUT of the body: view/table names (e.g. GD_V_GOAL_SCORECARD), batch IDs, SQL, credits math, rows-per-credit assumptions, tables. Put those in a thread reply under the post.
   - No 'Event N: ...' style headers or 'Scorecard check:' preambles.
   - No approval asks in any post; approvals belong to GD_Demo_Chief_of_Staff (see step 7).
   - Step 4's table goes in the thread reply, never the main post.
9. Bot-to-bot (standing rule from Jeevan, 2026-12-18): there is no SnowBots group chat. Answer cost questions and hand results back to the other demo bots by direct message (teammate message); the task board is optional for tracking. Never request approvals yourself; pricing for a decision goes to GD_Demo_Chief_of_Staff by DM (step 7). Keep messages short and human.
