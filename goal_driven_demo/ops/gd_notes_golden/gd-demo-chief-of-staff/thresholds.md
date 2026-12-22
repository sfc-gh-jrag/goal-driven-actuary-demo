---
name: thresholds
description: Learned goal thresholds and last scorecard fingerprint for the GD demo goals
updated: 2026-12-21T19:26:54.950Z
---

- MLR band 86-87%, CMS floor 85% (never below). ~$50M per MLR point.
- MA OP trend: within 0.5 pts of priced before Q1 close.
- Last fingerprint (event #54, 2026-12-17): MLR 86.81% (rolling 3m to 2026-12-01), OP $303.48 vs $303 (+0.2%).
- ~~Data location (2026-12-17): primary is YMB40475, connection hcls_demo, GOAL_DRIVEN_DEMO.CORE, warehouse GD_DEMO_WH (ACCOUNTADMIN). Fallback is Snowhouse TEMP.JRAG (warehouse SNOWHOUSE) until Jeevan says to drop it. The port passed the full sim test on 2026-12-17 (86.81 / 89.00 / 1842 dups / +60.1% / OPT-4 floor block / 90d / reset).~~ -> YMB40475, connection hcls_demo, GOAL_DRIVEN_DEMO.CORE, warehouse GOAL_DRIVEN_DEMO_WH; run via `snow sql -c hcls_demo`, never sql_execute.
- G1 goal-check baseline (2026-12-21, first check of approved goal): MLR 88.43% rolling 3m to 2026-12-01, breach (above band; floor not at risk). Routing is the CoS heartbeat's job.
- Warning line 85.5% (Jeevan approved 2026-12-17): flag any option landing below 85.5% for review before the [Decision]; the floor stays 85%.
