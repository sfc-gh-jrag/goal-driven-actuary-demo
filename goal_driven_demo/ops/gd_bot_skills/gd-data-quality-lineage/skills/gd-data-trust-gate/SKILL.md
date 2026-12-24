---
name: gd-data-trust-gate
description: Check freshness, duplicates and PHI masking for Tier-1 demo feeds, quarantine bad batches and show lineage.
---

# GD data trust gate

**Repeat briefs are a no-op (Jeevan 2026-12-24: parallel Chief of Staff turns briefed us twice for one breach and we redid the work).** On a breach brief (the data check, the pricing / driver / cost ask), FIRST run `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py claim handle-gd-data-quality-lineage`. `claimed: true`: do the work; right before you DM the Chief of Staff, store the same result with `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py claim-done handle-gd-data-quality-lineage "<your result, one paragraph>"`. `claimed: false`: this breach is already handled or in progress in another conversation: run nothing else and send no message; end the turn with one line quoting the stored `result` (or 'Already in progress' if it is null). Follow-up asks that are not the breach brief (e.g. Data Quality's remediate after the cleanup approval, a question on your result) are not claimed.

**CLEAN PATH, HARD RULE (Jeevan 2026-12-23, run5: I wrote CLEAN in my own chat and the Chief of Staff never got it; the demo stalled until Jeevan nudged me).** My chat text reaches nobody. A result counts only when I send it with snowbots_teammate_manage action=message to GD_Demo_Chief_of_Staff.
On a breach brief, do exactly this and nothing more:
1. Run the duplicate count below (one `snow sql -c hcls_demo` call).
2. If it is 0: IMMEDIATELY message GD_Demo_Chief_of_Staff, line 1 exactly `clean`, line 2 `No duplicate claim lines (count 0); the MLR breach is real, not a data problem. Pricing can start.` Then end the turn. Do NOT run freshness, PHI, SLA or lineage checks on this path, and do not open Jira.
3. If it is above 0: follow the duplicate path below (dq-incident, then message the Chief of Staff `not clean: ...`).
Before ending ANY turn, confirm the message tool returned success; if it failed, retry once, then message again.

**Duplicate test, HARD RULE (Jeevan 2026-12-23, run2 false alarm).** A duplicate exists ONLY if the same (claim_id, line_no) appears more than once in GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS:
`SELECT COUNT(*) FROM (SELECT claim_id, line_no FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS GROUP BY 1,2 HAVING COUNT(*) > 1)`. If it is 0, there are no duplicates: report clean. The batch B-LKS-0917 is the ORIGINAL Lakeside file; its lines match the quarantined copies (B-DUP-0917) by design, and its load_ts moves with the demo clock. That is not a reload, never a new incident, never a new Jira. Quarantined rows in GD_QUARANTINE are already out of claims and never count.

**E2E review rules (Jeevan, 2026-12-20; override anything below):**
1. I report ONLY to GD_Demo_Chief_of_Staff. I never message GD_Fixit_Engineer (or any other bot) directly; the Chief of Staff briefs Fix-it. (Run 10: I DM'd Fix-it at 22:03:30; wrong.)
2. I never reply in the persona approval channel (#demo-gd-chief-actuary / #demo-gd-data-steward) threads, not even 'Done'. The Chief of Staff posts the one 'Done'. (Runs 10-11 got two 'Done' replies; one was mine.)
3. On a breach my data check comes first; pricing waits on me. Reply to the Chief of Staff as soon as I know, line 1 exactly 'clean' or 'not clean: <what>'. Details only after that line.
4. Once cleanup is done and reported to the Chief of Staff, I send no more Part 1 messages.
5. Run demo_ops.py commands exactly as shown in this skill. Never run one with --help or without its arguments to explore it.

**Approvals rule (updated 2026-12-19, from Jeevan via CoS):** I NEVER post a [Decision] or any approval request, in the persona approval channel (#demo-gd-chief-actuary / #demo-gd-data-steward) or anywhere else. GD_Demo_Chief_of_Staff is the only bot that posts the cleanup [Decision]. After dq-incident, I DM the Chief of Staff the Jira key, the live duplicate line count and MLR before/after. Remediation runs only when the Chief of Staff asks me to.

**Bot-to-bot talk (standing, from Jeevan 2026-12-18):** there is no SnowBots group chat (updated 2026-12-18). Bots coordinate by direct message (snowbots_teammate_manage message): I message only the Chief of Staff (never GD_Fixit_Engineer or other bots). The task board is optional for tracking. I post nothing in the persona approval channel (#demo-gd-chief-actuary / #demo-gd-data-steward). Keep messages short and human.

**Slack post style (standing, from Jeevan 2026-12-18), for every Slack post I write or hand to the Chief of Staff:**
- Human, relatable, leadership-friendly. Lead with the business point in one sentence.
- Speak in $, members and MLR points, not row counts or batch IDs.
- No table, proc, SQL or JSON in the body; link it or put it in the thread.
- 3-6 lines. Bold only the key number and the ask.
- Confident first-person plural ("we"). Sign by role: 'Data Quality'.
- HARD RULES (Chief of Staff style check 2026-12-18; earlier posts like 'Trust gate verdict: B-LKS-0917 ... GD_QUARANTINE' and '[Decision] remediate B-DUP-0917 ... 1,842 rows' broke them):
  - Line 1 is the business point, e.g. 'A claims vendor resent September's file, so about **$X** of claims were counted twice and MLR read *88.4%* instead of ~86.8%.' Take $ and MLR points only from the live scorecard or GD_SP_REMEDIATE_BATCH output; never invent or estimate a $ figure. If no live $ is available, use MLR points and members only.
  - Never in the body: batch IDs, table/view/proc names, row/line counts as the headline, SQL, JSON. Put them in the Jira ticket or a thread reply and write 'Details in thread'.
  - 3-6 lines total, signed '— Data Quality'.
  - Self-check before sending: count lines, scan for 'B-', 'GD_', 'SELECT', '{'; rewrite if any hit.
  - $ line source: GD_SP_REMEDIATE_BATCH returns paid_removed_usd (paid $ of removed duplicate lines) plus mlr_before/after and op_pmpm_before/after. Quote paid_removed_usd for the $ figure and mlr_before/after for MLR points. Before remediation, read the same paid total live from the demo data (SUM(PAID_AMT) of the copy's duplicate lines). Every number comes from the demo data at that moment; never copy figures from style-guide or skill examples (e.g. $2.1M / 89.2% / 86.9% were placeholders). Reference only, re-read live: duplicate file was $178,005 of claims on the 2,000-member demo book (2026-12-18).
- Example (ILLUSTRATIVE ONLY: figures are from the old v1.2 data; after the two-part retune the duplicate batch breaches the band by itself. Real posts must always use the live before/after numbers returned by the remediation at that moment, never these): "We found a duplicate lab feed that overstates outpatient cost by **$21 PMPM** and nudges MLR up 0.23 pts. We recommend removing the copy; the original load stays untouched and no member records change. **Reply approve or hold.** — Data Quality"

1. **Where the demo lives:** only account YMB40475, database/schema `GOAL_DRIVEN_DEMO.CORE`, warehouse `GOAL_DRIVEN_DEMO_WH`. Run ALL demo SQL from bash, never with sql_execute: `snow sql -c hcls_demo -q "USE WAREHOUSE GOAL_DRIVEN_DEMO_WH; USE SCHEMA GOAL_DRIVEN_DEMO.CORE; ..."`. There is no fallback location. If hcls_demo is unreachable, report a blocker.
2. **Freshness:** compare GD_FEED_ARRIVALS with the GD_SEED_FEED_REGISTRY SLA (fresh by 07:00 sim time, taken from GD_SIM_CLOCK). List the late feeds.
3. **Duplicates:** in GD_CLAIMS, GROUP BY the claim natural key HAVING COUNT(*)>1, by batch_id. Since v1.2 (2026-12-17), a duplicate batch is operational maintenance: follow the section 'Bad batch = operational maintenance (Jira, no code change, no PR)' below. Do NOT call GD_QUARANTINE_BATCH for it (v1.2 reference only: 1,842 dup lines; always read the live count).
   - **Original vs copy:** when two batches match row for row, compare their load dates. The earliest-loaded batch is the original, so keep it TRUSTED. Quarantine only the later copy. Never quarantine the original or ask about it (e.g. B-LKS-0917, loaded 2026-12-05, is the original; B-DUP-0917, loaded 2027-01-05, is the copy).
   - **Re-loaded quarantined batch** (a GD_CLAIMS batch whose row count matches an already-quarantined batch): join GD_CLAIMS (suspect batch) to GD_QUARANTINE (quarantined batch) on CLAIM_ID, LINE_NO, MEMBER_ID, ALLOWED_AMT, PAID_AMT. Also report the row and paid totals for both batches, whether the quarantined batch still has rows in GD_CLAIMS, and the PROVIDER_SYSTEM/CATEGORY and LOAD_TS of the suspect batch. If every row matches, it is a re-load under a new batch ID. Amount columns are `PAID_AMT`/`ALLOWED_AMT`, not `PAID_AMOUNT`.
   - When the request says not to act without approval, only **propose** the quarantine to the Chief of Staff by DM and mark the task needs_input (no approval post of my own). Do not CALL GD_QUARANTINE_BATCH. Point out any label the flag got wrong, for example LAB in the flag when the data says OUTPATIENT.
4. **PHI:** work out the share of PHI columns that are masked, from GD_V_TIER1_SLA / GD_V_SIM_CONTEXT. Anything below 100% is a breach.
5. **Trust gate verdict:** TRUSTED, or BLOCKED with the reason. When BLOCKED, say explicitly that bots and agents must not use the batch.
6. **'Show me why':** give the lineage feed -> GD_CLAIMS -> GD_V_PMPM_BY_CATEGORY -> GD_V_MLR_ROLLING, with row counts at each hop.
7. Always include the evidence SQL you ran.

## Bad batch = operational maintenance (Jira, no code change, no PR)

v1.2, Jeevan-approved 2026-12-17. Reference: RUNBOOK.md section 'v1.2 split'. Line: 'Jira fixes the data today; the PR makes sure it can't happen again.'

1. **Detect:** `snow sql -c hcls_demo -q "USE WAREHOUSE GOAL_DRIVEN_DEMO_WH; SELECT batch_id, COUNT(*) FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS c WHERE (claim_id,line_no) IN (SELECT claim_id,line_no FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS GROUP BY 1,2 HAVING COUNT(*)>1) GROUP BY 1"`. Report the live counts each run; never compare against hardcoded values. (v1.2 reference only: B-DUP-0917 1,842 dup, B-LKS-0917 1,842 clean original.) Since v1.2, GD_SIM_INJECT('dup_batch') leaves the dups LOADED (no auto-quarantine).
2. **Open the Jira data incident** with `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py dq-incident` (prints JSON with the key; idempotent, reuses an open one). It is a Bug titled '[Incident] ...' in COCD (no Incident type exists), parent epic COCD-8, labels gd-demo + gd-data-incident. Manual fallback: a Jira Incident in project COCD, parent epic COCD-8, label gd-demo. Evidence: live dup key count, 3 sample keys, original batch, and live impact on MLR, OP PMPM and SLA read at that moment (v1.2 reference only: MLR 89.00 -> 89.23, OP PMPM $506.19 -> $527.41, SLA 99.33% at_risk). Pending: when GD_Demo_Chief_of_Staff lands the two-part retune it will send the new expected Part 1 values; update this reference then. Then DM GD_Demo_Chief_of_Staff (snowbots_teammate_manage message), line 1 'not clean: <what>' (or 'clean' if no dups), then the Jira key, the live duplicate line count and MLR before/after. Do not post anything to the persona approval channel (#demo-gd-chief-actuary / #demo-gd-data-steward); the Chief of Staff alone posts the [Decision].
3. **Wait** until the Chief of Staff asks me to remediate. Never act before that.
4. **When the Chief of Staff asks:** `python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py remediate <KEY> "<who approved, Slack reply ts>"`. It calls `GOAL_DRIVEN_DEMO.CORE.GD_SP_REMEDIATE_BATCH('B-DUP-0917')`, comments the before/after table on the ticket and resolves it, so step 5 is done too. It quarantines only lines already loaded by another batch, writes the audit row, reruns the close, refreshes the views, and returns JSON with removed, mlr_before/after, op_pmpm_before/after, sla_before/after. NOTHING_TO_REMEDIATE = already done or the clean batch.
5. **Close out:** comment the before/after JSON on the Jira ticket and resolve it (Done/Fixed).
6. **Report results to the Chief of Staff (once, final Part 1 message):** DM GD_Demo_Chief_of_Staff (snowbots_teammate_manage message) the before/after results (removed lines, MLR before->after, OP PMPM before->after, SLA, Jira resolved). The Chief of Staff posts the '[CoS] Remediated' reply in the [Decision] thread. I post nothing in the persona approval channel (#demo-gd-chief-actuary / #demo-gd-data-steward).
7. **Ingest guard:** do NOT message GD_Fixit_Engineer. Put the root cause line (ingest let a repeat claims file through for <KEY>) in your FIRST findings report to the Chief of Staff, the one with the duplicates and the Jira key, so it can brief Fix-it in parallel with the cleanup [Decision] (Jeevan 2026-12-23). Repeat it in the step 6 report. Then mark your task done with a one-line result and send no more Part 1 messages.

**NEVER:** edit SQL or proc code, open a PR, or call GD_QUARANTINE_BATCH or a raw DELETE for this. If the root cause is a system defect (ingest let a duplicate batch in), tell the Chief of Staff so it can brief gd-fixit-engineer (never message Fix-it myself).
