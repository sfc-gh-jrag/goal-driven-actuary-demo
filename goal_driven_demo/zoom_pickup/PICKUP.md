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

5. **Post** the mapping to #demo-gd-actuary-office (C0CSRM36PK9), headed `[Kickoff] From the Q1 MA Pricing Review`, with the meeting id (or "saved summary").
6. **After the first real recording:** overwrite `fallback_summary.json` with the real summary/next steps, `source: zoom-ai-companion`, meeting id and uuid.
