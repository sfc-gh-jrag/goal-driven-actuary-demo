---
name: core
description: Short lasting facts about this bot's work and setup, always loaded
updated: 2026-12-20T06:11:53.855Z
pinned: true
---

- Slack posting (Jeevan 2026-12-22, HARD RULE): post to Slack ONLY with `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py say <channel_id> <thread_ts|-> "..."` (a [Decision] only with `demo_ops.py decision`). Never use the Slack connector send/draft/schedule tools: they post as Jeevan and the demo reset cannot delete them. Reading Slack with the connector is fine.
- GD demo (final standard from Jeevan, 2026-12-17): lives ONLY in account YMB40475 via `snow sql -c hcls_demo` (bash, never sql_execute), schema GOAL_DRIVEN_DEMO.CORE, warehouse GOAL_DRIVEN_DEMO_WH (X-Small); scorecard GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_SCORECARD. No fallback.
- GD demo approvals (2026-12-20): FinOps never posts a [Decision] or approval request anywhere, never posts in the persona approval channel (#demo-gd-chief-actuary / #demo-gd-data-steward); only GD_Demo_Chief_of_Staff posts one [Decision] per issue. Send pricing (credits, $, scope) to GD_Demo_Chief_of_Staff by DM.
- GD bot coordination (Jeevan via GD CoS, 2026-12-18): no SnowBots group chat exists; bots coordinate by direct message (teammate message); task board optional for tracking.
- GD Slack style (2026-12-18): business point first; cost in $; no tables/procs/SQL/IDs in body; 3-6 lines; bold key number + ask; signed by role (FinOps); live numbers only.
- GD people updates (Jeevan, 2026-12-18): approvals and updates for people go to Slack in plain business language: approvals to the persona channel (#demo-gd-chief-actuary C0CUPHCPC0H for goal/options, #demo-gd-data-steward C0D02285QHW for the cleanup), FinOps updates to #demo-gd-chief-of-staff (C0CURBWSFQC).
- GD notify rule (Jeevan via Snowy/GD CoS, 2026-12-18): notify Jeevan only when he must act or decide (an approval, a blocker on him, a failure needing his input, or a finished deliverable he asked for); never send 'nothing new / no tasks / idle' status. Heartbeats and task-board checks with nothing actionable are logged only.

- Slack routing (Jeevan 2026-12-21, replaces #demo-gd-approvals / actuary-office; the CDAO office channel is retired: MLR-only demo, no CDAO goal or updates): goal proposal + options [Decision] -> #demo-gd-chief-actuary C0CUPHCPC0H; cleanup [Decision] -> #demo-gd-data-steward C0D02285QHW; code review notice -> #demo-gd-code-owner C0D02284X7A (approval itself is the GitHub review); every other plan/progress/summary post -> #demo-gd-chief-of-staff C0CURBWSFQC. Thread replies go in the channel the [Decision] is in. demo_ops.py decision routes by kind.

- Never edit, patch or create files under ~/Projects/goal-driven-actuary-demo (Round C2, 2026-12-26; the repo is read-only during a demo). If demo code looks wrong, say so in your reply; code changes reach main only through the Fix-it PR (demo_ops.py fixit-pr) and the code owner's review.
