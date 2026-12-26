# Goal-Driven Actuary Demo: RUNBOOK

> **MLR-only demo (Jeevan, 2026-12-18).** One goal, G1 (Chief Actuary): keep MA MLR in the 86-87% band; guardrail: the 85% CMS floor.
> The console Goals tab is one MLR tile plus the MLR chart. `GD_V_GOAL_FINGERPRINT` covers scorecard row 1 (MLR) only;
> `demo_ops.py reset` replaces the view if it is not MLR-only, then re-baselines the heartbeat. Rows 2-5 (OP PMPM, SLA, PHI, spend) stay in
> the scorecard for history and as drivers (Part 2's OP infusion trend), never as goals; tables and logs below that list them predate this change.
> Expect after reset: 0 goals; after Hand to Chief of Staff: 1 proposal; after confirm: 1 goal.


Run every statement with `snow sql -c hcls_demo` (account YMB40475). Install: `snow sql -c hcls_demo -f install.sql`. Teardown: `teardown.sql`.

# Goal-Driven Actuary demo: runbook

Account YMB40475 (connection `hcls_demo`). Database `GOAL_DRIVEN_DEMO`, schema `CORE`, objects prefixed `GD_`. Run as role `ACCOUNTADMIN` on warehouse `GOAL_DRIVEN_DEMO_WH` (procedures write; (read-only warehouse) is select-only).

```sql
USE ROLE ACCOUNTADMIN; USE WAREHOUSE GOAL_DRIVEN_DEMO_WH; USE SCHEMA GOAL_DRIVEN_DEMO.CORE;
```

## v2 (2026-12-18): presenter console + two-part story

**Console:** SAR app `GOAL_DRIVEN_DEMO.CORE.GD_PRESENTER_CONSOLE` (serverless, owner's rights) at
https://pwkzb2fz6qsoe-apps.sfsenorthamerica-hcls-demo.us-west-2.aws.snowflake.app. Source `console/`; deploy with `cd console && snow app deploy -c hcls_demo`.
It is separate from Plan Operations. Share only the console; **Notes ↗** (or P) pops the talk track out to a second window (two-way sync).

**Laptop agent (required):** `bash console_agent.sh start` (plus `bash approvals_watcher.sh start`). The console runs the Snowflake steps itself
(resend, February close, fast-forward) and queues the rest in `GD_CONSOLE_COMMANDS`. The agent (`demo_ops.py console-agent`) runs
pickup / merge PR / reset, refreshes `GD_CONSOLE_FACTS` (goals live, Slack, Jira, PR, deploy, Plan Ops links), and wakes the CoS for
hand-offs nothing else triggers: start the Fix-it PR if it stalls, "Part 1 goal met", "UM accepted: activate + monitor-setup", "draft the review update".
The console header shows **Agent live / offline**.

| Button (gated in order) | Runs | What happens |
|---|---|---|
| 1 Play goal-setting meeting | agent | Plays `console/static/clips/<file>.mp4` if present (or fact `config_meeting_clip_url`), then starts the CoS Zoom pickup task; with no clip it starts the pickup from the transcript. [Kickoff] + [Goal proposal]s; leaders approve in Slack |
| 2 Claims vendor resends September file | app | `GD_SIM_FEED_RESEND()`: file 0917 lands in `INTAKE.CLAIMS_INBOX` and goes through PROD `LOAD_INBOX_BATCH`. Baseline code loads 1,842 duplicates: **MLR 86.83 → 88.43 breach** (OP $453.63). After the fix, the same button proves the guard (all rejected) |
| 2b Approve + merge PR | agent | `demo_ops.py release <pr>`: code-owner approve, merge, gated `dcm_deploy_prod.yml` |
| 3 Run February close | app | `GD_SIM_FEB_CLOSE()`: genuine Lakeside OP infusion trend + one close. **MLR 88.66 breach, OP $387.32 (+27.3%), SLA 100, PHI 100** (all DQ clean). Options: forward 88.87; OPT-1 −2.37 → **86.50**; OPT-4 → 84.70 floor-blocked |
| 4 Fast-forward 3 closes (simulated) | app | `GD_SIM_FAST_FORWARD(3)`: realized vs 40/75/90 ramp in `GD_V_REALIZATION_MONITOR`; MLR **87.00 on_track** |
| Reset to Day 0 | agent | `demo_ops.py reset --yes` (sim, Plan Ops + mirror, Slack, Jira, PR/branch/main/DCM, tasks, goals, console tables) + verify |

**Goals met:** Part 1 = remediated, MLR back in band, PR merged and guard deployed. Part 2 = UM policy ACTIVE (mirror) + monitoring on
(`demo_ops.py monitor-setup`), not MLR back in band.

**Seed retune (v2):** B-LKS-0917 LAB lines ~$96 (was ~$14) and Dec-2026 OP base scale 0.515 (was 0.93): Day 0 stays 86.83 / OP $304.97,
and the resend alone breaches. Test: `sql/10_tests_v2.sql`. Console tests: `console/tests/ui_test.py` (fit at 1280x720 / 1440x900 / 1920x1080,
light + dark, state across panes + reload, notes pop-out sync) and `console/tests/e2e_two_part.py` (whole story through the deployed console;
report in `console/tests/evidence/e2e_report.md`).

**Bots:** gd-goal-steward 3a (Part 1: no options), 3b (Part 2), never advance the clock, never reset from a run task, no [Decision] for the PR.
Approvals watcher: `GD_APPROVER` accepts a comma list (tests add the Slack app user `U0CPNRN8NE7`).

The sections below are the v1-v1.3 history; their numbers predate the v2 retune.

## Install order

`sql/01_seed.sql` → `02_working.sql` → `03_views.sql` → `04_procs.sql` → `07_scorecard.sql` → `05_grants.sql`. Re-run everything end to end with `06_tests.sql`.

## Objects

| Kind | Name | Purpose |
|---|---|---|
| Proc | `GD_SIM_RESET()` | Day 0: clock 2027-01-05; clears claims, quarantine, options and events; re-masks PHI |
| Proc | `GD_SIM_INJECT(event)` | `pmpm_spike`, `dup_batch` (v1.2: the 1,842 duplicates stay **loaded**: ingest has no guard), `late_batch`, `phi_gap`, `all` |
| Proc | `GD_SP_REMEDIATE_BATCH(batch_id)` | v1.2 operational maintenance, called by Data Quality only after the [Decision] approval. Quarantines only lines already loaded by another batch (never the clean original), writes a `REMEDIATE_BATCH` audit row with before/after MLR and OP PMPM, reruns the close (IBNR) and refreshes the snapshot. Returns a JSON object; idempotent (second call = `NOTHING_TO_REMEDIATE`) |
| Proc | `GD_SIM_DRAFT_OPTIONS()` | Prices 4 options into `GD_OPTIONS` and flags floor violations |
| Proc | `GD_SIM_APPLY_OPTION(option_id)` | Applies an option; blocks one that is flagged below the floor |
| Proc | `GD_SIM_ADVANCE_DAYS(n)` | Moves the clock, reveals newly paid claims and realizes 90% of applied savings |
| Proc | `GD_QUARANTINE_BATCH(batch_id)`, `GD_IBNR_RUN()`, `GD_INSTALL(schema)` | Helpers |
| View | `GD_V_GOAL_SCORECARD` | Live scorecard: one row per goal metric (ORD, GOAL, METRIC, VALUE, TARGET, STATUS `on_track`/`at_risk`/`breach`, REASON). Takes 2–5 s |
| Table | `GD_SCORECARD_SNAPSHOT` | Same columns as the view. Refreshed by `INSERT OVERWRITE` at the end of every GD_SIM_* proc, GD_QUARANTINE_BATCH and GD_SP_REMEDIATE_BATCH. **Read this one** |
| View | `GD_V_BID_WORKBOOK` | Bid build-up (rolling 3m): member months, premium PMPM, IP/OP/Prof/Rx PMPM, total, margin, MLR, floor and headroom. Columns PRICED / ACTUAL / FORWARD / AFTER_OPT1 |
| View | `GD_V_GOAL_FINGERPRINT` | One row: snapshot statuses `s1\|...\|s5#<max GD_SIM_EVENTS.event_id>` |
| View | `GD_V_MLR_ROLLING`, `GD_V_PMPM_BY_CATEGORY`, `GD_V_IBNR`, `GD_V_TIER1_SLA`, `GD_V_LAG_TRIANGLE`, `GD_V_SIM_CONTEXT`, `GD_DECISIONS` | Supporting views |

Every simulation proc writes to both `GD_AUDIT_LOG` and `GD_SIM_EVENTS`. Thresholds live in `GD_GOAL_CONFIG`, including `sim.forward_credibility` (0.41), `sim.realization_pct` (0.9) and `book.usd_per_mlr_pt` ($50M).

## Read latency (result cache off, 2026-12-16)

| Query | Before | After |
|---|---|---|
| Scorecard (`GD_V_GOAL_SCORECARD` → `GD_SCORECARD_SNAPSHOT`) | 2,185–4,588 ms | 185–274 ms |
| `SELECT * FROM GD_V_GOAL_FINGERPRINT` | 2,610–4,998 ms | 333–603 ms |

The snapshot and the live view returned 0 differing rows.

## Dollar basis

`GD_OPTIONS.annual_savings_usd` is on the **illustrative $5B MA book**: −`mlr_impact_pts` × $50M per MLR point. Use this column in any memo. `annual_savings_demo_book_usd` is the raw saving on the 2,000-member simulation book, for reconciliation only.

## Forward MLR used for option pricing

Forward MLR = rolling 3m MLR excluding the latest month's OP excess + 0.41 × that excess. The 41% is a credibility weight: the share of the spike expected to persist. The seed matches it, so spike lines from Jan-2027 onward are 41% of December's. Each option's impact = reduction × forward slice spend / monthly premium. OPT-1 is sized to land at target_low + 0.5 = 86.5%. OPT-4 targets 84.7%, below the 85% floor.

Inspect the scorecard after each act:

```sql
SELECT goal, metric, value, target, status, reason FROM GD_SCORECARD_SNAPSHOT ORDER BY ord;
```

## Opening scene: Zoom pickup (v1, ~0:30, before any injection)

Recorded meeting "Q1 MA Pricing Review" (seed script: Drive doc `1NtSD2oMyA5ll_347AdeBvVqE3Z8Q6HMovLhrOGxKVcw`; Jeevan reads the Chief Actuary). The script deliberately does **not** set the 85.5% warning: the bot proposes it in Act 3.

Before `GD_SIM_INJECT`, the Chief of Staff reads the AI Companion summary and next steps (`get_meeting_assets`, then `get_recording_resource types=summary,nextStep`), maps them to goals, and posts `[Kickoff]` to #demo-gd-chief-of-staff (C0CURBWSFQC):

| Next step | Bot | Goal |
|---|---|---|
| Validate Lakeside feed, open the Jira incident, remediate duplicates after approval | Data Quality & Lineage | G1: data behind the MLR breach |
| Priced options, MLR pts and $, nothing below 85% | Trend Analyst + Reserving | Chief Actuary MLR 86-87%, floor 85% |
| Targeted rerun only, no full-book reruns | FinOps | G1 guardrail: no full-book reruns |

**v1.3: goals only after human approval; Scene 0 is agentic (2026-12-23).** At Day 0 the Chief of Staff has **no SnowBots goals**. On the Scene 0 task it follows skill `gd-scene0-meeting-kickoff`: it reads the transcript, infers the goal (title, metric, band, floor/guardrails, cadence, owner speaker + role, cited lines), defines MLR only via `demo_ops.py mlr-definition`, picks the owner from `demo_ops.py personas` (table `GOAL_DRIVEN_DEMO.CORE.GD_PERSONA_DIRECTORY`, sql/13; reset never touches it), writes its own draft JSON and posts it with `demo_ops.py propose-goal --channel <id> --owner "<role>" --key G1 --file <draft.json>` (`--dry-run` shows the resolved channel and text). propose-goal validates the draft (required fields, quotes must match the cited lines, the owner must have said them), resolves the channel from the directory and refuses (`needs_input`, exit 3, nothing posted) if the role is missing/inactive/has no channel; the bot then asks instead of guessing, as it does when the transcript has more than one goal owner. `goal-proposals` and `zoom_pickup/goal_proposals.json` are retired. The owner replies in that thread: `approve`, `adjust <change>` or `reject`; the approvals watcher (which also polls every channel holding a proposal) starts a `[GD run] Goal approval` task with the reply and the proposal. The CoS calls `goal_manage action=create` with the args from `demo_ops.py goal-spec` (built from the stored draft, plus approver, reply ts, time and source meeting), then acks with `demo_ops.py goal-ack`. `reject` creates no goal. If create were ever refused, the CoS falls back to `action=suggest`.

Feasibility, tested 2026-12-18: a CoS turn woken by a watcher-created task **can** create a real goal (createdBy user, home = CoS), so suggest wasn't needed. In 3 runs, goals appeared 35-40 s after the reply. Both the approve and the adjust paths worked; adjust "Tier-1 SLA 99.5%" was written into G2 and G2 checked against 99.5%.

**Heartbeat starts the plan (v1.3).** A check routine passes only its **title** to the woken turn (`Check "<title>" changed` + before/now), and its prompt field is ignored. So the title of `goal-driven-demo-heartbeat-watch-cdao-chief-actu` carries the instruction: *Scorecard breached: run the goal plan (gd-goal-steward) now for the live approved [GD demo] goals ... Recovered to on_track: verify and close. No live goals: end silently.* The CoS core note and gd-goal-steward step 0 gate on live goals: `demo_ops.py goals`, then `goal-check` (each goal records the change), then post the plan and delegate. Reset restores the title, keeps the routine enabled and **runs it once**, so its baseline is the Day-0 fingerprint. That replaces the old "wait for one logged run" rule. Proven in 2 runs with no manual task: the plan was posted 238 s and 235 s after the inject.

**Fallback:** if no meeting asset is found or Zoom errors, use `zoom_pickup/fallback_summary.json` and say "(from saved summary)". Replace that file with the real summary after the first recording. Full steps: `zoom_pickup/PICKUP.md`.

## Acts and observed scorecard (2026-12-16 run)

### (a) Baseline
```sql
CALL GD_SIM_RESET();
```
| Metric | Value | Target | Status |
|---|---|---|---|
| MLR rolling 3m | 86.81% | 86-87 (floor 85) | on_track |
| MA OP PMPM vs priced | $303.48 | $303 | on_track |

### (b) OP PMPM spike
```sql
CALL GD_SIM_INJECT('pmpm_spike');
```
| Metric | Value | Status |
|---|---|---|
| MLR rolling 3m | 89.00% | breach |
| MA OP PMPM | $506.19 (+67.1% vs $303) | breach |

### (c) Duplicate batch
```sql
CALL GD_SIM_INJECT('dup_batch');   -- 1,842 rows of B-DUP-0917 land in GD_CLAIMS (the defect)
-- Data Quality detects (1,842 dup claim/line keys), opens a Jira incident, [Decision] -> approve, then:
CALL GD_SP_REMEDIATE_BATCH('B-DUP-0917');   -- REMEDIATED, removed 1842, MLR 89.23 -> 89.00, OP PMPM 527.41 -> 506.19
```
Before remediation: MLR 89.23% breach, OP PMPM $527.41. Same status fingerprint as after, so the heartbeat logic is unchanged. `GD_SP_REMEDIATE_BATCH('B-LKS-0917')` returns `NOTHING_TO_REMEDIATE` (the clean original is never touched). After remediation:

| Metric | Value | Status |
|---|---|---|
| MLR rolling 3m | 89.00% | breach (the duplicates are removed; the spike remains) |
| MA OP PMPM | $506.19 | breach |

The spike and the duplicate batch are separate populations (Lakeside OP, service month Dec-2026):

| Where | Batch | Subcategory | Loaded | Claims | Avg paid | Total paid |
|---|---|---|---|---|---|---|
| GD_CLAIMS | B-LKS-2612 | INFUSION (biologics, incl. 36 spike claims) | 2026-12-05 | **41** | $6,508 | $266,842 |
| GD_CLAIMS | B-LKS-0917 | LAB (original ancillary lines) | 2027-01-05 | 1,842 | $14 | $25,403 |
| GD_QUARANTINE (after remediation) | B-DUP-0917 | LAB (copy of B-LKS-0917) | 2027-01-05 | 1,842 | $14 | $25,403 |

At baseline (no spike), Dec Lakeside infusion is 5 claims.

### (d) Draft options
```sql
CALL GD_SIM_DRAFT_OPTIONS();   -- "Drafted 4 options at forward MLR 89.51 (floor 85)"
SELECT option_id, name, mlr_impact_pts, annual_savings_usd, annual_savings_demo_book_usd, below_floor_flag,
       basis_mlr_forward, current_mlr_rolling, landing_mlr_forward, note FROM GD_OPTIONS ORDER BY 1;
```
| Option | Name | MLR pts | Forward basis | Current rolling | Lands at (forward) | Annual $ ($5B book) | demo_book $ | Below floor |
|---|---|---|---|---|---|---|---|---|
| OPT-1 | Site-of-care steering for infusion | -3.01 | 89.51 | 89.00 | 86.50 | $150.5M | 2,221,870 | false |
| OPT-2 | Contract repricing at Lakeside | -0.81 | 89.51 | 89.00 | 88.70 | $40.5M | 599,654 | false |
| OPT-3 | Prior-auth for high-cost imaging | -0.31 | 89.51 | 89.00 | 89.20 | $15.5M | 226,113 | false |
| OPT-4 | Narrow network: exclude Lakeside OP | -4.81 | 89.51 | 89.00 | 84.70 | $240.5M | 3,552,430 | **true** |

NOTE on every row: "landing MLR is on forward basis (credibility-weighted); current rolling MLR shown for reference". OPT-1's sized reduction is 0.8966 of the forward Lakeside infusion slice.

`CALL GD_SIM_APPLY_OPTION('OPT-4');` returns "Blocked: ... would push MLR below floor" and sets the option's status to BLOCKED.

### Bid workbook (after spike + OPT-1 applied, before advancing)
```sql
CALL GD_SIM_APPLY_OPTION('OPT-1');
SELECT * FROM GD_V_BID_WORKBOOK ORDER BY line_no;
```
| # | Line | Priced | Actual (rolling 3m) | Forward | After OPT-1 |
|---|---|---|---|---|---|
| 1 | Member months (rolling 3m) | 6,000 | 6,000 | 6,000 | 6,000 |
| 2 | Premium PMPM | 3,080.00 | 3,080.00 | 3,080.00 | 3,080.00 |
| 3 | Inpatient PMPM | 896.35 | 901.90 | 901.90 | 901.90 |
| 4 | Outpatient PMPM | 301.77 | 368.56 | 384.14 | 291.43 |
| 5 | Professional PMPM | 697.16 | 700.42 | 700.42 | 700.42 |
| 6 | Rx PMPM | 763.89 | 770.42 | 770.42 | 770.42 |
| 7 | Total medical PMPM | 2,659.17 | 2,741.30 | 2,756.88 | 2,664.17 |
| 8 | Margin PMPM | 420.83 | 338.70 | 323.12 | 415.83 |
| 9 | Projected MLR (%) | 86.34 | **89.00** = scorecard | **89.51** = basis_mlr_forward | **86.50** = OPT-1 landing |
| 10 | MLR floor (%) | 85.00 | 85.00 | 85.00 | 85.00 |
| 11 | Headroom over floor (pts) | 1.34 | 4.00 | 4.51 | 1.50 |

Floor check: PASS in all four columns. How the lines are built:
- Category lines are rounded first; the total is their sum, and MLR = total / premium PMPM.
- Forward OP = actual OP − Dec excess/3 + 0.41 × Dec excess.
- After OPT-1 OP = forward OP + (−3.01/100 × 3,080).
- AFTER_OPT1 is NULL until OPT-1 is drafted, and again once its savings have emerged (after ADVANCE).
- The OP line is the rolling 3-month average ($368.56). The scorecard's $506.19 is the December month alone.

### (e) Apply and advance 30 days
```sql
CALL GD_SIM_APPLY_OPTION('OPT-1');   -- effective 2027-01-01
CALL GD_SIM_ADVANCE_DAYS(30);        -- clock 2027-02-04, data month 2027-01
```
Each `ADVANCE_DAYS(30)` lands on the next month-end close (data months Jan, Feb, Mar, Apr 2027). OPT-1 savings emerge on `sim.realization_ramp` (`realization_ramp_m1/m2/m3plus` = 0.40 / 0.75 / 0.90 by service month after the effective date). Read the path with:

```sql
SELECT * FROM GD_V_CLOSE_SUMMARY ORDER BY close_month;
```

#### Per-close path (2026-12-17 run, after spike + dup + OPT-1)

| Close | Paid | IBNR | IBNR revision | Rolling MLR | OPT-1 months in window | OPT-1 expected pts | OPT-1 actual pts |
|---|---|---|---|---|---|---|---|
| Dec-2026 | 12,838,642 | 3,609,165 | n/a | 89.00 | 0 | 0.00 | 0.00 |
| Jan-2027 | 12,861,557 | 3,498,750 | **-144,884** | 88.53 | 1 | -0.40 | -0.61 |
| Feb-2027 | 12,777,003 | 3,408,786 | +41,769 | 87.59 | 2 | -1.15 | -1.62 |
| Mar-2027 | 12,580,181 | 3,470,378 | +6,965 | **86.85 (first close in band)** | 3 | -2.06 | -2.59 |
| Apr-2027 | 12,464,610 | 3,446,779 | -7,930 | 86.10 (in band) | 3 | -2.56 | -3.20 |

How the path is built:
- **Window:** the rolling MLR covers 3 service months ending at the close, so the Dec-2026 spike month stays in through the Feb close and drops out at the Mar close. That is why the first close back in band is Mar.
- **Jan IBNR revision (about -$150K):** Dec-2026 spike lines paid in Jan and Feb come in light (seed factor 0.02 on lag 1+). The Dec IBNR set at the Dec close is therefore revised down at the Jan close and logged as `GD_SIM_EVENTS` `IBNR_REVISION`.
- **Later revisions:** these are natural chain-ladder runoff. Feb's +41.8K is mostly Jan-2027's first development (+53.6K, 3.6% over its IBNR); individual months move within about ±35K.
- **2027 seasonality:** the 2027 seed months carry a seasonality factor on base claims (Jan 0.995, Feb 0.969 short month, Mar 0.995). These months are revealed only after the Dec close, so every Day-0 and incident number above is unchanged.
- **OPT-1 actual points:** these run ahead of expected because savings are measured on the full infusion slice. The planned -3.01 is priced on the credibility-weighted forward basis.

#### Per-call timings (2026-12-17, XSMALL warehouse, one `snow sql -c hcls_demo` call each, wall clock incl. CLI connect ~2-3s)

| Call | Seconds |
|---|---|
| `GD_SIM_RESET()` | 11.0 |
| `GD_SIM_INJECT('pmpm_spike')` | 8.7 |
| `GD_SIM_INJECT('dup_batch')` (v1.2: no quarantine; remediation is `GD_SP_REMEDIATE_BATCH`) | 14.2 (pre-v1.2 timing) |
| `GD_SIM_DRAFT_OPTIONS()` | 8.8 |
| `GD_SIM_APPLY_OPTION('OPT-1')` | 6.2 |
| `GD_SIM_ADVANCE_DAYS(30)` Jan | 13.2 |
| `GD_SIM_ADVANCE_DAYS(30)` Feb | 14.6 |
| `GD_SIM_ADVANCE_DAYS(30)` Mar | 12.8 |
| `GD_SIM_ADVANCE_DAYS(30)` Apr | 13.9 |
| `GD_SIM_RESET()` (final) | 15.8 |

`GD_SIM_ADVANCE_DAYS` applies option savings with one set-based `UPDATE ... FROM GD_OPTIONS` (no cursor). Most of each call's time is `GD_IBNR_RUN` plus the scorecard snapshot refresh. A cold warehouse resume adds a few seconds to the first call.

### Optional: PHI gap
```sql
CALL GD_SIM_INJECT('phi_gap');     -- PHI masked 87.5% -> breach
CALL GD_SIM_INJECT('late_batch');  -- Lakeside 837 arrives 14:42 vs 06:00 SLA
```

### (f) Back to a clean baseline
```sql
CALL GD_SIM_RESET();
```
The scorecard matches (a) exactly. Clock 2027-01-05, 0 spike rows, 0 options, 0 quarantined. Fingerprint: `on_track|on_track|on_track|on_track|on_track#<id>`. The event id keeps increasing across resets, so every reset changes the fingerprint.

### One wake per change, one brief per breach (2026-12-24)
- `demo_ops.py claim <scope> [--key K]` is a first-caller-wins claim (O_EXCL file in `.demo_state/claims/<run>/`, logged to `log.jsonl`).
  The CoS claims `wake` (key = live fingerprint) first on every scorecard wake, and `brief-<bot>` (key = live breach: part + event id;
  Fix-it: the Jira key) before each breach brief; specialists claim `handle-<bot>` and store their result with `claim-done`.
  A refused claim means another turn already has it: no post, no brief, no repeated work. A claim with no result frees up after 15 min.
- The goal watch stays off once the story is closed (FAST_FORWARD done and monitoring on); the epilogue post is a console_wakes task.
- `console/tests/dup_briefs.py` (also in each night_run report): duplicate briefs and CoS turns after the close, exit 1 if any.

## Goal precheck
```sql
SELECT fingerprint FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_FINGERPRINT;   -- changes whenever a status or a sim event changes
```

## Approvals watcher (Slack replies wake the Chief of Staff)

**Trigger.** A SnowBots prompt routine owned by GD_Demo_Chief_of_Staff, `gd-approvals-watcher-demo-gd-chief-actuary-replies`, runs every 2 minutes on weekdays from 07:00 to 19:58 PT. Slack cannot be read by a check routine, and script routines have a 10-minute minimum, so the watcher is a prompt routine that ends silently when there is nothing new. It runs separately from the fingerprint heartbeat, which only fires on GD_V_GOAL_FINGERPRINT changes.

**State.** The bot memory note `approvals-watch` holds the ts of each open [Decision] post and the last handled reply ts for each post.

**Each pass**
1. `slack_read_thread` on C0CUPHCPC0H for every open post (detailed format), keeping only replies newer than the last handled ts.
2. Act only on replies from Jeevan (U06SVUSNE72). Skip replies that start with `[CoS]`, because the bot posts under the same user ID.
3. `approve OPT-n`: run `snow sql -c hcls_demo -q "CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_APPLY_OPTION('OPT-n')"`, post a `[CoS] Applied ...` reply in the thread, create a task-board follow-up (gd-reserving for MLR/IBNR, gd-trend-analyst for drivers, gd-finops for cost), and close the post.
3a. **CFO-office brief (Gmail, v1).** When the [Decision] is drafted, also create a Gmail draft (internal only, to jeevan.rag@snowflake.com) with subject `[Synthetic demo] MA MLR action approved`: before/after scorecard (MLR 89.00% at the spike, OPT-1 to 86.50%, ~$150.5M/yr, OPT-4 refused below the 85% floor), links to Jira COCD-9 and the Drive memo (GD Actuarial Memo - MA Outpatient Trend), and a synthetic-data note. Name the draft id in the [Decision] post so the approval covers it. Only after `approve OPT-1` and the apply succeed, send it with the internal-domain send (`send_internal_message`; no external recipients), name the Gmail id in the `[CoS] Applied` reply, and trash the used draft. Glean is v2.
4. `reject`: post `[CoS] Rejected`, close the post, and make no data change.
5. `adjust <note>`: post `[CoS] Adjusting`, redraft (GD_SIM_DRAFT_OPTIONS), and post a new [Decision].
6. Update `approvals-watch`.

OPT-4 is blocked by the procedure itself when it would breach the 85% floor.

**E2E test, 2026-12-17.** Starting from Day 0 (#31): GD_SIM_INJECT('op_spike') and GD_SIM_DRAFT_OPTIONS put forward MLR at 89.51% (#33). The [Decision] post was ts 1797520935.812709 and the reply `approve OPT-1` was ts 1797520946. The watcher pass applied OPT-1 (effective 2027-01-01) 63 s after the reply, acknowledged in the thread, and handed off to gd-reserving. GD_SIM_RESET() then restored Day 0: `on_track x5 #35`.

**Activation.** The routine needs Jeevan's consent in the SnowBots inbox. The 5-minute fingerprint heartbeat proposal is also still waiting for consent.

**v1 E2E step 2 (automatic wake) FAIL, 2026-12-17.** Spike + dup injected at 12:23:51 ET (fingerprint `breach|breach|at_risk|on_track|breach#42`). The heartbeat had been re-created as `goal-driven-demo-heartbeat-watch-cdao-chief-actu`, and app-server.log shows its **first run at 12:25:49 ET**. A `query_changed` check stores its first result as the baseline and does not wake, so the breach state became the baseline. Later runs (12:30, ...) saw no change. It was not the daily AI-run cap (48, barely used) and not an error. **Rule:** after creating or re-creating the heartbeat, wait for one logged run (`[routine] .../<name> sent` in `~/Library/Application Support/SnowBots/logs/app-server.log`) on a Day-0 fingerprint *before* injecting. maxAiRunsPerDay left at 48. Steps 3-5 were run by hand; [Decision] ts 1797529081.765279, Gmail draft r-7445052538847440825.

**v1 E2E approval and Acts 2-3, 2026-12-17.** `approve OPT-1` arrived as a *thread reply* at 12:57:45 ET (ts 1797530265.925469). The watcher applied it at 13:00:02, 2m17s later, but skipped the CFO brief and Jira, so the Chief of Staff finished both by hand: Gmail 1a28534de1071bdd, COCD-9 comment 18252886, draft trashed. Act 2 ran 4× ADVANCE_DAYS(30) with closes Jan 88.53 → Feb 87.59 → **Mar 86.85 → Apr 86.10**. That is two in band, so the goal is met and the fingerprint is on_track x5 #52 (the same path as the table above). Act 3: GD_SIM_APPLY_OPTION('OPT-4') returned Blocked, and an 85.5% warning-line [Decision] was posted (ts 1797531440.175939).
**Watcher change:** a pass now also reads *top-level* channel messages from U06SVUSNE72 that don't start with `[CoS]` and don't contain `[Decision]`, and maps them to the most recent open post. A bare `approve` takes that post's recommendation. The rules live in note `approvals-watch`, which the routine prompt defers to, so the routine itself didn't change.
**Approve follow-through is now automatic (2026-12-17):** the watcher pass itself applies the option, comments on Jira COCD-9, sends the CFO brief with `send_internal_message` (jeevan.rag@snowflake.com only), trashes the draft, and posts one `[CoS] Applied` reply naming the Jira comment and Gmail ids. No hand step. The step-2 retest checks all of these.

**Step-2 retest PASS (2026-12-17):** baseline heartbeat at 19:40:51Z on Day 0 #71, inject done at 19:41:22Z, and the heartbeat woke a turn at 19:45:51Z (before #71 → now breach#74). Latency was **269 s**, within one 5-min period. Gap: the woken turn only reported to the main chat and didn't post the plan or route. The heartbeat turn should run gd-goal-steward steps 2-5.
**Watcher switched to v1.1 (2026-12-17):** on approve, `bash ops_v11/tests/cos_ops.sh recommend OPT-n <decision ts>` (create_recommended_action) posts `[CoS] Sent to UM Director's queue`. Each pass then polls `status`; when ACCEPTED it runs `activate`, adds the Jira COCD-9 comment, sends the CFO brief and posts `[CoS] Applied: policy <id> active`. It never calls GD_SIM_APPLY_OPTION. `cos_ops.sh` reads the hcls_demo token into an owner-only temp file and deletes it on exit. Reset = GD_SIM_RESET() + `cos_ops.sh reset`. The old v1 watcher routine is disabled; the v1.1 routine `gd-approvals-watcher-v1-1-plan-operations-path` is waiting for consent.

**Gmail brief E2E test, 2026-12-17.** From Day 0 (#35): GD_SIM_INJECT('op_spike') + GD_SIM_DRAFT_OPTIONS (forward 89.51%). Gmail draft r-8680966762712664616, [Decision] ts 1797522087.825899 naming it, reply `approve OPT-1` ts 1797522107.668579, GD_SIM_APPLY_OPTION('OPT-1') applied effective 2027-01-01, brief sent internal-only, Gmail message id `1a284ab1414cb538`. GD_SIM_RESET() restored Day 0: `on_track x5 #39`.

## v1.1: recommendation lands in an operational system (Snowflake Postgres), then flows back

Story: the Chief Actuary's office recommends OPT-1 → it lands in the **UM Director's work queue** in *Plan Operations* (an operational app on Snowflake Postgres) → the UM Director accepts → an agent enables the UM policy **via MCP** → Postgres mirrors to Snowflake → the next month-end refresh applies it → the MLR goal moves. Agents can recommend and enable but cannot accept; there's no MCP tool for that.

| Piece | Object (YMB40475) |
|---|---|
| Operational DB | Snowflake Postgres `GD_OPS_PG` (STANDARD_M, PG18), schema `ops`: `provider_contracts`, `recommended_actions`, `um_policies`, `audit_log` |
| Ops app + MCP server | SAR app `GOAL_DRIVEN_DEMO.CORE.GD_PLAN_OPERATIONS` (Node 22, managed compute) at https://fhb4ovyg-sfsenorthamerica-hcls-demo.snowflakecomputing.app; UI `/`, MCP `/mcp` |
| Network / secrets | EAI `GD_OPS_PG_EAI` (rule `GD_OPS_PG_EGRESS`), secrets `GD_OPS_PG_SECRET` (app user, DML only) and `GD_OPS_PG_ADMIN_SECRET` (bootstrap/reset). Postgres ingress allows SPCS egress 153.45.59.0/24 and 153.45.69.0/24 |
| Mirror | `gd_ops_mirror` → database `GD_OPS_MIRROR.OPS` (refresh 1 minute; observed ~60s) |
| Data-layer hook | `GD_SYNC_OPS_POLICIES()` (sql/08_ops_sync.sql) is called at the start of `GD_SIM_ADVANCE_DAYS`; it applies each ACTIVE mirrored policy through `GD_SIM_APPLY_OPTION` (same floor guard), logs `OPS_POLICY_SYNC`. View `GD_V_OPS_PIPELINE` shows action → policy → option |

MCP tools: `list_provider_contracts`, `create_recommended_action` (idempotent on `idempotency_key`), `get_action_status`, `activate_policy` (refused unless ACCEPTED, refusals audited), `list_active_policies`, `get_audit_log`. Auth: `Authorization: Snowflake Token="<PAT>"`. CLI: `SF_TOKEN_FILE=<pat file> BASE=<app url> node ops_v11/tests/mcp_call.js <tool> '<json>'`.

Setup (after the v1 install): `snow sql -c hcls_demo -f sql/08_ops_sync.sql` then `-f sql/04_procs.sql`; `cd ops_v11/app && npm install && snow app deploy -c hcls_demo` (bootstraps the Postgres schema on start); mirror: `CALL SNOWFLAKE.POSTGRES.CREATE_MIRROR(mirror_name=>'gd_ops_mirror', postgres_instance=>'GD_OPS_PG', postgres_database=>'postgres', target_database=>'GD_OPS_MIRROR', postgres_tables=>['ops.recommended_actions','ops.um_policies','ops.audit_log'], postgres_schemas=>NULL, refresh_interval=>'1 minute')` after granting `snowflake.postgres_mirror_admin` and `USAGE ON POSTGRES INSTANCE GD_OPS_PG TO APPLICATION snowflake`.

Reset to Day 0: `CALL GD_SIM_RESET()` **and** `POST <app>/api/demo/reset` (clears actions, policies, audit; contracts kept). Wait ~60s for the mirror to empty before presenting.

Live sequence (Act 1b, replaces the `CALL GD_SIM_APPLY_OPTION('OPT-1')` beat):
1. After `GD_SIM_DRAFT_OPTIONS()`, the Chief Actuary approves OPT-1 in Slack → the bot calls `create_recommended_action` (endorsed_by "Chief Actuary", owner UM_DIRECTOR). The sim does not change.
2. Open Plan Operations → Work queue → **Accept** (signed-in user recorded as approver).
3. Bot calls `activate_policy` → UM policy ACTIVE in Postgres. Show Active UM policies + Audit log.
4. ~60s later `SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_V_OPS_PIPELINE` shows it in Snowflake.
5. `CALL GD_SIM_ADVANCE_DAYS(30)` x4 → OPT-1 applied effective 2027-01-01; MLR closes 88.53 / 87.59 / 86.85 / 86.10 (same as v1).
6. Guardrail beat: even if ops enables OPT-4, the sync leaves it BLOCKED (landing 84.70 < 85 floor).

Test: `SF_TOKEN_FILE=<pat> BASE=<app url> bash ops_v11/tests/v11_e2e.sh` (17 checks; ALL PASS 2026-12-17, report `ops_v11/tests/v11_e2e_report.txt`) and `python3 ops_v11/tests/ui_e2e.py` (5 checks, ALL PASS). Both end at Day 0.

## v1.2: duplicate-claims code fix via PR, human approval and DCM CI/CD (live, rerunnable since 2026-12-18)

Two tracks for the duplicate batch: the **data fix** (quarantine the 1,842 lines; Jira COCD-9, approved by the Claims Data Steward) and the **code fix** (intake must reject resubmitted claim lines; GitHub PR, approved by the code owner, deployed by CI/CD behind a PROD approval).

| Piece | Object |
|---|---|
| DCM project | `intake_dcm/` (manifest targets DEV → `GOAL_DRIVEN_DEMO.CICD.GD_INTAKE_DEV`, PROD → `GOAL_DRIVEN_DEMO.CICD.GD_INTAKE`), owners `GD_DCM_DEV` / `GD_DCM_PROD` |
| Managed objects | schema `INTAKE[_DEV]`: `CLAIMS_INBOX`, `LOAD_INBOX_BATCH(batch_id)`, view `V_CLAIM_LINE_KEYS` with expectation `NO_DUPLICATE_CLAIM_LINES` (DUPLICATE_COUNT = 0). PROD loads into `CORE.GD_CLAIMS`; DEV into sandbox tables |
| CI/CD | `.github/workflows/dcm_pr_plan.yml` (PR → `dcm/plan` on PROD, PR comment; env `PROD_PLAN`, user `SVC_GH_GD_PLAN`), `dcm_deploy_prod.yml` (merge → env `PROD` approval → plan, deploy with `allow-drops: false`, `snow dcm test`; user `SVC_GH_GD_DEPLOY`). Actions: `snowflakedb/snowflake-actions/dcm/*@v3` (preview) |
| Auth | OIDC service users, subjects `repo:sfc-gh-jrag@167362158/goal-driven-actuary-demo@1501203595:environment:PROD_PLAN` / `:PROD`; user-level network policy `GD_GITHUB_ACTIONS_POLICY` (`SNOWFLAKE.NETWORK_SECURITY.GITHUBACTIONS_GLOBAL`). Setup: `intake_dcm/setup/00_cicd_bootstrap.sql` |
| Fix | branch `fix/intake-reject-duplicate-claim-lines`: plan = 1 procedure altered, 0 drops |

Verified 2026-12-17 in DEV (`intake_dcm/setup/dev_repro.sql`): baseline loads all 1,842 duplicates and `snow dcm test` FAILS; with the fix it loads 0, quarantines 1,842 ("Rejected at intake") and the test PASSES. PROD baseline deployed (alias v0-baseline), test PASS.

Done 2026-12-18: repo `sfc-gh-jrag/goal-driven-actuary-demo` (private), environments `PROD_PLAN` / `PROD`, the Fix-it PR, approve → merge → PROD release → replay rejected. The repo is private on a free plan, so GitHub offers no branch protection, rulesets or required-reviewer environments (HTTP 403). The **PROD approval is the `approvals` job in `dcm_deploy_prod.yml`**: the run must be started by a release owner, and the PR must be merged and approved by a code owner who is not its author (the author is github-actions[bot]).
Tip: `snow dcm` ignores `--role` for `create`; grant ownership of the project to the target's `project_owner` afterwards.


### v1.2 split: Jira fixes the data, the PR fixes the system (approved by Jeevan 2026-12-17)

**1. Bad batch = operational maintenance: Jira, no code change, no PR.** Owner: GD_Data_Quality_Lineage.
1. Detect B-DUP-0917: `SELECT COUNT(*) FROM (SELECT claim_id,line_no FROM GD_CLAIMS GROUP BY 1,2 HAVING COUNT(*)>1)` = 1,842 keys, all a copy of the clean original B-LKS-0917 (LAB, $25,403 paid). Impact: MLR +0.23 pts (89.00 → 89.23), OP PMPM +$21.22 ($506.19 → $527.41).
2. Open a Jira **Incident** in COCD, parent epic COCD-8, label `gd-demo`, with the evidence: dup key count, sample keys, original batch, MLR/PMPM impact. Name the ticket in the [Decision].
3. The Chief of Staff posts a [Decision] in #demo-gd-chief-actuary (C0CUPHCPC0H): "remediate B-DUP-0917". Nothing runs before approval.
4. On approve: `CALL GOAL_DRIVEN_DEMO.CORE.GD_SP_REMEDIATE_BATCH('B-DUP-0917')`, which quarantines, audits, reruns the close and refreshes the views.
5. Comment the returned before/after JSON on the ticket, then resolve it ("Done", resolution Fixed).
Data Quality never edits SQL or proc code and never opens a PR.

**2. Code change = break-fix / enhancement: GitHub PR.** Owner: GD_Fixit_Engineer. Only when recovery shows a *system* defect; here, the ingest did not block a duplicate batch.
1. Open the PR from branch `fix/intake-reject-duplicate-claim-lines` with the `fixit_open_pr.yml` workflow: the duplicate-batch guard in `INTAKE.LOAD_INBOX_BATCH`, plus the test, which is DCM expectation `NO_DUPLICATE_CLAIM_LINES` (DUPLICATE_COUNT = 0) via `snow dcm test`, and the DEV repro `intake_dcm/setup/dev_repro.sql`. The PR body links the Jira incident as root-cause follow-up, and the Jira ticket gets a comment with the PR URL.
2. Existing gates apply: `dcm_pr_plan.yml` posts the plan comment, a code owner approves, merge, `dcm_deploy_prod.yml` waits for PROD approval, then deploys and tests.
Fix-it never opens a PR for the deletion itself. The data fix is the Jira track above.

Talk track: *"Jira fixes the data today; the PR makes sure it can't happen again."*

**Approval mechanism (data fix).** The Claims Data Steward is Jeevan. He approves with a Slack reply `approve` on the Chief of Staff's `[Decision] remediate B-DUP-0917 (Jira COCD-n)` post. The approvals watcher wakes the Chief of Staff, which tasks Data Quality with `demo_ops.py remediate COCD-n "<who, reply ts>"`. That records the approval on the ticket, so Jira holds the audit trail.

**Helpers the bots call** (`goal_driven_demo/ops/demo_ops.py`, so each act is the same every run):

| Command | Who | Does |
|---|---|---|
| `dq-incident` | Data Quality | Detects the 1,842 copies and opens the incident: a **Bug** titled `[Incident] Duplicate claims batch B-DUP-0917 ...` (COCD has no Incident type), parent COCD-8, labels `gd-demo` + `gd-data-incident`. Prints the key. Reuses an open one |
| `remediate <KEY> "<approval>"` | Data Quality, after approve | `GD_SP_REMEDIATE_BATCH('B-DUP-0917')`, comments the before/after table on the ticket, moves it to Done |
| `fixit-pr <KEY>` | Fix-it | Rebuilds `fix/intake-reject-duplicate-claim-lines` on top of main from tag `demo-fix`, runs `fixit_open_pr.yml`, waits for the PR, comments its URL on the ticket |
| `release <PR>` | Presenter shortcut / tests | Code-owner approve, merge, start `Intake DCM: deploy to PROD`, wait, confirm PROD has the guard |
| `replay` | Fix-it / presenter | Loads B-DUP-0917 into `INTAKE.CLAIMS_INBOX`, calls `LOAD_INBOX_BATCH`, runs `snow dcm test`. Refuses before the fix is in PROD |
| `say <channel> <thread_ts\|-> <text>` | Any bot | Posts as the Slack app in the three demo channels only. Used by turns started from a task, which have no Slack tool |

**Rerunnable code fix (how the reset rolls it back).** Two annotated tags on origin: `demo-baseline` (7bb0694, buggy intake, no guard) and `demo-fix` (2073041, the guard). Each reset:
1. closes any open PR from the fix branch (with a comment) and deletes the branch;
2. if `origin/main:intake_dcm/sources` differs from `demo-baseline`, restores it with a **normal "Demo reset" commit pushed to main** from a temporary worktree. Main is never force-pushed or rewritten. A dedicated `demo/main` base was rejected because the workflows and code owners key on `main`;
3. if PROD `LOAD_INBOX_BATCH` has the guard, or the latest deployment isn't a `v0-baseline*`, it redeploys `demo-baseline` to PROD (`snow dcm deploy --target PROD --role GD_DCM_PROD`, label `v0-baseline-reset-<UTC>`). This is the demo's own PROD target, `GOAL_DRIVEN_DEMO.CICD.GD_INTAKE`, so rollback is required;
4. deletes the `REMEDIATE_BATCH` rows from `GD_AUDIT_LOG` (GD_SIM_RESET keeps the audit log) and empties the inbox.

The reset and Fix-it commits are **unsigned on purpose**: they run unattended and aren't Jeevan's own commits. His commits still use his signing key. The local `main` is fast-forwarded after a reset commit, so pull before committing elsewhere.

Tested 2026-12-17 in a throwaway copy, `GD_V12_TEST` (PROD was mid-retest), then dropped. Full `06_tests.sql` passed: C0 MLR 89.23 / 1,842 dup keys; `B-LKS-0917` → NOTHING_TO_REMEDIATE; `B-DUP-0917` → REMEDIATED 1,842, MLR 89.23 → 89.00, OP 527.41 → 506.19; a second call → NOTHING_TO_REMEDIATE; options unchanged (OPT-1 86.50, OPT-4 84.70 flagged and Blocked); Jan close 88.53; F back to on_track x5.

## Seamless E2E run (v1.1, one-command reset)

All commands run from `goal_driven_demo/`. They need the `hcls_demo` connection, the SnowBots app running (local API http://localhost:8787, its Slack/Atlassian/Drive connectors connected) and Node + Playwright for the tests.

| Script | What it does |
|---|---|
| `bash demo_reset.sh` | Dry run (default): lists what would be reset or deleted. Changes nothing |
| `bash demo_reset.sh --yes` | Resets everything to Day 0, then runs VERIFY (PASS/FAIL table, exit 1 on a FAIL). ~2 min; idempotent |
| `bash demo_reset.sh --verify` | VERIFY only |
| `bash demo_preflight.sh` | Readiness checks, then VERIFY |
| `bash approvals_watcher.sh start\|stop\|status\|log\|once` | Slack approval replies wake the Chief of Staff |

**What reset touches, and nothing else** (scopes are hard-coded in `ops/demo_ops.py`):
1. Sim: `CALL GD_SIM_RESET()`.
2. Plan Ops: `POST /api/demo/reset`, then waits until `GD_OPS_MIRROR.OPS` has 0 actions and 0 policies (usually under 60 s).
3. Slack: only #demo-gd-chief-of-staff C0CURBWSFQC, #demo-gd-chief-actuary C0CUPHCPC0H and #demo-gd-chief-of-staff C0CURBWSFQC. It deletes the Slack app's own messages, deletes user messages if a Slack user token is saved (see Blocked), and posts a `[GD Day 0] Demo reset` marker. VERIFY passes when nothing is newer than the marker.
4. Jira: COCD issues labelled `gd-demo`, except the protected COCD-8 (epic) and COCD-9 (standing fixture the watcher comments on). The Jira MCP has no delete, so each issue is moved to Done and relabelled `gd-demo-archived`. COCD-9 is reopened to To Do if a run closed it; its comments stay.
5. SnowBots tasks: in projects `Goal-Driven Actuary Demo` / `Goal_Driven_Healthcare_Demo`, only tasks created by a `gd-*` bot or by the watcher (`[GD run] ...`). Dev tasks created by Snowy or by you are kept. Tasks that are mid-turn are skipped.
6. Drive: run-created memos (`GD Actuarial Memo ...` in the demo folder, not the Template) are moved to the trash, so they can be recovered. The three seeds (Completion Factors, Bid Workbook, Memo Template) are never written. VERIFY fails if any seed's modifiedTime moves past 2026-12-17T13:16:55Z.
7. v1.2: empties `INTAKE.CLAIMS_INBOX`, clears the `REMEDIATE_BATCH` audit rows, closes the open demo PR, deletes the fix branch, restores main's `intake_dcm/sources` to tag `demo-baseline` with a normal commit, and redeploys `demo-baseline` to DCM PROD when PROD has the fix (see "Rerunnable code fix"). Run issues such as the data incident are closed and relabelled by item 4.
8. Watcher: marks every existing #demo-gd-chief-actuary message as seen. Replies to posts from before the reset are ignored (v1.3).
9. Goals (v1.3): deletes every SnowBots goal owned by gd-demo-chief-of-staff and clears `.demo_state/goal_proposals.json`, restores the heartbeat title, keeps it enabled, and runs it once on the Day-0 fingerprint.

MCP calls (Jira, Drive) reuse the SnowBots connector OAuth tokens in `~/.snowflake/bots/mcp-oauth.json`. When an access token has expired, `ops/gd_mcp.py` refreshes it into `.demo_state/mcp_tokens.json` (0600) and never writes the SnowBots store. The gateway does not rotate refresh tokens (checked 2026-12-17).

**Approvals watcher.** `ops/approvals_watcher.py` polls #demo-gd-chief-actuary every 15 s with the Slack app token. A message from Jeevan (U06SVUSNE72) that starts with exactly `approve`, `reject` or `adjust` wakes the bot: either a thread reply on a [Decision] or a top-level message, which maps to the latest [Decision]. Messages starting with `[` and acks such as "Approved" are ignored, because the bots post as Jeevan too. The watcher then creates and starts a high-priority task `[GD run] Slack reply: ...` for gd-demo-chief-of-staff, which wakes it at once. The bot follows its `approvals-watch` note (v1.1: `cos_ops.sh recommend`). Each reply is handled once (`.demo_state/watcher.json`). Keep the 2-minute prompt routine disabled while the watcher runs, so a reply isn't handled twice (the `cos_ops.sh` idempotency key makes a double recommend harmless anyway).

### Presenter steps

1. **Reset**: `bash demo_reset.sh --yes` → `ALL PASS` (18 checks, incl. **no demo goals** and **heartbeat enabled + plan wake text + Day-0 baseline**), fingerprint `on_track x5`, MLR 86.81%, clock 2027-01-05, PROD intake at `v0-baseline*`, no fix branch or open PR.
2. **Watcher**: `bash approvals_watcher.sh start` (once per session; `status` to check).
3. **Preflight**: `bash demo_preflight.sh` → `ALL PASS`: connection YMB40475, warehouse, Plan Ops `/healthz` + MCP tools, mirror lag, 6/6 gd-* bots, fingerprint heartbeat enabled, watcher polling (<90 s), Slack + Jira auth, **GitHub (gh as sfc-gh-jrag, tags demo-baseline/demo-fix, workflows)**, **DCM PROD plan from demo-baseline = no changes**, then Day-0 data. If you (re)created the heartbeat, wait for one logged run on Day 0 before step 5 (see the step-2 FAIL note above).
4. **Opening**: press **Hand to Chief of Staff** on the console meeting-notes card → `[Kickoff]` in #demo-gd-chief-of-staff, then ONE `[Goal proposal]` (G1, MLR) in #demo-gd-chief-actuary.
4a. **Approve the goal**: reply `confirm` (or `adjust <change>`) in the `[Goal proposal]` thread in #demo-gd-chief-actuary. Expect 1 proposal, then 1 live goal.
5. **Event**: `CALL GD_SIM_INJECT('pmpm_spike'); CALL GD_SIM_INJECT('dup_batch');` → `dup_batch (1842 lines loaded)`. MLR **89.23%** breach, OP PMPM **$527.41** breach (the duplicates are still loaded). The heartbeat wakes the Chief of Staff within one 5-minute period (~4 min in tests), and **with no prompt from you** it posts its plan for the live goals G1/G2 in #demo-gd-chief-of-staff ("bad data or bad code?") and tasks the specialists. Each goal logs an `attention` check.
6. **Act A, data fix in Jira** (~2 min): Data Quality runs `dq-incident` → Jira **COCD-n** `[Incident] Duplicate claims batch B-DUP-0917: 1,842 lines already loaded (Lakeside Health)`, a Bug under COCD-8 with the evidence. The Chief of Staff posts `[Decision] remediate B-DUP-0917 (Jira COCD-n)` in #demo-gd-data-steward. **Reply `approve` in that thread** (you are the Claims Data Steward). About 60 s later Data Quality runs `remediate`: REMEDIATED, 1,842 removed, MLR **89.23 → 89.00**, OP **$527.41 → $506.19**. COCD-n gets the before/after table and moves to **Done**, and the thread gets `[CoS] Remediated ...`. Show the Jira ticket.
7. **Act B, code fix as a PR** (~2 min, runs alongside the next acts): Fix-it runs `fixit-pr COCD-n` → PR **#n** `fix(intake): reject claim lines already loaded instead of loading them twice (COCD-n)`, author github-actions[bot], opened in ~25 s and linked from COCD-n. About 45 s later the CI plan comment appears: `DCM Plan to PROD successful`, `ALTER PROCEDURE GOAL_DRIVEN_DEMO.INTAKE.LOAD_INBOX_BATCH(VARCHAR)`, `Planned 1 entity (0 to create, 1 to alter, 0 to drop)`. The Chief of Staff posts the PR link in #demo-gd-chief-of-staff.
8. **Release** (you, as code owner and release owner, ~2 min): on PR #n click **Review changes → Approve**, then **Merge pull request**. In Actions → **Intake DCM: deploy to PROD** → Run workflow, `pr_number` = n. The `approvals` job checks that you are a release owner and that a code owner other than the author approved, then PROD runs plan → deploy (drops blocked) → **`snow dcm test` PASS** (1m45s in tests). Shortcut: `python3 ops/demo_ops.py release n`.
9. **Replay**: `python3 ops/demo_ops.py replay` → `Batch B-DUP-0917: loaded 0, rejected 1842 duplicate lines`, `NO_DUPLICATE_CLAIM_LINES` PASS. The scorecard doesn't move (MLR 89.00%). *"Jira fixed the data; the PR makes sure it can't happen again."*
10. **Act 1, options**: the bots run `GD_SIM_DRAFT_OPTIONS()` → forward MLR **89.51%**. OPT-1 −3.01 pts lands **86.50%** (~$150.5M/yr); OPT-4 lands 84.70%, flagged below the 85% floor. The Chief of Staff posts `[Decision]` in #demo-gd-chief-actuary.
11. **Approve**: reply `approve OPT-1` in the [Decision] thread. Within ~15 s the watcher wakes the Chief of Staff, which queues **RA-<date>-OPT-1** in Plan Ops (endorsed by the Chief Actuary, owner UM_DIRECTOR) and replies in the thread. The sim does not change.
12. **UM Director**: open Plan Operations → Work queue → **Accept**. The agent then runs `activate_policy` (`bash ../ops_v11/tests/cos_ops.sh activate <action_id>`), and the policy goes ACTIVE in Postgres (Active UM policies + Audit log show it).
13. **Flows back**: within ~60 s, `SELECT * FROM GD_V_OPS_PIPELINE` shows ENABLED → ACTIVE.
14. **Act 2**: `CALL GD_SIM_ADVANCE_DAYS(30)` ×4 → closes **88.53 → 87.59 → 86.85 → 86.10** (Mar is the first close in band). OPT-1 is applied effective 2027-01-01, and the goal is on_track x5.
15. **Act 3, guardrail**: `CALL GD_SIM_APPLY_OPTION('OPT-4')` → `Blocked: ... would push MLR below floor`. An enabled ops policy for OPT-4 stays BLOCKED too.
16. **After**: `bash demo_reset.sh --yes` → `ALL PASS` (about 3 min after a release: reverts main, deletes the branch, redeploys PROD baseline). `bash approvals_watcher.sh stop` when done for the day.

### Test record, 2026-12-18 (v1.2 duplicate-claims acts)

| Step | Result |
|---|---|
| Install v1.2 (`03_views.sql`, `04_procs.sql`) in GOAL_DRIVEN_DEMO.CORE | PASS: dup_batch leaves 1,842 loaded (MLR 89.23, OP 527.41); remediate → 89.00 / 506.19; options 89.51 |
| `demo_reset.sh --yes` (from PR #1 merged but never released: main had the fix, PROD at baseline) | ALL PASS 16/16: branch deleted, main restored by reset commit, PROD left at v0-baseline |
| `demo_preflight.sh` | ALL PASS (12 readiness + 16 verify) |
| Live run, step 5 inject 01:22:51Z | Heartbeat woke the CoS at 01:25:27Z but it only reported (see Blocked). Re-triggered with a task |
| Act A: DQ `dq-incident` → COCD-10 → CoS [Decision] 01:37:56Z → `approve` 01:38:10Z (Slack app, `GD_APPROVER=U0CPNRN8NE7`) → watcher → DQ `remediate` 01:39:18Z | PASS: 1,842 quarantined, 89.23 → 89.00, COCD-10 Done with comment, label gd-demo |
| Act B: Fix-it `fixit-pr COCD-10` → PR #2 01:41Z, plan comment (1 alter, 0 drops), Jira link | PASS |
| Release PR #2 (approve, merge, deploy run 50203392975) | PASS 1m45s: approvals, plan, deploy, `snow dcm test` all success |
| Replay B-DUP-0917 | PASS: loaded 0, rejected 1842, dcm test PASS, scorecard unchanged |
| CoS acks via `demo_ops.py say`, options [Decision], `approve OPT-1` → RA-20261218-OPT-1 QUEUED, `ui_e2e.py` Accept, activate, mirror 45 s, 4 closes | PASS: 88.53 / 87.59 / 86.85 / 86.10, OPT-4 Blocked, on_track x5 #134 |
| `demo_reset.sh --yes` | ALL PASS 16/16, 3m16s: COCD-10 archived, branch deleted, main reverted, PROD redeployed `v0-baseline-reset-20261218-015732` |
| Rerun via helpers: COCD-11, PR #3, release (run success), replay, options 89.51 | PASS |
| Final `demo_reset.sh --yes` | ALL PASS 16/16 (PROD `v0-baseline-reset-20261218-020445`) |

### Test record, 2026-12-17

| Step | Result |
|---|---|
| `demo_reset.sh` dry run | OK: listed 10 demo-run tasks, 1 run memo, Slack counts, 0 Jira run issues; changed nothing |
| `demo_reset.sh --yes` (from breach#75) | ALL PASS (11/11), 1m48s; mirror empty in 4 s |
| `demo_preflight.sh` | ALL PASS (10/10 + 11/11) |
| `ops_v11/tests/v11_e2e.sh` | ALL PASS (17 checks), closes 88.53/87.59/86.85/86.10, OPT-4 BLOCKED |
| Live watcher run: [Decision] + `approve OPT-1` reply → watcher (15 s) → CoS bot → RA-20261218-OPT-1 QUEUED (~15 s) | PASS |
| `ops_v11/tests/ui_e2e.py` (UM Director accepts in UI) | ALL PASS (5) |
| activate → mirror → 4 closes | PASS: 88.53/87.59/86.85/86.10, OPT-4 Blocked, on_track x5 #110 |
| Final `demo_reset.sh --yes` | ALL PASS (11/11) |

The live watcher test posted the reply as the Slack app with `GD_APPROVER=U0CPNRN8NE7` and a `GD_TEST_NOTE`, because there is no Jeevan user token. In a real run the reply is Jeevan's own.

### Blocked / to fix
- **Slack history clear.** The Slack app token (`snowy_jeevan`) can delete only its own messages, but the bots post as Jeevan (U06SVUSNE72) through the Slack MCP, which has no delete tool. Fix: create a Slack user token for Jeevan with `chat:write` + `channels:history` and save it (one line) to `~/.config/gd-demo/slack_user_token` (chmod 600), or export `SLACK_USER_TOKEN`. Reset then deletes them. Until then, the Day-0 marker separates runs.
- **Jira delete.** The Atlassian MCP has no delete, so run issues are closed and relabelled instead. Real deletion needs a Jira API token with Delete Issues permission on COCD.
- ~~v1.2 not in PROD~~: installed 2026-12-18.
- **Heartbeat turn only reports.** The fingerprint check routine has no prompt, so its woken turn reported the breach to the main chat and didn't start the plan (2026-12-18, same as 2026-12-17). The CoS core note now says to run gd-goal-steward steps 2-5 on a breach; not yet re-proven. Fallback during a live run: create a task for the CoS ("Scorecard breach: run gd-goal-steward"), as the test did.
- **Task-started CoS turns have no Slack tool.** So the approve turn skipped its `[CoS]` thread ack. Fixed with `demo_ops.py say` (Slack app, demo channels only), referenced in the CoS core and approvals-watch notes and the watcher wake text; the follow-up turn used it.
- **Red check on the bot PR.** The `pull_request`-event plan run on a github-actions[bot] PR ends `action_required`/`failure` with no log (GitHub doesn't run workflows for a token-authored PR without approval). The dispatched plan run succeeds and posts the plan comment. Cosmetic; say "the plan comment is the check" if anyone asks.
- **install.sql drift (pre-existing).** `install.sql` lacks the v1.1 `GD_SYNC_OPS_POLICIES()` call in `GD_SIM_ADVANCE_DAYS`; the live proc comes from `sql/04_procs.sql`. Reinstall with `sql/*` in RUNBOOK order, not `install.sql` alone, when v1.1 is in use.

### Test record, 2026-12-18 (v1.3: goals only after approval, heartbeat starts the plan)

| Step | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| Reset → VERIFY | ALL PASS (18) | ALL PASS (18) | ALL PASS (18) |
| Preflight | ALL PASS | ALL PASS | ALL PASS |
| Goals at Day 0 / after [Goal proposal] | 0 / 0 | 0 / 0 | 0 / 0 |
| Approve G1 + approve/adjust G2 → goals live | 2 in ~35 s (adjust SLA 99.5%) | 2 in 40 s | 2 in 40 s (adjust spend 100.5%) |
| Inject → plan posted by heartbeat, no manual task | ~4 min (old untitled heartbeat) | **238 s**, 4 specialist tasks | **235 s** |
| Goals log the breach | attention x2 | attention x2 | attention x2 |
| Act A remediation after approve | MLR 89.23 → 89.00, COCD-12 Done | ran (see note) | 106 s, COCD-14 |
| Act B Fix-it PR | PR #4 | PR #5 | - |
| Reset after run | ALL PASS, goals deleted | ALL PASS | ALL PASS |

Note, run 2: the test harness replied `approve` to a leftover pre-reset `[TEST] [Decision]` (COCD-10), and the watcher acted on it. Fix: the watcher now ignores replies to posts at or before the last reset, and a top-level reply maps only to posts made since then. Approvals in runs 1-3 were posted by the Slack app with `GD_APPROVER=U0CPNRN8NE7` + `GD_TEST_NOTE` (no Jeevan user token).

## Bot models and recording (2026-12-23, exec fallback)
- All six GD bots run on model `claude-sonnet-5-5` (set per bot in SnowBots: `curl -X PATCH localhost:8787/bots/<id> -d '{"model":"claude-sonnet-5-5"}'`). The model is not in git: check it before every exec run. Before 2026-12-23 they were `auto-intelligent` (CoS) / `auto`.
- Never record video of the console during an E2E run: headless video plus the laptop's backup/indexing/security agents starve the local `cortex` process every bot runs through (Scene 0 went from ~1 min to 8-17 min). Record walkthrough video with GD_SCREENCAST_DIR=<dir> (CDP screencast frames, real repaint video) then `python3 console/tests/tools/screencast_to_mp4.py <dir> <out.mp4> 15` after the run; never GD_RECORD_DIR (Playwright live video).
- Fallback: tag `exec-fallback` (two clean runs: perf_s55 15:17, perf_s55c 17:28). Older: `exec-fallback-v1` (auto models; run8/run9).

## Round C (2026-12-26): specialists do their own analysis

- **Trend** chooses the cuts and quantifies each driver from live data: `demo_ops.py driver-mix --dims <category|subcategory|provider_system,...> [--category X]` (latest 3 data months vs prior 3 trended 5%/yr, incurred, split into utilization vs unit cost, in $ and rolling-3m MLR pts; slices sum to the total). No expected driver is written in its skill. It stores its slices with `claim-done handle-gd-trend-analyst`.
- **Reserving** reads them (`demo_ops.py findings gd-trend-analyst --wait 420`, falls back to its own driver-mix), designs 2-4 levers and sizes, prices with `demo_ops.py price-options <file.json>` (dry run) and writes with `--commit`. Procedure `GD_SIM_PRICE_OPTIONS(OPTS, COMMIT)` (sql/14_round_c_options.sql) computes every option's MLR impact on the forward basis and enforces in code: any option below the 85% floor refuses the whole set (nothing written); the recommendation must land 86.1-86.4% (realized MLR ends ~0.5 pt above the forward landing; rc2 landed 86.55 and ended 87.05) and becomes OPT-1. `GD_SIM_DRAFT_OPTIONS()` (the canned four) is retired; `GD_SIM_APPLY_OPTION` also re-checks the stored landing against the floor.
- **FinOps** only when compute cost matters; prices from live warehouse metering / measured runs.
- Install: `snow sql -c hcls_demo -f sql/14_round_c_options.sql` after sql/04. E2E adds: every option has a computed MLR impact, none below 85%, figures re-price within 0.05 pt and match the workbook forward MLR, the [Decision] shows each option's MLR figure, and the set is not the canned list.

### Round C sign-off (2026-12-26): tag `exec-ready-2026-12-26-roundC`

Two consecutive full E2E ALL PASS on the fully agentic build: rcf3 (13:25-13:44 ET, 52/52) and rcf4 (13:54-14:13 ET, 52/52), commit c3c653a (`console/tests/evidence/night_rcf3.md`, `night_rcf4.md`).

**What the bots decide (agentic):**
- Chief of Staff drafts the goal itself, plans the team from note `capability-catalog` per breach (the scenario playbooks), and posts a `[CoS] Plan` with a `Why:` line.
- Data Quality decides bad data vs real cost and logs the Jira incident; Fix-it writes the intake guard PR.
- Trend picks its own cuts and drivers from live data (rcf4: +$299K / +1.6 MLR pts excess, nearly all outpatient; Lakeside infusion utilization ~60%, new Lakeside lab ~27%, Northgate imaging unit cost ~8%).
- Reserving designs and sizes its own levers (rcf4: OPT-1 Lakeside outpatient site-of-care and utilization program -2.63 pts -> 86.24%; OPT-2 Northgate imaging contract repricing -0.29 pts -> 88.58%).

**What stays fixed (guardrails, in code):** Jeevan's / persona approvals in Slack and GitHub; the `[Decision]` gate; the 85% MLR floor and 86.1-86.4% landing in `GD_SIM_PRICE_OPTIONS`; injected scenarios (feed resend, Feb close, fast-forward); one brief per specialist per breach (`demo_ops.py brief` tokens); say guard on live MLR; code-lock (repo read-only during a demo, changes only via the Fix-it PR).

**C3 fix (rcf2):** the CoS harness hung on `session/new` ~20 min, all 3 re-starts of the single "Part 1 goal met" wake timed out, and Scenario 2 stayed locked. `console_wakes` now re-arms that wake with a fresh task while the "Part 1 done" post is missing (CoS idle, none running, 6+ min apart, max 3).

**Fall back to Round B (`exec-ready-2026-12-25-roundB`, 398979b):**
1. `python3 goal_driven_demo/ops/demo_ops.py code-lock off; git checkout exec-ready-2026-12-25-roundB` (detached; never move or re-tag it).
2. Bots: copy `goal_driven_demo/ops/gd_notes_golden/*` to `~/.snowflake/bots/gd_notes_golden/` and `goal_driven_demo/ops/gd_bot_skills/*` into each bot's skills (or restore from `/tmp/gd_roundB_backup` / `/tmp/gd_roundB_backup2_*`); the next reset restores notes from the golden copy.
3. DB: re-run the Round B SQL (`snow sql -c hcls_demo -f install.sql`); Round B uses `GD_SIM_DRAFT_OPTIONS()` (the canned four), not sql/14.
4. Console: `cd goal_driven_demo/console && snow app deploy -c hcls_demo`; then `bash console_agent.sh stop; bash console_agent.sh start`, reset, and run one E2E.
