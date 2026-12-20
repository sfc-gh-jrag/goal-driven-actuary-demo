# GD two-part E2E through the presenter console

2026-12-20 13:26Z, console https://pwkzb2fz6qsoe-apps.sfsenorthamerica-hcls-demo.us-west-2.aws.snowflake.app

| t (mm:ss) | Step | Result | Detail |
|---|---|---|---|
| 00:03 | console loads (deployed SAR) | PASS | https://pwkzb2fz6qsoe-apps.sfsenorthamerica-hcls-demo.us-west-2.aws.snowflake.app |
| 00:04 | laptop agent live | PASS | heartbeat 11s |
| 00:04 | press Reset to Day 0 | PASS |  |
| 05:43 | reset done, Day 0 | PASS | 338s,  plan wake text, Day-0 baseline  PASS    enabled; wake text starts the plan; baseline = Day-0 on_track#283 /  / ALL PASS; MLR 86.83% on_track |
| 05:43 | press 1 Hand to Chief of Staff | PASS |  |
| 06:46 | CoS posts [Kickoff] + 1 [Goal proposal] | PASS | 62s; kickoff True |
| 08:07 | Chief Actuary approves in Slack: 1 goal live | PASS | 1 approvals, 60s; goals_live 1 |
| 08:07 | press 2 vendor resends September file | PASS |  |
| 08:25 | MLR breaches the band from the DQ issue alone | PASS | MLR 88.43% breach |
| 11:38 | Data Quality opens Jira + [Decision] | PASS | 193s; COCD-26 To Do |
| 13:07 | approved remediation: back in band | PASS | 73s; MLR 86.83% on_track |
| 15:08 | Fix-it PR opened, linked to Jira | PASS | 121s; https://github.com/sfc-gh-jrag/goal-driven-actuary-demo/pull/13 |
| 15:08 | press 2b Approve + merge PR | PASS |  |
| 16:36 | PR merged + gated deploy: Part 1 goal met | PASS | 88s; deploy in_progress |
| 16:36 | press 3 Run February close | PASS |  |
| 16:56 | February close: real OP trend on clean data | PASS | MLR 88.66% breach |
| 18:58 | bots price options; OPT-4 floor-blocked | PASS | 122s; OPT-1 lands 86.50, OPT-4 84.70 |
| 23:58 | ACTUARIAL approves OPT-1: filed in Plan Ops via MCP | PASS | 71s; action QUEUED |
| 23:58 | UM Director accepts in Plan Operations | PASS | RA-20261220-OPT-1 HTTP 200 |
| 26:25 | agent activate_policy; mirror shows ACTIVE | PASS | 146s; pipeline [('OPT-1', 'ENABLED', 'ACTIVE')] |
| 26:49 | monitoring in place: Part 2 goal met | PASS | 24s; https://snowflake.slack.com/archives/C0CSRM36PK9/p1797773085347209 |
| 27:49 | CoS drafts next month's review update | PASS | 59s; https://snowflake.slack.com/archives/C0CSRM36PK9/p1797773138340079 |
| 27:49 | press 4 Fast-forward 3 closes (simulated) | PASS |  |
| 28:37 | simulated 3 months later: realized vs ramp | PASS | MLR 87.00% on_track; ramp [(1, '0.40', '0.400'), (2, '0.75', '0.750'), (3, '0.90', '0.900')] |
| 28:38 | one cleanup [Decision], one options [Decision], nothing else | PASS | cleanup ['1797772152.043989'], options ['1797772845.917319'], other [] |

ALL PASS
