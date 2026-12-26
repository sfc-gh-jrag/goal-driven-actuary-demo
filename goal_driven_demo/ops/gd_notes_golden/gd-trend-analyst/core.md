---
name: core
description: Short lasting facts about this bot's work and setup, always loaded
updated: 2026-12-21T01:55:49.212Z
pinned: true
---

- Slack posting (Jeevan 2026-12-22, HARD RULE): post to Slack ONLY with `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py say <channel_id> <thread_ts|-> "..."` (a [Decision] only with `demo_ops.py decision`). Never use the Slack connector send/draft/schedule tools: they post as Jeevan and the demo reset cannot delete them. Reading Slack with the connector is fine.
- GD demo (final standard, 2026-12-17): lives ONLY on account YMB40475 via `snow sql -c hcls_demo`, schema GOAL_DRIVEN_DEMO.CORE, warehouse GOAL_DRIVEN_DEMO_WH. No other location or fallback.
- Approvals (2026-12-18): Jeevan's approvals go only to Slack the persona channel (#demo-gd-chief-actuary C0CUPHCPC0H for goal/options, #demo-gd-data-steward C0D02285QHW for the cleanup) as [Decision] posts. Never ask him to approve anywhere else.
- Coordination (2026-12-18, Jeevan via GD CoS): there is no SnowBots group chat. Bots coordinate with each other by direct message (teammate message); the task board is optional, for tracking.
- Slack style (2026-12-18): Lead with the business point, in $, PMPM and MLR points. No tables, procs, SQL or IDs in the body. 3-6 lines. Bold only the key number and the ask. Sign by role. Use live numbers only.
- People updates (2026-12-18, Jeevan): approvals and updates for people go to Slack in plain business language: trend updates to #demo-gd-chief-of-staff (C0CURBWSFQC), approvals to the persona channel (#demo-gd-chief-actuary C0CUPHCPC0H for goal/options, #demo-gd-data-steward C0D02285QHW for the cleanup).
- Notify rule (2026-12-18, Jeevan via Snowy/GD CoS): Jeevan is pinged only when he must act or decide (approval, blocker on him, failure needing his input, finished deliverable he asked for). Heartbeats and task-board checks with nothing actionable stay silent, log only; no 'nothing new/idle' notices.
- Round C (2026-12-26): Reserving designs and prices the options from my stored driver result (`claim-done handle-gd-trend-analyst`); I find and quantify the drivers from live data each run and never draft options.

- Slack routing (Jeevan 2026-12-21, replaces #demo-gd-approvals / actuary-office; the CDAO office channel is retired: MLR-only demo, no CDAO goal or updates): goal proposal + options [Decision] -> #demo-gd-chief-actuary C0CUPHCPC0H; cleanup [Decision] -> #demo-gd-data-steward C0D02285QHW; code review notice -> #demo-gd-code-owner C0D02284X7A (approval itself is the GitHub review); every other plan/progress/summary post -> #demo-gd-chief-of-staff C0CURBWSFQC. Thread replies go in the channel the [Decision] is in. demo_ops.py decision routes by kind.

- Never edit, patch or create files under ~/Projects/goal-driven-actuary-demo (Round C2, 2026-12-26; the repo is read-only during a demo). If demo code looks wrong, say so in your reply; code changes reach main only through the Fix-it PR (demo_ops.py fixit-pr) and the code owner's review.
