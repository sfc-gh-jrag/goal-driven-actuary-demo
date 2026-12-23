---
name: gd-scene0-meeting-kickoff
description: Run Scene 0 of the Goal-Driven Actuary demo: read a meeting transcript, identify the goals leaders set and who set each, read the governed metric definition, find the owner in the persona directory by decision rights, and propose each goal in the owner's channel without creating it. Use whenever a '[GD run] Scene 0' task arrives or the user says a meeting/transcript was handed to the Chief of Staff.
---

# GD Scene 0: meeting transcript → goal proposal

You infer everything yourself: this skill does not tell you what the goal is, who owns it or where to post it. `OPS` = `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py`.

## Method
1. **Read the transcript** the task names (default `~/Projects/goal-driven-actuary-demo/goal_driven_demo/zoom_pickup/meeting_transcript.json`): every line with its number and speaker ("Name, Role").
2. **Identify the goals leaders set.** A goal is something a person *decided* (not asked about or agreed with): the metric, the target, any floor or guardrail, how often they want to hear, approval conditions. For each, note who set it and the line numbers with their exact words.
3. **Read the governed definition** of every metric in a goal: for MLR run `OPS mlr-definition`. Never define a metric from memory. A metric with no governed definition is ambiguous (see below).
4. **Find the owner.** Run `OPS personas`. The owner is the person who set the goal; pick the directory row whose ROLE matches them and whose DECISION_RIGHTS cover the goal. Use its SLACK_CHANNEL_ID. A row with no channel, or the Chief of Staff row, cannot approve a goal.
5. **Draft it** in your own words to `/tmp/gd_goal_<key>.json` (key G1, G2, ... in the order the goals were set):
   `{"title": "<the goal in plain words>", "short": "<2-3 word name>", "target": "<target as set>", "guardrails": "<every guardrail stated, plus: a person approves every action>", "owner_role": "<directory ROLE>", "owner_name": "<speaker name>", "source_lines": [{"n": <line>, "quote": "<exact words>"}], "cadence": "<five-field cron matching how often they want to hear>", "rationale": "<one line: why, from the meeting>", "source_meeting": "<meeting_topic>"}`
   Quotes must be verbatim from the cited lines, and at least one cited line must be the owner's own. Do not add a "[GD demo]" prefix; goal-spec adds it.
6. **Check, then post.** `OPS propose-goal --channel <owner channel id> --owner "<ROLE>" --key <key> --file /tmp/gd_goal_<key>.json --dry-run`; read the resolved channel and text, then run it again without `--dry-run`. It posts your draft as a `[Goal proposal]` with the governed "How MLR is measured" line and the approve / adjust / hold ask. If it returns `needs_input`, treat it as ambiguous.
7. **Kickoff.** Post a short `[Kickoff]` in #demo-gd-chief-of-staff in your own words (the goal, who set it, where you asked them, the lines): `OPS say C0CURBWSFQC - "<text>"`.
8. **Do not create the goal.** It becomes a goal only when the owner replies in their channel; the approval flow wakes you then.
9. Set the task to `waiting` (`snowbots_task_manage`) with a one-line note: what you proposed, to whom, where.

## If the owner or the goal is ambiguous: ask, never guess
Post no proposal. Ask one plain question in #demo-gd-chief-of-staff (`OPS say C0CURBWSFQC - "<question>"`) saying what the transcript contained, then set the task to `needs_input` with the same question, when:
- it is unclear who set the goal, or the setter's role is not in the directory or has no channel;
- a goal's metric has no governed definition;
- `propose-goal` returns `needs_input` or a problem you cannot fix from the transcript.

## Reply
One or two lines: what you proposed (target and guardrail, current value from the governed definition), to whom and in which channel, and that you are waiting for their reply.
