---
name: gd-price-the-work
description: Price demo reruns and fixes in credits and dollars (compute cost of the work only; the demo has no spend goal).
---

# gd-price-the-work

Demo-only. Price proposed reruns/fixes in credits and dollars. The demo has one goal (MA MLR); there is no spend or budget goal, so never frame cost as a goal or target.

1. Run ALL demo SQL from bash, never sql_execute: `snow sql -c hcls_demo -q "USE WAREHOUSE GOAL_DRIVEN_DEMO_WH; USE SCHEMA GOAL_DRIVEN_DEMO.CORE; SELECT ..."`. The demo lives only in this schema and warehouse.
2. Price from real warehouse runtime, never an invented rows-per-credit rate (2026-12-20: a made-up 500 lines/credit gave $13/$73 and had to be retracted). GOAL_DRIVEN_DEMO_WH is X-Small = 1 credit/hour, 60s minimum billing, $3/credit illustrative. On demo data (~12k claim lines) any rerun takes seconds, so it costs ~1/60 credit, about $0.05-$0.10: call it negligible. Use live counts from GD_CLAIMS (post-cleanup), not the seed tables.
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
