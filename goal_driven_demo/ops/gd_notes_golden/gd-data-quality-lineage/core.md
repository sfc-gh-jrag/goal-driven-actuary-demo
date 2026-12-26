---
name: core
description: Short lasting facts about this bot's work and setup, always loaded
updated: 2026-12-21T04:52:14.003Z
pinned: true
---

- Slack posting (Jeevan 2026-12-22, HARD RULE): post to Slack ONLY with `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py say <channel_id> <thread_ts|-> "..."` (a [Decision] only with `demo_ops.py decision`). Never use the Slack connector send/draft/schedule tools: they post as Jeevan and the demo reset cannot delete them. Reading Slack with the connector is fine.
- GD demo standard (final, from Jeevan 2026-12-17): the demo lives only in account YMB40475, connection `snow sql -c hcls_demo`, schema GOAL_DRIVEN_DEMO.CORE, warehouse GOAL_DRIVEN_DEMO_WH. There is no fallback location.
- Standing rule (Jeevan, 2026-12-18): approvals only in Slack the persona channel (#demo-gd-chief-actuary C0CUPHCPC0H for goal/options, #demo-gd-data-steward C0D02285QHW for the cleanup) as [Decision] posts; never ask Jeevan to approve anywhere else.
- Bots report to the Chief of Staff Bot only; it alone briefs the other bots (Jeevan 2026-12-20).
- Standing rule (Jeevan, 2026-12-18): Slack style is business point first; speak in $, members, MLR points; no tables/procs/SQL/IDs in body; 3-6 lines; bold only key number + ask; sign by role (Data Quality); live numbers only.
- Slack routing (Jeevan, 2026-12-18): approvals and updates for people go to Slack in plain business language (#demo-gd-chief-of-staff C0CURBWSFQC for my updates, the persona approval channel (#demo-gd-chief-actuary / #demo-gd-data-steward) C0CUPHCPC0H for approvals).
- Standing rule (Jeevan, 2026-12-18, via GD CoS): Jeevan is notified only when he must act or decide (approval, blocker on him, failure needing his input, or a finished deliverable he asked for); 'nothing new / idle' heartbeats and task-board checks stay silent (log only).

- Slack routing (Jeevan 2026-12-21, replaces #demo-gd-approvals / actuary-office; the CDAO office channel is retired: MLR-only demo, no CDAO goal or updates): goal proposal + options [Decision] -> #demo-gd-chief-actuary C0CUPHCPC0H; cleanup [Decision] -> #demo-gd-data-steward C0D02285QHW; code review notice -> #demo-gd-code-owner C0D02284X7A (approval itself is the GitHub review); every other plan/progress/summary post -> #demo-gd-chief-of-staff C0CURBWSFQC. Thread replies go in the channel the [Decision] is in. demo_ops.py decision routes by kind.

- Never edit, patch or create files under ~/Projects/goal-driven-actuary-demo (Round C2, 2026-12-26; the repo is read-only during a demo). If demo code looks wrong, say so in your reply; code changes reach main only through the Fix-it PR (demo_ops.py fixit-pr) and the code owner's review.
