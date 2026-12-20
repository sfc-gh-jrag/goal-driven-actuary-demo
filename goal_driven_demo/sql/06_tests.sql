-- Goal-Driven Actuary :: Phase 0 :: 06 test script (re-runnable). Expected values in ../RUNBOOK.md
USE ROLE ACCOUNTADMIN; USE WAREHOUSE GOAL_DRIVEN_DEMO_WH; USE SCHEMA GOAL_DRIVEN_DEMO.CORE;
-- (a) baseline
CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_RESET();
SELECT 'A' step, metric, value, target, status, reason FROM GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT ORDER BY ord;
-- (b) OP PMPM spike
CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_INJECT('pmpm_spike');
SELECT 'B' step, metric, value, target, status, reason FROM GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT ORDER BY ord;
-- (c) duplicate batch -> auto-quarantine
CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_INJECT('dup_batch');
SELECT 'C' step, metric, value, target, status, reason FROM GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT ORDER BY ord;
SELECT 'C' step, COUNT(*) quarantined FROM GOAL_DRIVEN_DEMO.CORE.GD_QUARANTINE;
SELECT 'C' step, src, batch_id, subcategory, load_dt, COUNT(*) claims, ROUND(AVG(paid_amt)) avg_paid, ROUND(SUM(paid_amt)) total_paid FROM (
  SELECT 'claims' src, batch_id, subcategory, load_ts::DATE load_dt, paid_amt FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS
   WHERE provider_system='Lakeside Health' AND category='OUTPATIENT' AND service_month='2026-12-01' AND subcategory IN ('INFUSION','LAB')
  UNION ALL SELECT 'quarantine', batch_id, subcategory, load_ts::DATE, paid_amt FROM GOAL_DRIVEN_DEMO.CORE.GD_QUARANTINE)
GROUP BY 2,3,4,5 ORDER BY 2,3,4;
-- (c2) ingest guard: re-running the guard on the dup batch finds nothing left; no B-DUP rows in GD_CLAIMS
CALL GOAL_DRIVEN_DEMO.CORE.GD_INGEST_GUARD('B-DUP-0917');
SELECT 'C2' step, (SELECT COUNT(*) FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS WHERE batch_id='B-DUP-0917') dup_in_claims_expect_0,
  (SELECT COUNT(*) FROM GOAL_DRIVEN_DEMO.CORE.GD_QUARANTINE WHERE batch_id='B-DUP-0917') dup_quarantined_expect_1842,
  (SELECT COUNT(*) FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS WHERE batch_id='B-LKS-0917' AND subcategory='LAB') original_kept_expect_1842;
-- (d) priced options
CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_DRAFT_OPTIONS();
SELECT 'D' step, option_id, name, mlr_impact_pts, annual_savings_usd, annual_savings_demo_book_usd, below_floor_flag, reduction_pct,
  basis_mlr_forward, current_mlr_rolling, landing_mlr_forward, note FROM GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS ORDER BY 2;
CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_APPLY_OPTION('OPT-4');   -- expect Blocked (floor)
-- (e) apply valid option, advance 30 days
CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_APPLY_OPTION('OPT-1');
SELECT 'E0' step, * FROM GOAL_DRIVEN_DEMO.CORE.GD_V_BID_WORKBOOK ORDER BY line_no;   -- bid workbook after spike + OPT-1 applied, before emergence
CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_ADVANCE_DAYS(30);
SELECT 'E' step, metric, value, target, status, reason FROM GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT ORDER BY ord;
SELECT 'E' step, option_id, status, mlr_impact_pts, realized_mlr_impact_pts FROM GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS ORDER BY 2;
-- extra events
CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_INJECT('phi_gap');
SELECT 'X' step, metric, value, status FROM GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT WHERE ord = 4;
-- (f) clean baseline
CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_RESET();
SELECT 'F' step, metric, value, target, status FROM GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT ORDER BY ord;
SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_FINGERPRINT;
SELECT 'F' step, (SELECT current_sim_date FROM GOAL_DRIVEN_DEMO.CORE.GD_SIM_CLOCK) clock, (SELECT COUNT(*) FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS WHERE claim_id LIKE 'CSPK%') spike_rows,
  (SELECT COUNT(*) FROM GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS) options, (SELECT COUNT(*) FROM GOAL_DRIVEN_DEMO.CORE.GD_QUARANTINE) quarantined;
CALL GOAL_DRIVEN_DEMO.CORE.GD_INSTALL('GOAL_DRIVEN_DEMO.CORE');
CALL GOAL_DRIVEN_DEMO.CORE.GD_INSTALL('X; DROP TABLE Y');
