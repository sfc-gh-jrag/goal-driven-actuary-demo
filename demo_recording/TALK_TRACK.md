# Goal-Driven Actuary Demo v2: Talk Track (two-part story, ~12 min)

Illustrative synthetic data on a $5B Medicare Advantage book. Voice: Kokoro af_heart.
Say: "Cortex" = KOR-tex; MLR = M-L-R; PMPM = P-M-P-M; IBNR = I-B-N-R; CMS = C-M-S; CDAO = C-D-A-O; UM = U-M.
Drive it all from the **GD Presenter Console** (share only the console; pop out the notes with **Notes ↗** or **P**).
Each section matches one console narrative card. Times are approximate.

## 0. Goal-setting meeting (0:00-1:30) | Console button 1 · clip or Zoom pickup
"Every quarter the C-D-A-O and the Chief Actuary agree their targets in one review. Watch what the agent takes from it."
"Hold M-L-R in the eighty-six to eighty-seven percent band through the 2027 bid, never below the eighty-five percent C-M-S floor. Keep Tier-1 data on time and masked, and spend fifteen percent under budget. And one warning from the C-D-A-O: vendors have resent files before, so check the data before anyone reprices."

## 1. The agent proposes the goals (1:30-2:15) | [Kickoff] in #demo-gd-chief-of-staff + [Goal proposal] in #demo-gd-chief-actuary
"The Chief of Staff read the summary and turned each next step into a proposed goal: target, guardrails, owner, cadence and the bots that do the work. It doesn't decide what it works toward. Nothing is being watched yet."

## 2. Leaders approve (2:15-3:00) | Reply "approve" in each thread · console goal tiles green
"One reply in Slack and the goals are live, with who approved them, when, and from which meeting. All five metrics are on track: M-L-R eighty-six point eight."

## Part 1: a data problem

## 3. The vendor resends September's file (3:00-4:00) | Console button 2 · MLR tile turns red, band chart jumps
"A claims vendor resends September's file. It lands through intake, and intake has no duplicate guard, so eighteen hundred and forty-two lines load twice. M-L-R jumps from eighty-six point eight to eighty-eight point four. Out of band, from a data problem alone. Nothing about medical cost changed."

## 4. Data Quality opens Jira (4:00-4:45) | CoS plan post · Jira COCD incident under epic COCD-8
"The agents don't reprice anything. The question comes first: is this bad data or real cost? Data Quality traces the jump to a duplicate batch and opens a Jira incident with the evidence."

## 5. Approved remediation (4:45-5:30) | [Decision] in #demo-gd-data-steward · "approve" · MLR tile green
"Nothing gets deleted on a bot's say-so. The Claims Data Steward approves in Slack, and only then does one governed procedure quarantine the copies, never the original, and rerun the close. M-L-R is back at eighty-six point eight. No pricing action needed."

## 6. The PR makes sure it can't happen again (5:30-6:30) | GitHub PR · console "Approve + merge PR" · gated PROD deploy
"Jira fixed the data today; the PR makes sure it can't happen again. The Fix-it bot opened a pull request with a duplicate guard, linked to the ticket. The code owner approves and merges, and the gated release ships it to production. Part one goal met: back in band, and the guard is live."

## Part 2: a business problem

## 7. February close (6:30-7:30) | Console button 3 · MLR and OP red, SLA and PHI green
"February close. This time the data is clean: every quality check passes. And M-L-R still breaches, eighty-eight point seven. This is real: Lakeside's outpatient infusion costs are running twenty-seven percent over priced. Same scorecard, different cause, so different specialists: Trend Analyst and Reserving."

## 8. Priced options; the Chief Actuary approves (7:30-8:45) | Options [Decision] · "approve OPT-1" · console Options tab
"The bots price four options in M-L-R points and dollars. Site-of-care steering for infusion lands at eighty-six point five, about a hundred and twenty million a year on the book. Dropping Lakeside from the network would go under the eighty-five percent floor, so it's blocked, no matter who asks. The Chief Actuary approves option one."

## 9. The UM Director accepts (8:45-9:30) | Plan Operations work queue · Accept
"The agent files it in Plan Operations, where U-M work really happens. It can't switch anything on by itself. The U-M Director reviews it and accepts: a human decision in the system of record."

## 10. Policy active, in Snowflake (9:30-10:15) | Console Options tab · GD_V_OPS_PIPELINE row ACTIVE
"Only after that acceptance does the agent activate the policy, through M-C-P. The Postgres mirror brings it into Snowflake in about a minute, and the pipeline view shows it active."

## 11. Monitoring (10:15-11:00) | Monitoring post in #demo-gd-chief-of-staff · console Monitoring tab · END OF LIVE DEMO
"Part two is met when the policy is live and watched, not when M-L-R is back. From here the bots check realized savings at every close against the ramp we expect: forty percent in month one, seventy-five in month two, ninety from month three. If we fall behind, the Chief Actuary hears about it first."

## 12. Epilogue: Simulated, 3 months later (optional, 11:00-11:30) | Console button 4 (labelled simulated)
"This part is simulated: three closes fast-forwarded. Savings follow the ramp, and M-L-R is back at eighty-seven."

## 13. Close (11:30-12:00) | CoS "Draft for next month's review" post
"And the loop closes where it started. The Chief of Staff has drafted the update for next month's review: what moved, why, what the leaders approved, and what is still being watched."
