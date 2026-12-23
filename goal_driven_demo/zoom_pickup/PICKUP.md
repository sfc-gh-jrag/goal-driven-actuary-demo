# Meeting pickup (opening scene, MLR-only)

Run by GD_Demo_Chief_of_Staff when the presenter presses **Hand to Chief of Staff** on the console meeting-notes card.
No Zoom lookup, recording or clip (MEETING_NOTES_SPEC.md).

1. **Read** `fallback_summary.json` in this folder (`source: meeting-notes`): four Chief Actuary lines, summary, next steps.
2. **Check the scope.** The meeting is only about MA MLR (86-87% band, 85% floor, options priced in MLR pts and $, approval).
   If the source you read mentions anything else (CDAO, data trust, Jira/PR process, outpatient, budget), do not filter it
   silently: post nothing yet and tell Snowy in the GD group chat what it contained, so it can be raised with Jeevan.
3. **Infer and propose (agentic, 2026-12-23).** The Chief of Staff follows skill `gd-scene0-meeting-kickoff`: it infers the goal,
   target, guardrails, cadence and owner (speaker + role, with cited lines) from the transcript, defines the metric with
   `demo_ops.py mlr-definition`, finds the owner's channel with `demo_ops.py personas` (table GD_PERSONA_DIRECTORY), writes its
   own draft JSON and posts it with `demo_ops.py propose-goal --channel <id> --owner "<role>" --key G1 --file <draft.json>` (`--dry-run` first). An owner not in the directory, or
   more than one goal owner, means it posts nothing and asks. Then it posts its own `[Kickoff]` in #demo-gd-chief-of-staff.
4. **Do not create the goal here.** After the owner confirms in that thread, the approvals watcher starts a `[GD run] Goal approval`
   task; then goal_manage action=create with the args from `demo_ops.py goal-spec` (built from the stored draft) and ack with `demo_ops.py goal-ack`.
