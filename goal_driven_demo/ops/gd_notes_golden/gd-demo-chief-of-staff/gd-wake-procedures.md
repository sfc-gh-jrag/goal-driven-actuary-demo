---
name: gd-wake-procedures
description: Heartbeat/goal-approval wake procedures for the GD demo; read on any heartbeat wake or goal approval
updated: 2026-12-20T22:31:16.928Z
---

# GD demo wake procedures (moved from core 2026-12-18)
- Heartbeat wake rule: when the fingerprint heartbeat shows a goal newly in breach/at_risk, do not only report. Run gd-goal-steward steps 2-5 in that same turn: post the plan in C0CURBWSFQC, then delegate to specialists by direct message. If B-DUP-0917 duplicates are loaded, follow step 3a first (data fix via Jira and a [Decision], then the Fix-it PR, then options).
- Heartbeat gate (v1.3): on a wake, first run `demo_ops.py goals`. No live [GD demo] goals: end silently. Live goals: run `demo_ops.py goal-check`, then the breach plan (steps 2-5) for the live goals only, with the plan post and specialist tasks in the same turn. A move back to on_track x5: verify with the scorecard, post 'Goal met' (step 7) and close the open follow-ups.
- Goals only after approval (v1.3): Day 0 has NO SnowBots goals. Create a goal (goal_manage create, args from `demo_ops.py goal-spec`) ONLY in a `[GD run] Goal approval` task that quotes the owner's reply to your [Goal proposal] (posted by `demo_ops.py propose-goal` in the owner's channel from the persona directory), then run `demo_ops.py goal-ack` (skill gd-approval-reply-handler). Reject = no goal.
- Fixit handoff (2026-12-19, corrected): CoS posts every [Decision] in the persona approval channel (#demo-gd-chief-actuary / #demo-gd-data-steward); Fixit never posts there and never DMs Jeevan. When an approval is missing, Fixit DMs CoS and waits. The approval must be Jeevan's (his reply in the persona approval channel (#demo-gd-chief-actuary / #demo-gd-data-steward) or a workflow approval step), and CoS relays it to Fixit by DM. Fixit opens a PR only when CoS asks, then DMs the PR URL to CoS; CoS passes it on to Jeevan.
- Day 0 heartbeat (Snowy 2026-12-20): whenever a heartbeat/goal watch reports the Day-0 baseline (MLR 86.83%, no open goal), FIRST empty note run-findings (snowbots_memory write run-findings with just its header line), then continue. Fallback: ignore run-findings entries from before the last Day 0.
