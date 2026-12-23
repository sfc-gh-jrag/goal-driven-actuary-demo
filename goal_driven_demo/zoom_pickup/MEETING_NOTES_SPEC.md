# Opening: meeting-notes card "Q1 MA Pricing Review" (console, v1.4 MLR-only)

Decision (Jeevan, 2026-12-18): no Zoom recording, no clip, no live call. The console opens on a **meeting-notes card**.
**MLR-only (Jeevan, 2026-12-18):** one goal, G1 (Chief Actuary): keep MA MLR in the 86-87% band, guardrail the 85% CMS floor. No CDAO goal and no outpatient target.
Button **Hand to Chief of Staff**: the CoS reads the notes and posts ONE `[Goal proposal]` (G1) in
#demo-gd-chief-actuary (C0CUPHCPC0H). Each number is traced to the line it came from (`from line 1: "eighty-six and a half"`).
Jeevan replies `confirm` in that thread, **in #demo-gd-chief-actuary only**, and the goal goes live (MLR on_track, Day 0). Then Part 1 starts.
Part 1 (duplicate batch B-DUP-0917, Jira, fix PR, gated deploy) is the driver of the MLR breach under G1.
**The meeting itself is only about MLR** (Jeevan, 2026-12-18): band, floor, priced options, approval. It has no CDAO, data-trust, Jira/PR-process, outpatient or budget lines; those are not filtered out, they were never said.

## Card content (shown verbatim; also the Drive seed doc)

**Q1 MA Pricing Review**, illustrative demo, synthetic data
Attendees: Chief Actuary, Actuarial team

| # | Speaker | Line | Traced to |
|---|---|---|---|
| 1 | Chief Actuary | "Quick one before the Q1 close. MA MLR is running about eighty-six and a half percent rolling, inside the eighty-six to eighty-seven our 2027 bid assumes. I want it held in that band through the bid." | G1: MA MLR 86-87% |
| 2 | Chief Actuary | "And never below eighty-five. That's the CMS floor; I don't want to explain a rebate to CMS." | G1 guardrail: 85% CMS floor |
| 3 | Chief Actuary | "If it moves, every option comes to me priced in MLR points and dollars." | G1 guardrail: options priced in MLR pts and $ |
| 4 | Chief Actuary | "And nothing moves without our approval. Have the Chief of Staff watch MLR and check with us in Slack." | G1 guardrail: human approval in Slack |

**Summary:** MA MLR is in band (about 86.5% rolling vs the 86-87% the 2027 bid assumes). One goal (G1): hold MA MLR in the 86-87% band through the bid, never below the 85% CMS floor. Every option is priced in MLR points and dollars, and nothing moves without approval.

## Notes for the build
- No pre-written goal (2026-12-23): the Chief of Staff infers it from the transcript and posts its own draft with `demo_ops.py propose-goal`; the owner's channel comes from GD_PERSONA_DIRECTORY. Outpatient PMPM is a driver the plan may cite, never a goal or target.
- `GD_V_GOAL_FINGERPRINT` covers scorecard row 1 only (MLR), so no other metric can wake the bot. Reset applies it.
- No media slot and no "Clip not configured" path. `fallback_summary.json` becomes the summary above (`source: meeting-notes`).

## Approvals rule (standing, Jeevan 2026-12-18): applies to the console, TALK_TRACK and every bot
Every approval or decision goes ONLY to #demo-gd-chief-actuary (C0CUPHCPC0H) as a `[Decision]` post. That covers
goal confirmation (G1), Jira remediation, option approval, PR merge and the PROD release. Never ask for one in the
SnowBots group chat; bots there say at most "approval requested in #demo-gd-chief-actuary: <link>".
- Console: each approval step shows "Waiting for approval in #demo-gd-chief-actuary" with a deep link to that post.
  It has no approve button and no group-chat prompt.
- TALK_TRACK: approvals are narrated as "the [Decision] lands in #demo-gd-chief-actuary" and nowhere else.

## Bots talk in the GD group chat (standing rule, Jeevan 2026-12-18)
The SnowBots group conversation with the six GD demo bots is where the bots talk to each other. Every plan, handoff,
question, finding and status update happens there, visibly, by @mention ("@GD_Data_Quality_Lineage please check the
September feed"). There are no private DMs, and the task board is never the only record. Group messages follow the Slack
style guide (short, human, signed by role). Approvals stay in Slack #demo-gd-chief-actuary (the group only links to them),
and leadership updates stay in the Slack channels.
- Console: the **"Bots at work"** link opens that group chat. Its URL comes from the config value `GD_GROUP_CHAT_URL`
  (SnowBots group conversation link). Until it's set, the link is hidden, not broken.
