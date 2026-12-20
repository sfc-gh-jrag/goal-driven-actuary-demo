# GD two-part E2E through the presenter console

2026-12-20 12:57Z, console https://pwkzb2fz6qsoe-apps.sfsenorthamerica-hcls-demo.us-west-2.aws.snowflake.app

| t (mm:ss) | Step | Result | Detail |
|---|---|---|---|
| 00:04 | console loads (deployed SAR) | PASS | https://pwkzb2fz6qsoe-apps.sfsenorthamerica-hcls-demo.us-west-2.aws.snowflake.app |
| 00:08 | laptop agent live | PASS | heartbeat 3s |
| 00:08 | press Reset to Day 0 | PASS |  |
| 02:29 | reset done, Day 0 | PASS | 141s,  plan wake text, Day-0 baseline  PASS    enabled; wake text starts the plan; baseline = Day-0 on_track#260 /  / ALL PASS; MLR 86.83% on_track |
| 02:29 | press 1 Hand to Chief of Staff | PASS |  |
| 03:22 | CoS posts [Kickoff] + 1 [Goal proposal] | PASS | 53s; kickoff True |
| 04:31 | Chief Actuary approves in Slack: 1 goal live | PASS | 1 approvals, 48s; goals_live 1 |
| 04:31 | press 2 vendor resends September file | PASS |  |
| 04:50 | MLR breaches the band from the DQ issue alone | PASS | MLR 88.43% breach |
| 07:40 | Data Quality opens Jira + [Decision] | PASS | 169s; COCD-25 To Do |
| 09:31 | approved remediation: back in band | PASS | 95s; MLR 86.83% on_track |
| 11:18 | Fix-it PR opened, linked to Jira | PASS | 107s; https://github.com/sfc-gh-jrag/goal-driven-actuary-demo/pull/12 |
| 11:19 | press 2b Approve + merge PR | PASS |  |
| 12:46 | PR merged + gated deploy: Part 1 goal met | PASS | 86s; deploy in_progress |
| 12:46 | press 3 Run February close | PASS |  |
| 13:05 | February close: real OP trend on clean data | PASS | MLR 88.66% breach |
| 14:31 | bots price options; OPT-4 floor-blocked | PASS | 86s; OPT-1 lands 86.50, OPT-4 84.70 |
| 17:43 | ACTUARIAL approves OPT-1: filed in Plan Ops via MCP | PASS | 85s; action QUEUED |
| 17:43 | UM Director accepts in Plan Operations | PASS | RA-20261220-OPT-1 HTTP 200 |
| 19:30 | agent activate_policy; mirror shows ACTIVE | PASS | 107s; pipeline [('OPT-1', 'ENABLED', 'ACTIVE')] |
| 20:07 | monitoring in place: Part 2 goal met | PASS | 36s; https://snowflake.slack.com/archives/C0CSRM36PK9/p1797771359596889 |
| 21:07 | CoS drafts next month's review update | PASS | 59s; https://snowflake.slack.com/archives/C0CSRM36PK9/p1797771414335629 |
| 21:07 | press 4 Fast-forward 3 closes (simulated) | PASS |  |
| 21:48 | simulated 3 months later: realized vs ramp | PASS | MLR 87.00% on_track; ramp [(1, '0.40', '0.400'), (2, '0.75', '0.750'), (3, '0.90', '0.900')] |
| 21:48 | one cleanup [Decision], one options [Decision], nothing else | PASS | cleanup ['1797770613.402359'], options ['1797771133.336889'], other [] |

ALL PASS
