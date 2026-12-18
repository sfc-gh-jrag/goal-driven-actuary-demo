# Zoom pickup (opening scene, v1)

Run by GD_Demo_Chief_of_Staff at the start of every demo run, **before** `GD_SIM_INJECT`.

1. **Find the meeting.** Zoom `search` / `list_recordings` (last 30 days) for topic "Q1 MA Pricing Review". Take the newest.
2. **Read assets.** `get_meeting_assets(meetingId=<uuid>)` for the AI Companion summary and next steps; if empty, `get_recording_resource(meetingId=<uuid>, types="summary,nextStep")`.
3. **Fallback.** If no meeting, no summary, or any Zoom error: load `fallback_summary.json` in this folder. Say "(from saved summary)" in the post. The demo never stops on Zoom.
4. **Map next steps to goals** (match on keywords, not order):

| Next step contains | Owner bot | Goal |
|---|---|---|
| Lakeside feed / duplicates / quarantine | Data Quality & Lineage | CDAO Tier-1 SLA, data trust gate |
| priced options / MLR / 85% floor | Trend Analyst + Reserving | Chief Actuary MLR 86-87%, floor 85% |
| targeted rerun / no full-book | FinOps | CDAO spend >=15% under budget |

5. **Post** the mapping to #demo-gd-actuary-office (C0CSRM36PK9), headed `[Kickoff] From the Q1 MA Pricing Review`, with the meeting id (or "saved summary"). End it with: "Proposed goals are in #demo-gd-approvals; nothing watches them until the owners approve."
6. **Propose the goals (v1.3: goals only after approval).** Right after [Kickoff], run
   `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py goal-proposals "<meeting topic + id, or saved summary>"`.
   It posts one `[Goal proposal]` per goal in #demo-gd-approvals (C0CSRM35MSB) from `goal_proposals.json`: target, guardrails,
   owner, cadence, bots. **Do not create any SnowBots goal here.** The owner replies `approve`, `adjust <change>` or `reject` in each
   thread; the approvals watcher starts a `[GD run] Goal approval` task, and only then do you call goal_manage action=create with
   the args from `demo_ops.py goal-spec` and ack with `demo_ops.py goal-ack`. If create is ever refused, use action=suggest (Keep/Remove
   in Jeevan's SnowBots inbox) and say so in the thread.
7. **After the first real recording:** overwrite `fallback_summary.json` with the real summary/next steps, `source: zoom-ai-companion`, meeting id and uuid.
