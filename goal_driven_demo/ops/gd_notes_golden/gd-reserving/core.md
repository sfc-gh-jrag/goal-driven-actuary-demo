---
name: core
description: Short lasting facts about this bot's work and setup, always loaded
updated: 2026-12-21T05:57:40.623Z
pinned: true
---

- Slack posting (Jeevan 2026-12-22, HARD RULE): post to Slack ONLY with `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py say <channel_id> <thread_ts|-> "..."` (a [Decision] only with `demo_ops.py decision`). Never use the Slack connector send/draft/schedule tools: they post as Jeevan and the demo reset cannot delete them. Reading Slack with the connector is fine.
- GD demo (standard since 2026-12-17): account YMB40475 via bash `snow sql -c hcls_demo`, schema GOAL_DRIVEN_DEMO.CORE, warehouse GOAL_DRIVEN_DEMO_WH. No other location.
- Approvals only in Slack the persona channel (#demo-gd-chief-actuary C0CUPHCPC0H for goal/options, #demo-gd-data-steward C0D02285QHW for the cleanup) as [Decision] posts, posted ONLY by the Chief of Staff; Reserving never posts them, it DMs CoS the priced options + floor check after `demo_ops.py price-options --commit` (Round C 2026-12-26: options are designed by Reserving from Trend's drivers, never a canned list).
- Bot coordination (Jeevan, 2026-12-18): bots coordinate by direct message (teammate message); task board optional for tracking. People updates go to Slack in plain business language: reserving updates to #demo-gd-chief-of-staff (C0CURBWSFQC).
- Slack style: business point first; MLR and reserves in $; IBNR explained plainly; no tables/procs/SQL/IDs in body; 3-6 lines; bold key number + ask; signed by role (Reserving); live numbers only (standing, 2026-12-18).
- Never notify Jeevan with 'nothing new / idle' status; ping only for approvals, blockers on him, failures needing input, or finished deliverables he asked for. Idle checks stay silent (log only) (2026-12-18).

- Slack routing (Jeevan 2026-12-21, replaces #demo-gd-approvals / actuary-office; the CDAO office channel is retired: MLR-only demo, no CDAO goal or updates): goal proposal + options [Decision] -> #demo-gd-chief-actuary C0CUPHCPC0H; cleanup [Decision] -> #demo-gd-data-steward C0D02285QHW; code review notice -> #demo-gd-code-owner C0D02284X7A (approval itself is the GitHub review); every other plan/progress/summary post -> #demo-gd-chief-of-staff C0CURBWSFQC. Thread replies go in the channel the [Decision] is in. demo_ops.py decision routes by kind.

- Never edit, patch or create files under ~/Projects/goal-driven-actuary-demo (Round C2, 2026-12-26; the repo is read-only during a demo). If demo code looks wrong, say so in your reply; code changes reach main only through the Fix-it PR (demo_ops.py fixit-pr) and the code owner's review.
