-- Goal-Driven Actuary :: Phase 0 :: 06 test script (re-runnable). Expected values in ../RUNBOOK.md
-- v2 note (2026-12-18): expected values below are v1.3 (pre-retune). The v2 two-part test is 10_tests_v2.sql.
USE ROLE ACCOUNTADMIN; USE WAREHOUSE GOAL_DRIVEN_DEMO_WH; USE SCHEMA GOAL_DRIVEN_DEMO.CORE;
-- (a) baseline
CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_RESET();
SELECT 'A' step, metric, value, target, status, reason FROM GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT ORDER BY ord;
-- (b) OP PMPM spike
CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_INJECT('pmpm_spike');
SELECT 'B' step, metric, value, target, status, reason FROM GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT ORDER BY ord;
-- (c) duplicate batch lands (ingest has no guard), Data Quality detects it, then GD_SP_REMEDIATE_BATCH after approval
CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_INJECT('dup_batch');
SELECT 'C0' step, metric, value, target, status, reason FROM GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT ORDER BY ord;   -- expect MLR 89.23, OP 527.41
SELECT 'C0' step, COUNT(*) dup_keys FROM (SELECT claim_id, line_no FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS GROUP BY 1,2 HAVING COUNT(*) > 1);   -- expect 1842
CALL GOAL_DRIVEN_DEMO.CORE.GD_SP_REMEDIATE_BATCH('B-LKS-0917');   -- expect NOTHING_TO_REMEDIATE (clean original is never touched)
CALL GOAL_DRIVEN_DEMO.CORE.GD_SP_REMEDIATE_BATCH('B-DUP-0917');   -- expect REMEDIATED, removed 1842, MLR 89.23 -> 89.00
CALL GOAL_DRIVEN_DEMO.CORE.GD_SP_REMEDIATE_BATCH('B-DUP-0917');   -- expect NOTHING_TO_REMEDIATE (idempotent)
SELECT 'C' step, metric, value, target, status, reason FROM GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT ORDER BY ord;
SELECT 'C' step, action, detail FROM GOAL_DRIVEN_DEMO.CORE.GD_AUDIT_LOG WHERE action = 'REMEDIATE_BATCH';
SELECT 'C' step, COUNT(*) quarantined FROM GOAL_DRIVEN_DEMO.CORE.GD_QUARANTINE;
SELECT 'C' step, src, batch_id, subcategory, load_dt, COUNT(*) claims, ROUND(AVG(paid_amt)) avg_paid, ROUND(SUM(paid_amt)) total_paid FROM (
  SELECT 'claims' src, batch_id, subcategory, load_ts::DATE load_dt, paid_amt FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS
   WHERE provider_system='Lakeside Health' AND category='OUTPATIENT' AND service_month='2026-12-01' AND subcategory IN ('INFUSION','LAB')
  UNION ALL SELECT 'quarantine', batch_id, subcategory, load_ts::DATE, paid_amt FROM GOAL_DRIVEN_DEMO.CORE.GD_QUARANTINE)
GROUP BY 2,3,4,5 ORDER BY 2,3,4;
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
