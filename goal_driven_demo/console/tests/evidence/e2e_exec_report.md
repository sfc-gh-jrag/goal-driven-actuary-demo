# Exec story E2E

2026-12-24 14:43Z, https://pwkzb2fz6qsoe-apps.sfsenorthamerica-hcls-demo.us-west-2.aws.snowflake.app

| t | took | Step | Result | Detail |
|---|---|---|---|---|
| 00:07 | 0m 07s | exec story loads (deployed SAR, /) | PASS | https://pwkzb2fz6qsoe-apps.sfsenorthamerica-hcls-demo.us-west-2.aws.snowflake.app |
| 00:23 | 0m 16s | laptop agent live | PASS | heartbeat 31s |
| 00:24 | 0m 01s | press Reset | PASS |  |
| 00:25 | 0m 01s | reset progress panel shows at once | PASS | What's happeningResettingPutting the whole demo back to the start…Open ↗Go to The loop → |
| 02:22 | 1m 57s | reset done, Day 0 | PASS | 116s; MLR 86.83% on_track |
| 02:22 | 0m 00s | reset panel clears when the reset really finishes | PASS | 0s after |
| 02:22 | 0m 00s | press 'become a goal-driven enterprise' | PASS |  |
| 02:22 | 0m 00s | screen moves to the goal at once | PASS | 90 ms |
| 03:42 | 1m 20s | app shows: goal coined from the bot's draft, owner asked (real Slack post) | PASS | 80s |
| 03:44 | 0m 02s | bot drafted the goal itself; posted to the owner's channel from the persona directory | PASS | Chief Actuary -> #demo-gd-chief-actuary; Hold Medicare Advantage MLR between 86% and 87% through the 2027 bid; lines [4, 6, 8, 10] |
| 03:44 | 0m 00s | status bar: waiting on the goal owner | PASS | What's happeningWaiting on the Chief Actuaryto approve the goal (via Slack, #demo-gd-chief-actuary)Open ↗Go to The loop → |
| 03:45 | 0m 01s | app shows the Chief Actuary's approval the moment it lands (before the bots act) | PASS | 0s after the Slack reply |
| 03:50 | 0m 05s | app reflects the Chief Actuary's Slack approval: goal live | PASS | 1 reply, 5s |
| 06:52 | 3m 02s | press Scenario 1 | PASS |  |
| 07:04 | 0m 12s | app shows MLR out of band | PASS | MLR 88.43% breach |
| 09:30 | 2m 26s | app shows: waiting on the Data Steward (real request posted) | PASS | 145s |
| 09:30 | 0m 00s | status bar: waiting on the Data Steward | PASS | What's happeningWaiting on the Data Stewardto approve the cleanup (via Slack). In parallel, the Fix-it Bot is preparing the code fix…Open ↗Go to Data problem → |
| 09:48 | 0m 18s | app shows the Data Steward's approval the moment it lands (before the bots act) | PASS | 18s after the Slack reply |
| 10:24 | 0m 36s | app reflects the Data Steward's approval: data cleaned, back in band | PASS | MLR 86.83% on_track |
| 10:24 | 0m 00s | app shows the Fix-it Bot's code change, waiting on the code owner | PASS | https://github.com/sfc-gh-jrag/goal-driven-actuary-demo/pull/56 |
| 10:24 | 0m 00s | status bar: waiting on the code owner | PASS | What's happeningWaiting on the code ownerto review and approve the code change (via GitHub)Open ↗Go to Data problem → |
| 10:29 | 0m 05s | code owner approves + merges in GitHub (outside the app) | PASS | PR #56 |
| 11:59 | 1m 30s | app reflects the merge and the automatic release to production | PASS | 90s; in_progress |
| 12:43 | 0m 44s | press Scenario 2 | PASS |  |
| 13:09 | 0m 26s | app shows MLR out of band again (clean data) | PASS | MLR 88.66% breach |
| 16:49 | 3m 40s | app shows: options priced, waiting on the Chief Actuary | PASS | 220s |
| 16:49 | 0m 00s | status bar: waiting on the Chief Actuary (options) | PASS | What's happeningWaiting on the Chief Actuaryto decide on the options (via Slack)Open ↗Go to Data problem → |
| 17:02 | 0m 13s | app shows the Chief Actuary (options)'s approval the moment it lands (before the bots act) | PASS | 12s after the Slack reply |
| 17:52 | 0m 50s | app reflects the Chief Actuary's approval: handed to the UM team | PASS | 50s |
| 17:52 | 0m 00s | status bar: waiting on the UM Director | PASS | What's happeningWaiting on the UM Directorto accept the new policy (via the UM application)Open ↗Go to Data problem → |
| 17:53 | 0m 01s | UM Director accepts in the UM application (outside the app) | PASS | RA-20261224-OPT-1 HTTP 200 |
| 18:58 | 1m 05s | app reflects the UM accept: policy active + monitoring | PASS | 65s |
| 20:50 | 1m 52s | simulated epilogue runs on its own: back in band | PASS | MLR 87.00% on_track |
| 20:50 | 0m 00s | status bar: back in the band, with MLR close by close | PASS | What's happeningBack in the bandThree closes on, MLR is 87.0% (88.9% → 88.3% → 88.2% → 87.0%): the savings came in as planned.Open ↗Go to The loop → |
| 20:50 | 0m 00s | no app approve buttons exist | PASS |  |
| 20:50 | 0m 00s | one cleanup and one options request in Slack | PASS | {'cleanup': ['1798122700.740929'], 'options': ['1798123162.956459']} |
| 20:52 | 0m 02s | Slack: at most one 'Done' per approval thread | PASS | {'1798122700.740929': 1, '1798123162.956459': 0} |
| 20:52 | 0m 00s | Slack: every $ figure in the approval threads is a real option's | PASS | all match GD_OPTIONS |
| 20:53 | 0m 01s | GitHub: one green Fix-it run, no red X | PASS | ['success'] |

## Slowest steps

| took | Step |
|---|---|
| 3m 40s | app shows: options priced, waiting on the Chief Actuary |
| 3m 02s | press Scenario 1 |
| 2m 26s | app shows: waiting on the Data Steward (real request posted) |
| 1m 57s | reset done, Day 0 |
| 1m 52s | simulated epilogue runs on its own: back in band |
| 1m 30s | app reflects the merge and the automatic release to production |
| 1m 20s | app shows: goal coined from the bot's draft, owner asked (real Slack post) |
| 1m 05s | app reflects the UM accept: policy active + monitoring |

ALL PASS
