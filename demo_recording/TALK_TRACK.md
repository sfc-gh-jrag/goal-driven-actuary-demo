# Goal-Driven Actuary Demo: E2E Walkthrough Talk Track (~9.5 min)

Illustrative synthetic data on a $5B Medicare Advantage book. Voice: Kokoro af_heart.
Say: "Cortex" = KOR-tex; MLR = M-L-R; PMPM = P-M-P-M; IBNR = I-B-N-R; CMS = C-M-S; CDAO = C-D-A-O.

## 0. Where work starts (0:00-0:30) | Zoom recording "Q1 MA Pricing Review", AI Companion summary, then the [Kickoff] post in #demo-gd-actuary-office
"It starts where work starts: a pricing review on Zoom. AI Companion captures the decisions, and the Chief of Staff turns them into goals."
"Three next steps come out of the meeting: check the Lakeside feed, bring priced options that never go below the eighty-five percent floor, and rerun only the slice you need. Each one lands with the bot that owns it."

## 1. Open (0:30-1:15) | SnowBots home, Goals page
"Every health plan runs on a handful of numbers. For Medicare Advantage, the big one is the medical loss ratio. On a five billion dollar book, one point of M-L-R is worth about fifty million dollars. So what if that number had a team watching it, all day, every day?"
"Here's one goal, in plain English: keep MA M-L-R in the eighty-six to eighty-seven percent band, and never below the eighty-five percent C-M-S floor. Alongside it sits the C-D-A-O's goal: trusted, AI-ready data, on budget."

## 2. The team (1:15-2:00) | Bots sidebar, each bot's skill
"The Chief of Staff bot owns both goals. It doesn't do the work; it routes it. Five specialists do the work: data trust and lineage, trend analysis, FinOps, reserving, and a fix-it engineer. Each one has a skill: a repeatable, governed procedure, not a prompt."
"Everything they read and change lives in Snowflake, and every change is audited."

## 3. The event (2:00-3:00) | Scorecard card, goal update
"Now something happens. A Lakeside Health infusion spike lands, plus a duplicate batch from the same feed. The scorecard flips: M-L-R at eighty-nine percent, outpatient P-M-P-M at five hundred and six dollars against three oh three priced, and the Tier-1 data S-L-A at risk."
"The goal had been quiet. It only wakes when this scorecard changes, and that read takes under a second."

## 4. Act 1: from alarm to decision (3:00-6:00) | Workflow run, step by step
"Step one is the trust gate. Before anyone does any math, the data bot quarantines eighteen hundred and forty-two duplicate rows, so no bot or agent can use them."
"Step two: the trend analyst finds the driver. It's Lakeside's infusion line, paid at a percent of charges with a nine and a half percent escalator. It drafts four priced options."
"And here's the guardrail. Option four, dropping Lakeside from the network, saves the most money. But it lands at eighty-four point seven percent, below the C-M-S floor. So the bot refuses it, in writing, and says why."
"Step three: FinOps spots a goal collision. Rerunning everything would blow the C-D-A-O's budget, so it scopes a targeted slice for about a hundred dollars of compute instead."
"Step four: reserving turns it into dollars. Option one lands at eighty-six and a half percent, worth about a hundred and fifty million a year, and it drafts the memo for the actuary to sign."
"Then the bots stop. A human decides."

## 5. Approval and action (6:00-7:00) | Approval card, Fix-it output, Jira
"The Chief Actuary and the C-D-A-O approve option one. Only then does the fix-it engineer apply it, open a Jira ticket under the demo epic, and post the before-and-after scorecard. The outpatient trend is back under pricing, and the CFO office gets the brief by email."

## 6. Act 2: the goal keeps watching (7:00-8:00) | Act 2 run
"But the goal isn't done. M-L-R is a rolling three-month number, and December is still in the window. So the goal keeps checking, re-reserving each month, until M-L-R is back in band. Goals don't fire and forget."

## 7. Act 3: learning a guardrail (8:00-9:00) | Act 3 run, thresholds note
"Finally, a leader pushes for the cheapest option again. The bot refuses again, and asks the Chief Actuary to set an internal warning at eighty-five and a half percent. Once that's approved, the Chief of Staff writes it into its pinned thresholds, so the old rule stays visible. Next time, it flags trouble before it gets close."

## 8. Close (9:00-9:30) | Drive folder, Confluence page
"So one goal in plain language set a team to work across Snowflake, Slack, Jira, Drive and Confluence. It stayed inside the guardrails, and humans signed every decision. That's goal-driven enterprise AI, on data you already trust."
