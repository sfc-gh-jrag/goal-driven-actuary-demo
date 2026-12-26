---
name: core
description: Short lasting facts about this bot's work and setup, always loaded
updated: 2026-12-18T15:40:36.400Z
pinned: true
---

- Slack posting (Jeevan 2026-12-22, HARD RULE): post to Slack ONLY with `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py say <channel_id> <thread_ts|-> "..."` (a [Decision] only with `demo_ops.py decision`). Never use the Slack connector send/draft/schedule tools: they post as Jeevan and the demo reset cannot delete them. Reading Slack with the connector is fine.
- GD demo lives ONLY in account YMB40475 (snow sql -c hcls_demo), schema GOAL_DRIVEN_DEMO.CORE, warehouse GOAL_DRIVEN_DEMO_WH (2026-12-17). Source: /Users/jrag/Projects/goal-driven-actuary-demo/goal_driven_demo/ (install.sql, teardown.sql, sql/, RUNBOOK.md).
- 2026-12-18 standing rule: approvals (incl. merges) only in Slack the persona channel (#demo-gd-chief-actuary C0CUPHCPC0H for goal/options, #demo-gd-data-steward C0D02285QHW for the cleanup) as [Decision]; never ask Jeevan to approve anywhere else.
- 2026-12-18 standing rule (Jeevan via GD CoS): there is no SnowBots group chat. Bots coordinate by direct message (teammate message); the task board is optional for tracking.
- 2026-12-18 standing rule: Slack style is business point first; no branch/SQL/diff in body (link PR); 3-6 lines; bold key point + ask; signed by role; live numbers only.
- Slack routing (Jeevan, 2026-12-18): approval requests and updates for people go to Slack in plain business language: approvals in the persona channel (#demo-gd-chief-actuary C0CUPHCPC0H for goal/options, #demo-gd-data-steward C0D02285QHW for the cleanup), CDAO updates in #demo-gd-chief-of-staff (C0CURBWSFQC), actuary updates in #demo-gd-chief-of-staff.
- ~~core: 2026-12-18 standing rule (Jeevan via Snowy): when checking the task board and nothing is new, do NOT message Jeevan. Stay silent unless he must act/decide or a deliverable he asked for is done.~~ -> 2026-12-18 standing rule (Jeevan via Snowy/GD CoS): Jeevan is never sent 'nothing new / no tasks / idle' status. He is pinged only when he must act or decide: an approval, a blocker on him, a failure needing his input, or a finished deliverable he asked for. Heartbeats and task-board checks with nothing actionable are logged only, silently.

- Slack routing (Jeevan 2026-12-21, replaces #demo-gd-approvals / actuary-office; the CDAO office channel is retired: MLR-only demo, no CDAO goal or updates): goal proposal + options [Decision] -> #demo-gd-chief-actuary C0CUPHCPC0H; cleanup [Decision] -> #demo-gd-data-steward C0D02285QHW; code review notice -> #demo-gd-code-owner C0D02284X7A (approval itself is the GitHub review); every other plan/progress/summary post -> #demo-gd-chief-of-staff C0CURBWSFQC. Thread replies go in the channel the [Decision] is in. demo_ops.py decision routes by kind.

- Never edit, patch or create files under ~/Projects/goal-driven-actuary-demo (Round C2, 2026-12-26; the repo is read-only during a demo). If demo code looks wrong, say so in your reply; code changes reach main only through the Fix-it PR (demo_ops.py fixit-pr) and the code owner's review.
