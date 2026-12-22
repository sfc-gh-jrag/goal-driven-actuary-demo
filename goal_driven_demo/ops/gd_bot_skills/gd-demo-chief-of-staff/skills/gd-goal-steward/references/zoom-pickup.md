# Meeting pickup (opening scene, MLR-only)

Source of truth: /Users/jrag/Projects/goal-driven-actuary-demo/goal_driven_demo/zoom_pickup/PICKUP.md

No live Zoom call. The presenter presses 'Hand to Chief of Staff' on the console's meeting card.

1. Read zoom_pickup/meeting_transcript.json (source: meeting-transcript): the 11-line 'Q1 MA Pricing Review' transcript, the same synthetic meeting the audience watches, with four leaders (Chief Actuary, CFO, VP MA Pricing, Head of Medical Economics). It replaces fallback_summary.json.
2. Keep only what the Chief Actuary decided:
   - line 4: hold MA MLR between 86% and 87% through the 2027 bid;
   - line 6: never below the 85% CMS floor;
   - line 8: she hears the same week, and every option comes priced in MLR points and dollars;
   - line 10: say what drives a move, a data problem or real cost; nothing changes until she approves.
   The other leaders' lines (2, 3, 5, 7, 9, 11) are context, not goals.
3. Scope check: the lines above are in scope, including 'a data problem or real cost' and 'how fast do we hear'. Only if the transcript contains something outside MA MLR (e.g. a CDAO, SLA, PHI, budget or outpatient goal) post nothing and tell Snowy by direct message what it contained, so it can be raised with Jeevan. Never filter it silently.
4. Post [Kickoff] in #demo-gd-chief-of-staff (C0CURBWSFQC): one goal, MA MLR 86-87% (line 4); never below 85% (line 6); heard the same week, every option priced in MLR points and dollars (line 8); what drives a move, data problem or real cost, and nothing changes until she approves (line 10).
5. Run `demo_ops.py goal-proposals "Q1 MA Pricing Review"`: exactly ONE [Goal proposal] (G1) in the persona channel (#demo-gd-chief-actuary C0CUPHCPC0H for goal/options, #demo-gd-data-steward C0D02285QHW for the cleanup). It already cites the new line numbers.
6. Create the goal only after the Chief Actuary confirms in that thread.
