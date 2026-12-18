# Goal-Driven Actuary Demo: E2E Walkthrough Talk Track (~11.5 min)

Illustrative synthetic data on a $5B Medicare Advantage book. Voice: Kokoro af_heart.
Say: "Cortex" = KOR-tex; MLR = M-L-R; PMPM = P-M-P-M; IBNR = I-B-N-R; CMS = C-M-S; CDAO = C-D-A-O.

## 0. Where work starts (0:00-0:45) | Zoom recording "Q1 MA Pricing Review", AI Companion summary, [Kickoff] post, two [Goal proposal] posts in #demo-gd-approvals, the empty Goals page, the "approve" replies, then the Goals page with both goals live
"It starts where work starts: a pricing review on Zoom. AI Companion captures the decisions, and the Chief of Staff turns them into proposed goals."
"Three next steps come out of the meeting: check the Lakeside feed, bring priced options that never go below the eighty-five percent floor, and rerun only the slice you need. Each one lands with the bot that owns it."
"But a bot doesn't get to decide what it's working toward. Each goal arrives as a proposal: the target, the guardrails, the owner, how often to check, and which bots do the work. Right now, nothing is watching."
"The owner reads it and replies. One word: approve. Or adjust it, and the change goes into the goal. Only then does the goal go live, with who approved it, when, and which meeting it came from."

## 1. Open (0:45-1:15) | SnowBots home, Goals page
"Every health plan runs on a handful of numbers. For Medicare Advantage, the big one is the medical loss ratio. On a five billion dollar book, one point of M-L-R is worth about fifty million dollars. So what if that number had a team watching it, all day, every day?"
"Here's one goal, in plain English: keep MA M-L-R in the eighty-six to eighty-seven percent band, and never below the eighty-five percent C-M-S floor. Alongside it sits the C-D-A-O's goal: trusted, AI-ready data, on budget."

## 2. The team (1:15-2:00) | Bots sidebar, each bot's skill
"The Chief of Staff bot owns both goals. It doesn't do the work; it routes it. Five specialists do the work: data trust and lineage, trend analysis, FinOps, reserving, and a fix-it engineer. Each one has a skill: a repeatable, governed procedure, not a prompt."
"Everything they read and change lives in Snowflake, and every change is audited."

## 3. The event (2:00-3:00) | Scorecard card, goal update
"Now something happens. A Lakeside Health infusion spike lands, plus a duplicate batch from the same feed. The scorecard flips: M-L-R above eighty-nine percent, outpatient P-M-P-M over five hundred dollars against three oh three priced, and the Tier-1 data S-L-A at risk."
"The goal had been quiet. It only wakes when this scorecard changes, and that read takes under a second."

## 4. The data fix, in Jira (3:00-4:15) | CoS plan post, Jira COCD incident, [Decision] in #demo-gd-approvals, Slack reply "approve", ticket moving to Done
"The Chief of Staff's first question isn't about money. It's simpler: is this bad data, or bad code?"
"Before anyone does any math, the data bot checks the feed. Eighteen hundred and forty-two claim lines arrived twice, a copy of a clean Lakeside batch. It opens a Jira incident with the evidence: the duplicate count, sample keys, the original batch, and the impact. Those copies alone add almost a quarter point of M-L-R."
"Nothing gets deleted on a bot's say-so. The Chief of Staff asks the claims data steward, in Slack. One word: approve."
"Now one governed procedure quarantines only the copies, never the original, reruns the close, and writes the before and after onto the ticket. M-L-R goes from eighty-nine point two three to eighty-nine flat, and the incident closes. No code changed. That's operational maintenance, done the way an auditor would want it."

## 5. The code fix, as a pull request (4:15-5:45) | GitHub PR from the Fix-it bot, CI plan comment, Approve, Merge, "Intake DCM: deploy to PROD" run, snow dcm test PASS, replay rejected
"But clean data today doesn't help next month. So the fix-it engineer asks why ingest let a duplicate in at all, and opens a pull request. It adds a duplicate guard to the intake procedure and a test, and it links back to the Jira ticket."
"CI posts the plan right on the pull request: one procedure changed, nothing dropped. That's the whole blast radius, in plain sight before anyone says yes."
"Then the humans take over. A code owner reviews and approves, and merges. A release owner starts the production deploy, and the pipeline checks both approvals before it touches anything."
"It plans, deploys with drops blocked, and runs the data-quality test. Pass."
"And the proof: we replay that same duplicate file into production intake. Eighteen hundred and forty-two lines, every one rejected. Jira fixes the data today; the PR makes sure it can't happen again."

## 6. Act 1: from alarm to decision (5:45-7:45) | Workflow run, step by step
"Now the math, on data we trust. Step two: the trend analyst finds the driver. It's Lakeside's infusion line, paid at a percent of charges with a nine and a half percent escalator. It drafts four priced options."
"And here's the guardrail. Option four, dropping Lakeside from the network, saves the most money. But it lands at eighty-four point seven percent, below the C-M-S floor. So the bot refuses it, in writing, and says why."
"Step three: FinOps spots a goal collision. Rerunning everything would blow the C-D-A-O's budget, so it scopes a targeted slice for about a hundred dollars of compute instead."
"Step four: reserving turns it into dollars. Option one lands at eighty-six and a half percent, worth about a hundred and fifty million a year, and it drafts the memo for the actuary to sign."
"Then the bots stop. A human decides."

## 7. Approval and action (7:45-8:45) | Approval card, Fix-it output, Jira
"The Chief Actuary and the C-D-A-O approve option one. Only then does the fix-it engineer apply it, open a Jira ticket under the demo epic, and post the before-and-after scorecard. The outpatient trend is back under pricing, and the CFO office gets the brief by email."

## 8. Act 2: the goal keeps watching (8:45-9:45) | Act 2 run
"But the goal isn't done. M-L-R is a rolling three-month number, and December is still in the window. So the goal keeps checking, re-reserving each month, until M-L-R is back in band. Goals don't fire and forget."

## 9. Act 3: learning a guardrail (9:45-10:45) | Act 3 run, thresholds note
"Finally, a leader pushes for the cheapest option again. The bot refuses again, and asks the Chief Actuary to set an internal warning at eighty-five and a half percent. Once that's approved, the Chief of Staff writes it into its pinned thresholds, so the old rule stays visible. Next time, it flags trouble before it gets close."

## 10. Close (10:45-11:30) | Drive folder, Confluence page
"So one goal in plain language set a team to work across Snowflake, Slack, Jira, GitHub, Drive and Confluence. It stayed inside the guardrails, and humans signed every decision. That's goal-driven enterprise AI, on data you already trust."
