# Meeting pickup (opening scene, MLR-only)

Run by GD_Demo_Chief_of_Staff when the presenter presses **Hand to Chief of Staff** on the console meeting-notes card.
No Zoom lookup, recording or clip (MEETING_NOTES_SPEC.md).

1. **Read** `fallback_summary.json` in this folder (`source: meeting-notes`): four Chief Actuary lines, summary, next steps.
2. **Check the scope.** The meeting is only about MA MLR (86-87% band, 85% floor, options priced in MLR pts and $, approval).
   If the source you read mentions anything else (CDAO, data trust, Jira/PR process, outpatient, budget), do not filter it
   silently: post nothing yet and tell Snowy in the GD group chat what it contained, so it can be raised with Jeevan.
3. **Post** `[Kickoff] From the Q1 MA Pricing Review` in #demo-gd-chief-of-staff (C0CURBWSFQC): one goal, MA MLR 86-87% (line 1),
   never below 85% (line 2), options priced in MLR points and dollars (line 3), nothing moves without approval (line 4).
   End with: "The proposed goal is in #demo-gd-chief-actuary; nothing watches it until the Chief Actuary approves."
4. **Propose the goal.** Run `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py goal-proposals "Q1 MA Pricing Review"`.
   It posts ONE `[Goal proposal]` (G1) in #demo-gd-chief-actuary (C0CUPHCPC0H). **Do not create the goal here.** After the owner
   confirms in that thread, the approvals watcher starts a `[GD run] Goal approval` task; then call goal_manage action=create with
   the args from `demo_ops.py goal-spec` and ack with `demo_ops.py goal-ack`.
