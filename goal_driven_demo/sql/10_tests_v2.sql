-- Goal-Driven Actuary :: v2 :: 10 two-part story test (re-runnable; ends at Day 0). Expected values in ../RUNBOOK.md "v2".
-- Needs DCM PROD at demo-baseline (no intake guard) for step P1a to load the duplicates.
USE ROLE ACCOUNTADMIN; USE WAREHOUSE GOAL_DRIVEN_DEMO_WH; USE SCHEMA GOAL_DRIVEN_DEMO.CORE;
CALL GD_SIM_RESET();
SELECT 'D0' step, LISTAGG(ord || '=' || value || ':' || status, ' ') WITHIN GROUP (ORDER BY ord) s FROM GD_SCORECARD_SNAPSHOT;  -- MLR 86.83 on_track x5
CALL GD_SIM_FEED_RESEND();                                                    -- loaded_in_claims 1842, mlr 88.43
SELECT 'P1a' step, LISTAGG(ord || '=' || value || ':' || status, ' ') WITHIN GROUP (ORDER BY ord) s FROM GD_SCORECARD_SNAPSHOT;  -- 1=88.43:breach
CALL GD_SP_REMEDIATE_BATCH('B-DUP-0917');                                     -- REMEDIATED 1842, MLR 88.43 -> 86.83
SELECT 'P1b' step, LISTAGG(ord || '=' || value || ':' || status, ' ') WITHIN GROUP (ORDER BY ord) s FROM GD_SCORECARD_SNAPSHOT;  -- 1=86.83:on_track, 3=99.33:at_risk
CALL GD_SIM_FEB_CLOSE();                                                      -- clock 2027-02-04, data month 2027-01
SELECT 'P2a' step, LISTAGG(ord || '=' || value || ':' || status, ' ') WITHIN GROUP (ORDER BY ord) s FROM GD_SCORECARD_SNAPSHOT;  -- 1=88.66:breach 2=387.32:breach 3=100 4=100
CALL GD_SIM_DRAFT_OPTIONS();                                                  -- forward MLR 88.87
SELECT 'P2b' step, option_id, mlr_impact_pts, landing_mlr_forward, below_floor_flag FROM GD_OPTIONS ORDER BY 2;  -- OPT-1 86.50, OPT-4 84.70 true
CALL GD_SIM_APPLY_OPTION('OPT-1');                                            -- stands in for the ops policy (the demo applies it via GD_SYNC_OPS_POLICIES)
CALL GD_SIM_FAST_FORWARD(3);
SELECT 'EPI' step, LISTAGG(ord || '=' || value || ':' || status, ' ') WITHIN GROUP (ORDER BY ord) s FROM GD_SCORECARD_SNAPSHOT;  -- 1=87.00:on_track
SELECT 'EPI' step, * FROM GD_V_REALIZATION_MONITOR ORDER BY service_month;
CALL GD_SIM_RESET();
