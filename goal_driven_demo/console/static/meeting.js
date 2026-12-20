// Opening meeting-notes card (MEETING_NOTES_SPEC.md, MLR-only), shown verbatim. Same text as zoom_pickup/fallback_summary.json.
window.GD_MEETING = {
 "title": "Q1 MA Pricing Review",
 "attendees": "Chief Actuary, Actuarial team",
 "lines": [
  {
   "n": 1,
   "who": "Chief Actuary",
   "line": "Quick one before the Q1 close. MA MLR is running about eighty-six and a half percent rolling, inside the eighty-six to eighty-seven our 2027 bid assumes. I want it held in that band through the bid.",
   "trace": "G1: MA MLR 86-87%"
  },
  {
   "n": 2,
   "who": "Chief Actuary",
   "line": "And never below eighty-five. That's the CMS floor; I don't want to explain a rebate to CMS.",
   "trace": "G1 guardrail: 85% CMS floor"
  },
  {
   "n": 3,
   "who": "Chief Actuary",
   "line": "If it moves, every option comes to me priced in MLR points and dollars.",
   "trace": "G1 guardrail: options priced in MLR pts and $"
  },
  {
   "n": 4,
   "who": "Chief Actuary",
   "line": "And nothing moves without our approval. Have the Chief of Staff watch MLR and check with us in Slack.",
   "trace": "G1 guardrail: human approval in Slack"
  }
 ],
 "summary": "MA MLR is in band (about 86.5% rolling vs the 86-87% the 2027 bid assumes). One goal (G1): hold MA MLR in the 86-87% band through the bid, never below the 85% CMS floor. Every option is priced in MLR points and dollars, and nothing moves without approval."
};
