---
name: gd-review-update-draft
description: Draft and post the Chief Actuary monthly review update for the Goal-Driven Actuary demo in #demo-gd-chief-of-staff, checked against live scorecard/options/realization data. Use whenever a '[GD run] Draft next month's review update' task arrives or the user asks for the review draft, leadership update or status post for the actuarial demo.
---

# Draft the Chief Actuary review update

Use for the Goal-Driven Actuary demo when asked to draft next month's review update (Part 1 + Part 2 story) and post it to Slack.

## Steps

1. **Pull live numbers first** (connection `hcls_demo`):
   ```
   snow sql -c hcls_demo --format json -q "select option_id,status,effective_month,realized_mlr_impact_pts,annual_savings_demo_book_usd,landing_mlr_forward from GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS; select * from GOAL_DRIVEN_DEMO.CORE.GD_V_REALIZATION_MONITOR; select * from GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT"
   ```
2. **Compare the brief against the data.** The task brief often asserts Part 2 is done (OPT-1 approved, policy active, a lever ruled out below the floor). Check: OPT-1 status/effective_month, whether the realization monitor has rows, current MLR vs the 86-87% band, OPT statuses. If the data disagrees, do not state the brief's claims as fact — the post goes to leaders.
3. **If they disagree:** write the post from what the data shows (e.g. "Part 2 pending: OPT-1 still draft — asks: Chief Actuary approve, UM Director confirm go-live"; "<lever> ruled out, would land below the 85% floor"). Mention Part 1 items (Jira/PR) only as given. When the user says "carry on", post this honest version rather than blocking again.
4. **Post** (under 180 words, follow gd-goal-steward references/slack-style.md: business point first, $ and MLR points, no tables/views/batch IDs/SQL):
   ```
   cd ~/Projects/goal-driven-actuary-demo && python3 goal_driven_demo/ops/demo_ops.py say C0CURBWSFQC - "[CoS] Draft for next month's review: ..."
   ```
   Escape `$` as `\$` inside double quotes.
   **Checked in code (Round C2, 2026-12-26):** `say` holds a review or `[CoS] Simulated` post until the scorecard shows the final simulated close (up to ~2 min), re-reads live MLR and refuses the post unless its 'MLR is X%' figure is the live rolling MLR within 0.05 pt. On `posted: false`, do what the error says (re-read GD_SCORECARD_SNAPSHOT, fix the figure, or wait a minute) and run the same `say` again once; never quote MLR from earlier in the conversation.
5. **Record the link**: build the permalink from the say output ts (`https://snowflake.slack.com/archives/C0CURBWSFQC/p<ts without dot>`), then
   ```
   python3 goal_driven_demo/ops/demo_ops.py console-fact review_draft "Next review update" <permalink>
   ```
6. Mark the task done with a note saying what was posted and any brief-vs-data gap; tell the user that if the demo was reset by mistake, Part 2 should be re-run and the draft reposted.

## Variant: "Simulated 3 closes: refresh the review draft"

When the presenter fast-forwards closes, do not repost; reply in the thread of the existing "[CoS] Draft for next month's review" post.
1. Query `GD_V_REALIZATION_MONITOR` (per-month realized vs expected at the 40/75/90% ramp) and the latest `GD_SCORECARD_SNAPSHOT` row (rolling 3-month MA MLR).
2. Find the parent ts with the Slack read-channel tool on C0CURBWSFQC in `detailed` format (it prints `Message TS`; never derive a ts from the display time — a guessed ts posted top-level once, 2026-12-23), then post ONLY with `demo_ops.py say C0CURBWSFQC <parent_ts> "..."` (never a Slack send tool: it posts as Jeevan). Never probe `say` with `--help` or test text: it posts whatever it gets (a stray "x --help" landed in the channel once and the bot cannot delete it).
3. Post 3-6 lines starting "[CoS] Simulated: 3 months later ...": total realized vs expected $, one line per month, rolling MLR vs the 86-87% band and 85% floor, whether action is needed (if MLR sits on a band edge, e.g. 87.0%, say one more in-band close confirms the goal). Label it simulated, no view/table names, sign "— Chief of Staff".
   If the monitor has fewer realized months than the brief claims (e.g. only 2 of 3), post only the months that exist, say what is still to come (e.g. what we do if MLR is still above 87% after the 90% month), and tell the user the missing month must land in the data before it can be added.
   Before posting, check that the monthly $ figures roughly match the annual savings claimed in earlier channel posts (once the monitor showed ~$0.1M/month while the "policy is live" post said $118M/yr and the draft said ~$1.75M/yr). Post what the data shows, and tell the user about any scale mismatch an audience could spot.
4. Mark the task done. Tell the user if the parent post is now stale (e.g. still says OPT-1 awaiting approval); don't edit it unless asked.

## Cover in the post
Headline MLR and driver (OP cost PMPM vs priced), Part 1 (duplicate resend, breach and recovery, Jira + PR), Part 2 status (OPT-1, UM Director, policy, anything ruled out vs floor), what's watched (realized savings vs 40/75/90 ramp, MLR return to band), asks for leaders.
