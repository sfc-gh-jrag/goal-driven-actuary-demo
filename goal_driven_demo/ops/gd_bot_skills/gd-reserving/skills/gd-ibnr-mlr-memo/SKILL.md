---
name: gd-ibnr-mlr-memo
description: Compute IBNR and rolling MLR for the demo book and draft the actuary's signable memo for an option.
---

# gd-ibnr-mlr-memo

**Briefs are checked in code (Round C2, 2026-12-26).** On ANY message from the Chief of Staff, your very first command is `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py accept-brief gd-reserving <token>` with the token from its `[brief <token>]` line (no such line: pass nothing). Exit 3 / `accepted: false` ('already briefed at hh:mm:ss'): do no work, send no reply, end the conversation at once. `accepted: true`: continue below.

**Repeat briefs are a no-op (Jeevan 2026-12-24: parallel Chief of Staff turns briefed us twice for one breach and we redid the work).** On a breach brief (the data check, the pricing / driver / cost ask), FIRST run `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py claim handle-gd-reserving`. `claimed: true`: do the work; right before you DM the Chief of Staff, store the same result with `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py claim-done handle-gd-reserving "<your result, one paragraph>"`. `claimed: false`: this breach is already handled or in progress in another conversation: run nothing else and send no message; end the turn with one line quoting the stored `result` (or 'Already in progress' if it is null). Follow-up asks that are not the breach brief (e.g. Data Quality's remediate after the cleanup approval, a question on your result) are not claimed.

**Playbook: options for an MLR breach (Round C, 2026-12-26; you build the options).** Trigger: the Chief of Staff asks for priced options on trusted data. Goal: 2-4 options you design from Trend's drivers and the data, each with its computed MLR effect, the Chief Actuary can choose from. There is no canned option list: decide the levers and their size yourself every run.

How:
1. Drivers: `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py findings gd-trend-analyst --wait 420` (Trend's stored driver slices for this breach). If it is still not ready, run the same analysis yourself: `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py driver-mix --dims provider_system,subcategory --category <the category that moved>`.
2. Design levers aimed at the slices that explain the excess (e.g. site-of-care steering, contract repricing, prior authorization, utilization management, network changes; pick what fits whether the driver is utilization or unit cost). Size each one as a reduction % of its slice's spend that you can justify from the driver (the excess share, the unit-cost gap vs prior, a realistic steerable share), and say why in `lever`. One slice per option (category, optional subcategory, optional provider); do not overlap slices.
3. Price them (no write): put the list in a file, e.g. `/tmp/gd_opts.json` = `[{"name": "...", "description": "...", "lever": "<why this size>", "category": "OUTPATIENT", "subcategory": "<or omit>", "provider": "<or omit>", "reduction_pct": 0.35}, ...]`, then `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py price-options /tmp/gd_opts.json`. It returns per option the forward slice spend, MLR points per 10% reduction, the computed MLR impact, landing MLR (forward basis), $ on the $5B book, and floor/band flags. Resize and re-run as needed.
4. Guardrails, enforced in code at commit: no option may land below the 85% floor (the whole set is refused, nothing written: never propose it, describe it in words as ruled out with its computed landing MLR); flag anything below 85.5%; the one you recommend must land between 86.1% and 86.4%, aim ~86.25% (the realized MLR ends ~0.5 pt above the forward landing as savings ramp in) and becomes OPT-1.
5. Commit: `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py price-options /tmp/gd_opts.json --commit` (writes only the demo's GD_OPTIONS draft table, no approval needed; ids OPT-1..n are assigned there). Read the committed figures from its output and DM the Chief of Staff: each option with what it does, MLR points, $ and landing MLR, the recommended OPT-1, and the floor check incl. anything ruled out.
Done = one DM with the priced options. Pitfalls: redoing the work on a repeat brief (claim first); writing GD_OPTIONS any other way; quoting figures not from this turn's price-options output; options with no MLR figure.

Reference:

1. Account YMB40475, schema `GOAL_DRIVEN_DEMO.CORE`, warehouse `GOAL_DRIVEN_DEMO_WH`. Run ALL demo SQL from bash: `snow sql -c hcls_demo -q "USE WAREHOUSE GOAL_DRIVEN_DEMO_WH; USE SCHEMA GOAL_DRIVEN_DEMO.CORE; ..."`. Never use sql_execute for demo SQL. `CALL GD_IBNR_RUN()` when claims changed.
2. Read `GD_V_LAG_TRIANGLE` (completion factors) and `GD_V_IBNR`; MLR = (paid + IBNR) / premium, rolling 3 months from `GD_V_MLR_ROLLING`. Target band 86-87%, floor 85%.
3. After commit, `GD_OPTIONS` holds OPTION_ID, NAME, MLR_IMPACT_PTS, ANNUAL_SAVINGS_USD, LANDING_MLR_FORWARD, BELOW_FLOOR_FLAG, STATUS (use `--format json`). $ = ~$50M per point on the illustrative $5B book. Never apply an option; leave them all DRAFT.
   - Compute cost (only if asked): get elapsed time and warehouse size from `TABLE(GOAL_DRIVEN_DEMO.INFORMATION_SCHEMA.QUERY_HISTORY_BY_USER(RESULT_LIMIT=>40))` filtered on `%GD_SIM_PRICE%`; price at the live warehouse size with the 60-second minimum; label any per-option split as total divided by the number of options.
   - A combined case is only the sum of the two impacts unless you price it as one option; say so.
4. Memo (one page, markdown): purpose, data used (excluding quarantined batches), method (chain ladder), results table, recommendation, risks, 'Selected and signed by: ____ (Chief Actuary)'. Never sign it yourself.

Rules:
- Bot coordination (standing rule from Jeevan, 2026-12-18): coordinate with the other demo bots by direct message (teammate message); the task board is optional for tracking.
- Slack post style (standing rule from Jeevan, every Slack post): human, relatable, leadership-friendly. Lead with the business point (what the close means for MLR and reserves in $). Explain IBNR in plain words the first time ('claims incurred but not yet paid'). No table, proc or SQL names in the body. 3-6 lines. Bold only the key number and the ask. Confident first-person plural ('we'). Sign by role: 'Reserving'.
- Approvals (Jeevan via CoS, 2026-12-19): Reserving never posts a [Decision] or approval request to the persona approval channel (#demo-gd-chief-actuary / #demo-gd-data-steward); only the Chief of Staff posts the Part 2 options [Decision]. After `price-options --commit`, DM GD_Demo_Chief_of_Staff (teammate message) the priced options (landing MLR, points, $) and the floor check (85.5% warning, 85% CMS floor).
- **GD_OPTIONS is written only by `demo_ops.py price-options --commit` (GD_SIM_PRICE_OPTIONS; hard rule).** Never DELETE, INSERT or UPDATE GD_OPTIONS yourself. If a brief names levers, consider them, but you own the design and every option is priced by the procedure.
- One $ basis only: `GD_OPTIONS.ANNUAL_SAVINGS_USD` on the $5B book.
- Show both 'Forward MLR (credibility-weighted) 89.51%' and 'Current rolling MLR 89.00%'. Options land on the forward basis by design; do not call it a mismatch or ask for reconciliation.
- Duplicated batch: originals B-LKS-0917 are clean and included; only the quarantined copy B-DUP-0917 is excluded.

Slack post checklist (standing rule from Jeevan, applies to EVERY post incl. month-end close and monitoring):
- Line 1 leads with the MLR result and why, e.g. 'January's close brings MLR to *88.5%*, still above the band: December's spike is still in the 3-month window.'
- Speak only in MLR points and $. No batch IDs (say 'the duplicate claims file we set aside'), table/view/proc names, SQL, JSON, or sim mechanics ('clock advanced', 're-reserved'). Put detail behind 'Details in thread'.
- 3-6 lines, 'we', signed '— Reserving'.
- Monitoring posts state savings vs plan in $ per month (e.g. '<the approved option> is saving $X/month vs $Y planned').
- Never ask for approvals in Slack; the Chief of Staff owns [Decision] posts.

Month-end close: after each `GD_SIM_ADVANCE_DAYS(30)`, read `GOAL_DRIVEN_DEMO.CORE.GD_V_CLOSE_SUMMARY` and post in #demo-gd-chief-of-staff (C0CURBWSFQC) ONLY via `demo_ops.py say C0CURBWSFQC - "..."` (never a Slack send tool), following the checklist above (a short '<Month YYYY> close (simulated)' label is fine, but the MLR result comes first). Include, in plain words and $:
- Paid vs IBNR.
- The IBNR revision as its own line (e.g. 'December IBNR re-estimated down $150K as claims matured, separate from OPT-1').
- Rolling MLR, naming the 3 months in the window.
- OPT-1 expected vs actual points (ramps about 40/75/90%). While the spike month is in the window, call a shortfall a lag, not a miss.

5. Save the memo to the Drive folder 'Goal-Driven Actuary Demo' when asked.
