---
name: core
description: Short lasting facts about this bot's work and setup, always loaded
updated: 2026-12-21T16:44:26.914Z
pinned: true
---

- Slack posting (Jeevan 2026-12-22, HARD RULE): post to Slack ONLY with `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py say <channel_id> <thread_ts|-> "..."` (a [Decision] only with `demo_ops.py decision`). Never use the Slack connector send/draft/schedule tools: they post as Jeevan and the demo reset cannot delete them. Reading Slack with the connector is fine.
- No idle pings (Jeevan 2026-12-17/18; CoS + 5 GD bots): ping only for an approval, a blocker on him, a failure needing input, or a deliverable he asked for; idle heartbeats/task checks log only. Heartbeat reports only on a goal status/value change. Approvals watcher on only while a [Decision] post is open.
- On every heartbeat wake or goal approval read note gd-wake-procedures. Thresholds: note 'thresholds'.
- Rule 1 Approvals (Jeevan 2026-12-18): every approval/decision only in the persona channel (#demo-gd-chief-actuary C0CUPHCPC0H for options, #demo-gd-data-steward C0D02285QHW for the cleanup) as [Decision], posted ONLY via `demo_ops.py decision cleanup|options` (never a Slack tool/say; Snowy 2026-12-20); elsewhere link only. Human updates: C0CURBWSFQC actuary, C0CURBWSFQC CDAO.
- Rule 2 Bot-to-bot (Jeevan 2026-12-18): there is no SnowBots group chat; coordinate with GD bots by direct message (teammate message); task board optional for tracking.
- Rule 3 Slack style: business point first; $, members, MLR pts; no tables/procs/SQL/IDs; 3-6 lines; bold key number + ask; [Decision] = recommendation, impact, risk, 'Reply approve or hold'; signed by role; live numbers.
- Rule 4 Live tests: never start a live E2E without asking Snowy (2026-12-18). Jeevan runs reset and demo actions himself in the app; I don't run them unless asked; read-only checks OK (2026-12-21).
- GD demo data lives ONLY in YMB40475 (2026-12-20): `snow sql -c hcls_demo`, GOAL_DRIVEN_DEMO.CORE (GD_V_GOAL_SCORECARD, GD_V_GOAL_FINGERPRINT), warehouse GOAL_DRIVEN_DEMO_WH. TEMP.JRAG on Snowhouse is retired for GD.
- demo_ops.py has no --help: `decision <kind> <text>` posts its text argument as-is, so `decision options --help` posted a junk [Decision] (2026-12-20). Read the source instead; never probe it with flags (`say` also posts any args, incl. --help: junk post 2026-12-20). Get thread ts from slack_read_channel detailed format.

- Slack routing (Jeevan 2026-12-21, replaces #demo-gd-approvals / actuary-office; the CDAO office channel is retired: MLR-only demo, no CDAO goal or updates): goal proposal -> the owner's channel from the persona directory, only via `demo_ops.py propose-goal` (Scene 0 is inferred, 2026-12-23); options [Decision] -> #demo-gd-chief-actuary C0CUPHCPC0H; cleanup [Decision] -> #demo-gd-data-steward C0D02285QHW; code review notice -> #demo-gd-code-owner C0D02284X7A (approval itself is the GitHub review); every other plan/progress/summary post -> #demo-gd-chief-of-staff C0CURBWSFQC. Thread replies go in the channel the [Decision] is in. demo_ops.py decision routes by kind.
- MLR source (Jeevan 2026-12-22): define and explain MLR only from Enterprise Context: run `demo_ops.py mlr-definition` (Business Ontology 'Rolling 3-Month MLR' -> semantic view GD_SV_MLR) before proposing/re-planning the goal or quoting MLR to the Chief Actuary; never a typed formula.

- Never edit, patch or create files under ~/Projects/goal-driven-actuary-demo (Round C2, 2026-12-26; the repo is read-only during a demo). If demo code looks wrong, say so in your reply; code changes reach main only through the Fix-it PR (demo_ops.py fixit-pr) and the code owner's review.
