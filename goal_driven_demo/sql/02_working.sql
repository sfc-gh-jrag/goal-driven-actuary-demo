-- Goal-Driven Actuary :: Phase 0 :: 02 working tables (state the demo reads/changes)
USE ROLE ACCOUNTADMIN; USE WAREHOUSE GOAL_DRIVEN_DEMO_WH; USE SCHEMA GOAL_DRIVEN_DEMO.CORE;

CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS AS
SELECT *, paid_amt orig_paid_amt FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_CLAIMS WHERE paid_month <= '2026-12-01';

CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_FEED_ARRIVALS AS
SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_FEED_ARRIVALS WHERE business_date <= '2027-01-05';

CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_QUARANTINE AS
SELECT *, NULL::TIMESTAMP_NTZ quarantined_ts, NULL::STRING reason FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS WHERE 1=0;

CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_SIM_CLOCK (current_sim_date DATE);
INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_SIM_CLOCK VALUES ('2027-01-05');

CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS (event_id NUMBER AUTOINCREMENT START 1 INCREMENT 1 ORDER, event_ts TIMESTAMP_NTZ, event_type STRING, detail STRING);

CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS (
  option_id STRING, name STRING, description STRING, mlr_impact_pts NUMBER(8,2), annual_savings_usd NUMBER(14,0),
  below_floor_flag BOOLEAN, status STRING,
  slice_category STRING, slice_subcategory STRING, slice_provider STRING, reduction_pct NUMBER(6,4),
  effective_month DATE, applied_ts TIMESTAMP_NTZ, realized_mlr_impact_pts NUMBER(8,2),
  annual_savings_demo_book_usd NUMBER(14,0),
  basis_mlr_forward NUMBER(8,2), current_mlr_rolling NUMBER(8,2), landing_mlr_forward NUMBER(8,2), note STRING);   -- annual_savings_usd = -mlr_impact_pts x book.usd_per_mlr_pt ($5B MA book); demo_book = raw 2,000-member sim book

CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_AUDIT_LOG (ts TIMESTAMP_NTZ, actor STRING, action STRING, detail STRING);

CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_GOAL_CONFIG (goal_key STRING, param STRING, value NUMBER(10,2)) AS
SELECT * FROM VALUES ('mlr','target_low',86),('mlr','target_high',87),('mlr','floor',85),('trend','drift_threshold_pts',0.5),
  ('trend','on_track_max_pct',3),('trend','at_risk_max_pct',10),          -- OP PMPM % over priced
  ('tier1_sla','target_pct',100),('tier1_sla','at_risk_min_pct',98),('tier1_sla','window_days',30),
  ('phi','target_pct',100),('phi','at_risk_min_pct',95),
  ('spend','on_track_max_pct',101),('spend','at_risk_max_pct',103),       -- incurred vs budget (priced PMPM x MM)
  ('sim','realization_ramp_m1',0.40),                                      -- sim.realization_ramp: share of planned option savings realized
  ('sim','realization_ramp_m2',0.75),                                      --   by service month after the effective date (m1 = effective month)
  ('sim','realization_ramp_m3plus',0.90),
  ('sim','forward_credibility',0.41),                                      -- share of latest OP excess expected to persist (matches seed)
  ('book','usd_per_mlr_pt',50000000);                                     -- illustrative $5B MA book: 1 MLR pt = $50M

-- PHI column inventory: masking-policy coverage for the PHI goal (GD_SIM_INJECT('phi_gap') unmasks 2)
CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_PHI_INVENTORY (table_name STRING, column_name STRING, phi_type STRING, masked BOOLEAN) AS
SELECT * FROM VALUES
 ('GD_SEED_MEMBERS','MEMBER_ID','MEMBER_ID',TRUE),('GD_SEED_MEMBERS','AGE_BAND','DEMOGRAPHIC',TRUE),('GD_SEED_MEMBERS','COUNTY','GEOGRAPHIC',TRUE),
 ('GD_SEED_MEMBERS','RISK_SCORE_V28','CLINICAL',TRUE),('GD_CLAIMS','MEMBER_ID','MEMBER_ID',TRUE),('GD_CLAIMS','CLAIM_ID','CLAIM_ID',TRUE),
 ('GD_CLAIMS','SERVICE_MONTH','SERVICE_DATE',TRUE),('GD_CLAIMS','SUBCATEGORY','CLINICAL',TRUE),('GD_QUARANTINE','MEMBER_ID','MEMBER_ID',TRUE),
 ('GD_QUARANTINE','CLAIM_ID','CLAIM_ID',TRUE),('GD_SEED_CLAIMS','MEMBER_ID','MEMBER_ID',TRUE),('GD_SEED_CLAIMS','CLAIM_ID','CLAIM_ID',TRUE),
 ('GD_SEED_CLAIMS','SERVICE_MONTH','SERVICE_DATE',TRUE),('GD_SEED_CLAIMS_INCIDENT','MEMBER_ID','MEMBER_ID',TRUE),
 ('GD_SEED_CLAIMS_INCIDENT','CLAIM_ID','CLAIM_ID',TRUE),('GD_SEED_MEMBER_MONTHS','MEMBER_ID','MEMBER_ID',TRUE);

CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_IBNR_RESULTS (month DATE, method STRING, ibnr NUMBER(14,2), run_ts TIMESTAMP_NTZ);

-- One snapshot per close (data month): paid-to-date and IBNR by service month as estimated at that close.
-- Written by GD_IBNR_RUN; the IBNR revision at a close = incurred on earlier months now minus at the previous close.
CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_IBNR_HISTORY (close_month DATE, service_month DATE, paid NUMBER(14,2), ibnr NUMBER(14,2), run_ts TIMESTAMP_NTZ);
