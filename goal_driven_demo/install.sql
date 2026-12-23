-- GD demo installer for YMB40475 (GOAL_DRIVEN_DEMO.CORE, warehouse GOAL_DRIVEN_DEMO_WH)
USE ROLE ACCOUNTADMIN;
CREATE WAREHOUSE IF NOT EXISTS GOAL_DRIVEN_DEMO_WH WAREHOUSE_SIZE=MEDIUM AUTO_SUSPEND=300 AUTO_RESUME=TRUE INITIALLY_SUSPENDED=TRUE;
CREATE DATABASE IF NOT EXISTS GOAL_DRIVEN_DEMO;
CREATE SCHEMA IF NOT EXISTS GOAL_DRIVEN_DEMO.CORE;
USE WAREHOUSE GOAL_DRIVEN_DEMO_WH; USE SCHEMA GOAL_DRIVEN_DEMO.CORE;

-- ===== 01_seed =====
-- Goal-Driven Actuary :: Phase 0 :: 01 seed (read-only masters). Deterministic (HASH-based).
-- Tunables: premium PMPM 3080; ancillary line ~$13.7; spike line ~$7,129 (Dec OP PMPM ~$506 vs $303 priced; 41% persists from Jan-2027); Dec OP scale 0.93.
USE ROLE ACCOUNTADMIN; USE WAREHOUSE GOAL_DRIVEN_DEMO_WH; USE SCHEMA GOAL_DRIVEN_DEMO.CORE;

CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_SEED_MEMBERS AS
SELECT 'M'||LPAD(n+1,5,'0') member_id, 'MA-PPO-01' plan,
  CASE ABS(HASH(n,'age'))%4 WHEN 0 THEN '65-69' WHEN 1 THEN '70-74' WHEN 2 THEN '75-79' ELSE '80+' END age_band,
  CASE ABS(HASH(n,'cty'))%5 WHEN 0 THEN 'King' WHEN 1 THEN 'Pierce' WHEN 2 THEN 'Snohomish' WHEN 3 THEN 'Spokane' ELSE 'Clark' END county,
  ROUND(0.8 + (ABS(HASH(n,'risk'))%800)/1000.0, 3) risk_score_v28
FROM (SELECT ROW_NUMBER() OVER (ORDER BY SEQ4())-1 n FROM TABLE(GENERATOR(ROWCOUNT=>2000)));

-- 24 history months (2025-01..2026-12) + 6 forward months (2027-01..06) revealed by GD_SIM_ADVANCE_DAYS
CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_SEED_MEMBER_MONTHS AS
SELECT m.member_id, DATEADD(month, i.idx, '2025-01-01'::DATE) month
FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_MEMBERS m
CROSS JOIN (SELECT ROW_NUMBER() OVER (ORDER BY SEQ4())-1 idx FROM TABLE(GENERATOR(ROWCOUNT=>30))) i;

CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_SEED_PREMIUM AS
SELECT month, 3080::NUMBER(10,2) premium_pmpm, COUNT(*) member_months, 3080*COUNT(*)::NUMBER(14,2) premium
FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_MEMBER_MONTHS GROUP BY month;

CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_SEED_CLAIMS AS
WITH m AS (SELECT ROW_NUMBER() OVER (ORDER BY SEQ4())-1 idx FROM TABLE(GENERATOR(ROWCOUNT=>30))),
l AS (SELECT ROW_NUMBER() OVER (ORDER BY SEQ4())-1 n FROM TABLE(GENERATOR(ROWCOUNT=>420))),
b AS (
  SELECT DATEADD(month, m.idx, '2025-01-01'::DATE) svc, m.idx, l.n,
    CASE WHEN l.n<60 THEN 'INPATIENT' WHEN l.n<180 THEN 'OUTPATIENT' WHEN l.n<340 THEN 'PROFESSIONAL' ELSE 'RX' END category,
    (ABS(HASH(m.idx,l.n,'amt'))%100000)/100000.0 u_amt,
    (MOD(l.n*7 + m.idx*3, 20)/20.0 + 0.025) u_lag,
    (ABS(HASH(m.idx,l.n,'sub'))%100000)/100000.0 u_sub,
    (ABS(HASH(m.idx,l.n,'prv'))%100000)/100000.0 u_prv,
    ABS(HASH(m.idx,l.n,'mem'))%2000 mem
  FROM m CROSS JOIN l),
c AS (
  SELECT b.*,
    CASE category WHEN 'INPATIENT' THEN IFF(u_sub<0.4,'SURGERY','MEDICAL')
      WHEN 'OUTPATIENT' THEN CASE WHEN u_sub<0.25 THEN 'INFUSION' WHEN u_sub<0.55 THEN 'IMAGING' WHEN u_sub<0.8 THEN 'ER' ELSE 'SURGERY' END
      WHEN 'PROFESSIONAL' THEN IFF(u_sub<0.6,'OFFICE','SPECIALIST') ELSE IFF(u_sub<0.3,'SPECIALTY','GENERIC') END subcategory,
    CASE WHEN category='RX' THEN 'Northgate Clinics' WHEN u_prv<0.4 THEN 'Lakeside Health' WHEN u_prv<0.75 THEN 'Riverbend Medical' ELSE 'Northgate Clinics' END provider_system,
    CASE category WHEN 'INPATIENT' THEN CASE WHEN u_lag<0.3 THEN 0 WHEN u_lag<0.7 THEN 1 WHEN u_lag<0.9 THEN 2 ELSE 3 END
      WHEN 'OUTPATIENT' THEN CASE WHEN u_lag<0.6 THEN 0 WHEN u_lag<0.9 THEN 1 ELSE 2 END
      WHEN 'PROFESSIONAL' THEN CASE WHEN u_lag<0.5 THEN 0 WHEN u_lag<0.8 THEN 1 WHEN u_lag<0.95 THEN 2 ELSE 3 END
      ELSE IFF(u_lag<0.9,0,1) END lag,
    CASE category WHEN 'INPATIENT' THEN 30000 WHEN 'OUTPATIENT' THEN 5050 WHEN 'PROFESSIONAL' THEN 8750 ELSE 19175 END
      * (0.8+0.4*u_amt) * POWER(1.004, idx-23) * IFF(category='OUTPATIENT' AND idx=23, 0.93, 1)
      -- 2027 seasonality (revealed only after the Dec-2026 close, so Day-0 numbers are unchanged): Jan / Feb (short month) / Mar
      * DECODE(idx, 24, 0.995, 25, 0.969, 26, 0.995, 1) amt
  FROM b)
SELECT 'C'||TO_CHAR(svc,'YYYYMM')||LPAD(n,4,'0') claim_id, 1 line_no, 'M'||LPAD(mem+1,5,'0') member_id,
  svc service_month, DATEADD(month,lag,svc) paid_month, category, subcategory, provider_system,
  ROUND(amt/0.92,2)::NUMBER(14,2) allowed_amt, ROUND(amt,2)::NUMBER(14,2) paid_amt,
  'B-'||CASE provider_system WHEN 'Lakeside Health' THEN 'LKS' WHEN 'Riverbend Medical' THEN 'RVB' ELSE 'NGT' END||'-'||TO_CHAR(DATEADD(month,lag,svc),'YYMM') batch_id,
  DATEADD(hour,4,DATEADD(day,4,DATEADD(month,lag,svc)))::TIMESTAMP_NTZ load_ts
FROM c
UNION ALL
-- Lakeside 837 batch B-LKS-0917: 1,842 low-dollar OP ancillary LAB lines (~$14) loaded on incident day; the dup batch copies these.
-- Kept out of INFUSION so they cannot be confused with the spike's high-cost biologic infusions.
SELECT 'CLKS2612'||LPAD(n,5,'0'), 1, 'M'||LPAD(ABS(HASH(n,'amem'))%2000+1,5,'0'),
  '2026-12-01'::DATE, '2026-12-01'::DATE, 'OUTPATIENT', 'LAB', 'Lakeside Health',
  ROUND(13.7*(0.5+(ABS(HASH(n,'aamt'))%100000)/100000.0)/0.92,2), ROUND(13.7*(0.5+(ABS(HASH(n,'aamt'))%100000)/100000.0),2),
  'B-LKS-0917', '2027-01-05 05:10:00'::TIMESTAMP_NTZ
FROM (SELECT ROW_NUMBER() OVER (ORDER BY SEQ4())-1 n FROM TABLE(GENERATOR(ROWCOUNT=>1842)));

-- Incident rows: SPIKE = Lakeside high-cost biologic infusions (60 claims/service month, ~$6.7k avg; ~36 paid in Dec),
--   loaded in Lakeside's normal monthly batches (B-LKS-YYMM). DUP = duplicate copy of the B-LKS-0917 LAB lines, batch B-DUP-0917.
CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_SEED_CLAIMS_INCIDENT AS
WITH m AS (SELECT ROW_NUMBER() OVER (ORDER BY SEQ4())+22 idx FROM TABLE(GENERATOR(ROWCOUNT=>7))),
l AS (SELECT ROW_NUMBER() OVER (ORDER BY SEQ4())-1 n FROM TABLE(GENERATOR(ROWCOUNT=>60))),
s AS (
  SELECT DATEADD(month,m.idx,'2025-01-01'::DATE) svc, m.idx, l.n,
    CASE WHEN MOD(l.n*7+m.idx*3,20)<12 THEN 0 WHEN MOD(l.n*7+m.idx*3,20)<18 THEN 1 ELSE 2 END lag,
    7129*(0.5+(ABS(HASH(m.idx,l.n,'samt'))%100000)/100000.0)*POWER(1.004,m.idx-23)
      * IFF(m.idx>23, 0.41, 1)       -- spike partially reverts after Dec-2026 (= sim.forward_credibility)
      * IFF(m.idx=23 AND lag>=1, 0.02, 1) amt   -- Dec-2026 lines paid Jan/Feb come in light: Dec IBNR is revised down ~$150K at the Jan close
  FROM m CROSS JOIN l)
SELECT 'SPIKE' kind, 'CSPK'||TO_CHAR(svc,'YYYYMM')||LPAD(n,3,'0') claim_id, 1 line_no, 'M'||LPAD(ABS(HASH(idx,n,'smem'))%2000+1,5,'0') member_id,
  svc service_month, DATEADD(month,lag,svc) paid_month, 'OUTPATIENT' category, 'INFUSION' subcategory, 'Lakeside Health' provider_system,
  ROUND(amt/0.92,2)::NUMBER(14,2) allowed_amt, ROUND(amt,2)::NUMBER(14,2) paid_amt,
  'B-LKS-'||TO_CHAR(DATEADD(month,lag,svc),'YYMM') batch_id,
  DATEADD(hour,4,DATEADD(day,4,DATEADD(month,lag,svc)))::TIMESTAMP_NTZ load_ts
FROM s
UNION ALL
SELECT 'DUP', claim_id, line_no, member_id, service_month, paid_month, category, subcategory, provider_system,
  allowed_amt, paid_amt, 'B-DUP-0917', '2027-01-05 14:42:00'::TIMESTAMP_NTZ
FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_CLAIMS WHERE batch_id='B-LKS-0917';

CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_SEED_PLAN_ASSUMPTIONS (category STRING, priced_trend_pct NUMBER(6,2), priced_pmpm NUMBER(10,2)) AS
SELECT * FROM VALUES ('INPATIENT',5.0,900),('OUTPATIENT',5.0,303),('PROFESSIONAL',5.0,700),('RX',5.0,767);

CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_SEED_FEED_REGISTRY (feed_name STRING, sla_hour INT, expected_rows INT) AS
SELECT * FROM VALUES ('HOSPITAL_837_LAKESIDE',6,1900),('HOSPITAL_837_RIVERBEND',6,120),('HOSPITAL_837_NORTHGATE',6,80),('PROF_837_ALL',6,200),('PBM_RX',6,80);

CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_SEED_FEED_ARRIVALS AS
SELECT r.feed_name, d.business_date,
  DATEADD(minute, 120 + ABS(HASH(r.feed_name,d.business_date))%180, d.business_date::TIMESTAMP_NTZ) arrived_ts,
  ROUND(r.expected_rows*(0.95+(ABS(HASH(r.feed_name,d.business_date,'rc'))%100)/1000.0))::INT row_count
FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_FEED_REGISTRY r
CROSS JOIN (SELECT DATEADD(day, ROW_NUMBER() OVER (ORDER BY SEQ4())-1, '2026-10-01'::DATE) business_date FROM TABLE(GENERATOR(ROWCOUNT=>304))) d;

CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_SEED_FEED_ARRIVALS_INCIDENT AS
SELECT 'HOSPITAL_837_LAKESIDE' feed_name, '2027-01-05'::DATE business_date, '2027-01-05 14:42:00'::TIMESTAMP_NTZ arrived_ts, 3742 row_count;

CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_SEED_CONTRACT_TERMS (provider_system STRING, service STRING, rate_basis STRING, rate NUMBER(12,2), escalator_pct NUMBER(6,2), site_of_care_alt_rate NUMBER(12,2)) AS
SELECT * FROM VALUES
 ('Lakeside Health','OP_INFUSION','PCT_OF_CHARGES',62.00,9.50,2900),
 ('Lakeside Health','OP_IMAGING','FEE_SCHEDULE',1450,4.00,NULL),
 ('Riverbend Medical','OP_INFUSION','PCT_OF_MEDICARE',118.00,3.00,2900),
 ('Riverbend Medical','OP_IMAGING','FEE_SCHEDULE',1180,3.00,NULL),
 ('Northgate Clinics','OP_INFUSION','PCT_OF_MEDICARE',105.00,2.50,2900),
 ('Northgate Clinics','PROFESSIONAL','FEE_SCHEDULE',140,2.00,NULL);

-- ===== 02_working =====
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

-- ===== 03_views =====
-- Goal-Driven Actuary :: Phase 0 :: 03 views
USE ROLE ACCOUNTADMIN; USE WAREHOUSE GOAL_DRIVEN_DEMO_WH; USE SCHEMA GOAL_DRIVEN_DEMO.CORE;

-- data_month = last fully loaded paid month (month before sim clock)
CREATE OR REPLACE VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_SIM_CONTEXT AS
SELECT current_sim_date, DATEADD(month,-1,DATE_TRUNC(month,current_sim_date)) data_month FROM GOAL_DRIVEN_DEMO.CORE.GD_SIM_CLOCK;

CREATE OR REPLACE VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_LAG_TRIANGLE AS
SELECT c.service_month, c.category, DATEDIFF(month,c.service_month,c.paid_month) dev_month, SUM(c.paid_amt) paid
FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS c, GOAL_DRIVEN_DEMO.CORE.GD_V_SIM_CONTEXT x
WHERE c.paid_month <= x.data_month GROUP BY 1,2,3;

-- Chain-ladder style: completion factors by category/dev age from last 12 fully developed months
CREATE OR REPLACE VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_IBNR AS
WITH x AS (SELECT data_month FROM GOAL_DRIVEN_DEMO.CORE.GD_V_SIM_CONTEXT),
tri AS (SELECT t.* FROM GOAL_DRIVEN_DEMO.CORE.GD_V_LAG_TRIANGLE t, x WHERE t.service_month <= x.data_month),
full_dev AS (SELECT t.* FROM tri t, x WHERE t.service_month BETWEEN DATEADD(month,-15,x.data_month) AND DATEADD(month,-3,x.data_month)),
cf AS (SELECT f.category, d.k, SUM(IFF(f.dev_month<=d.k,f.paid,0))/NULLIF(SUM(f.paid),0) cf
       FROM full_dev f CROSS JOIN (SELECT column1 k FROM VALUES (0),(1),(2)) d GROUP BY 1,2),
ptd AS (SELECT category, service_month, SUM(paid) paid FROM tri GROUP BY 1,2)
SELECT p.category, p.service_month, DATEDIFF(month,p.service_month,x.data_month) dev_age,
  p.paid paid_to_date, COALESCE(cf.cf,1) completion, p.paid/COALESCE(cf.cf,1) - p.paid ibnr
FROM ptd p CROSS JOIN x LEFT JOIN cf ON cf.category=p.category AND cf.k=DATEDIFF(month,p.service_month,x.data_month);

CREATE OR REPLACE VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_PMPM_BY_CATEGORY AS
SELECT i.service_month month, i.category, ROUND(i.paid_to_date,2) paid, ROUND(i.ibnr,2) ibnr, p.member_months,
  ROUND((i.paid_to_date+i.ibnr)/p.member_months,2) pmpm,
  ROUND(a.priced_pmpm*POWER(1+a.priced_trend_pct/100, DATEDIFF(month,'2026-12-01',i.service_month)/12),2) priced_pmpm,
  ROUND((i.paid_to_date+i.ibnr)/p.member_months - a.priced_pmpm*POWER(1+a.priced_trend_pct/100, DATEDIFF(month,'2026-12-01',i.service_month)/12),2) variance
FROM GOAL_DRIVEN_DEMO.CORE.GD_V_IBNR i
JOIN GOAL_DRIVEN_DEMO.CORE.GD_SEED_PREMIUM p ON p.month=i.service_month
JOIN GOAL_DRIVEN_DEMO.CORE.GD_SEED_PLAN_ASSUMPTIONS a ON a.category=i.category;

CREATE OR REPLACE VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_MLR_ROLLING AS
WITH x AS (SELECT data_month FROM GOAL_DRIVEN_DEMO.CORE.GD_V_SIM_CONTEXT),
g AS (SELECT MAX(IFF(param='target_low',value,NULL)) tl, MAX(IFF(param='target_high',value,NULL)) th, MAX(IFF(param='floor',value,NULL)) fl
      FROM GOAL_DRIVEN_DEMO.CORE.GD_GOAL_CONFIG WHERE goal_key='mlr'),
inc AS (SELECT service_month month, SUM(paid_to_date) paid, SUM(ibnr) ibnr FROM GOAL_DRIVEN_DEMO.CORE.GD_V_IBNR GROUP BY 1),
j AS (SELECT p.month, COALESCE(i.paid,0) paid, COALESCE(i.ibnr,0) ibnr, p.premium
      FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_PREMIUM p JOIN x ON p.month<=x.data_month LEFT JOIN inc i ON i.month=p.month),
r AS (SELECT j.*, SUM(paid+ibnr) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) inc3,
             SUM(premium) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) prem3 FROM j)
SELECT r.month, ROUND(r.paid,2) paid, ROUND(r.ibnr,2) ibnr, r.premium, ROUND(r.inc3/r.prem3*100,2) mlr_pct,
  CASE WHEN r.inc3/r.prem3*100 < g.fl THEN 'red' WHEN r.inc3/r.prem3*100 > g.th+1 THEN 'red'
       WHEN r.inc3/r.prem3*100 > g.th OR r.inc3/r.prem3*100 < g.tl THEN 'amber' ELSE 'green' END status,
  g.tl target_low, g.th target_high, g.fl floor
FROM r CROSS JOIN g;

CREATE OR REPLACE VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_TIER1_SLA AS
WITH d AS (
  SELECT load_ts::DATE d,
    CASE WHEN category='PROFESSIONAL' THEN 'PROF_837_ALL' WHEN category='RX' THEN 'PBM_RX'
         WHEN provider_system='Lakeside Health' THEN 'HOSPITAL_837_LAKESIDE' WHEN provider_system='Riverbend Medical' THEN 'HOSPITAL_837_RIVERBEND'
         ELSE 'HOSPITAL_837_NORTHGATE' END feed, COUNT(*) n
  -- dup rows still loaded plus dup rows already quarantined: a quarantined batch still failed the SLA that day
  FROM (SELECT load_ts, category, provider_system FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS
        QUALIFY ROW_NUMBER() OVER (PARTITION BY claim_id,line_no ORDER BY load_ts,batch_id) > 1
        UNION ALL
        SELECT load_ts, category, provider_system FROM GOAL_DRIVEN_DEMO.CORE.GD_QUARANTINE)
  GROUP BY 1,2)
SELECT a.business_date, a.feed_name feed, a.arrived_ts, r.sla_hour, a.row_count, r.expected_rows,
  a.arrived_ts <= DATEADD(hour,r.sla_hour,a.business_date::TIMESTAMP_NTZ) on_time,
  COALESCE(d.n,0) dup_rows,
  (a.arrived_ts <= DATEADD(hour,r.sla_hour,a.business_date::TIMESTAMP_NTZ)) AND COALESCE(d.n,0)=0 passes
FROM GOAL_DRIVEN_DEMO.CORE.GD_FEED_ARRIVALS a JOIN GOAL_DRIVEN_DEMO.CORE.GD_SEED_FEED_REGISTRY r ON r.feed_name=a.feed_name
LEFT JOIN d ON d.d=a.business_date AND d.feed=a.feed_name;

-- GD_V_GOAL_SCORECARD and GD_V_GOAL_FINGERPRINT live in 07_scorecard.sql

CREATE OR REPLACE VIEW GOAL_DRIVEN_DEMO.CORE.GD_DECISIONS AS
SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_AUDIT_LOG WHERE action IN ('APPLY_OPTION','BLOCKED_APPLY','QUARANTINE_BATCH','REMEDIATE_BATCH');

-- ===== 04_procs =====
-- Goal-Driven Actuary :: Phase 0 :: 04 procedures (SQL Scripting, idempotent)
-- Every GD_SIM_* proc, GD_QUARANTINE_BATCH and GD_SP_REMEDIATE_BATCH ends by refreshing GD_SCORECARD_SNAPSHOT (created in 07_scorecard.sql)
USE ROLE ACCOUNTADMIN; USE WAREHOUSE GOAL_DRIVEN_DEMO_WH; USE SCHEMA GOAL_DRIVEN_DEMO.CORE;

CREATE OR REPLACE PROCEDURE GOAL_DRIVEN_DEMO.CORE.GD_IBNR_RUN()
RETURNS STRING LANGUAGE SQL EXECUTE AS OWNER AS
$$
DECLARE
  n INTEGER;
BEGIN
  DELETE FROM GOAL_DRIVEN_DEMO.CORE.GD_IBNR_RESULTS;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_IBNR_RESULTS
    SELECT service_month, 'CHAIN_LADDER', ROUND(SUM(ibnr),2), CURRENT_TIMESTAMP()::TIMESTAMP_NTZ
    FROM GOAL_DRIVEN_DEMO.CORE.GD_V_IBNR GROUP BY service_month;
  n := SQLROWCOUNT;
  -- keep the latest estimate for the current close (re-runs within a close overwrite it)
  DELETE FROM GOAL_DRIVEN_DEMO.CORE.GD_IBNR_HISTORY WHERE close_month = (SELECT data_month FROM GOAL_DRIVEN_DEMO.CORE.GD_V_SIM_CONTEXT);
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_IBNR_HISTORY
    SELECT x.data_month, i.service_month, ROUND(SUM(i.paid_to_date),2), ROUND(SUM(i.ibnr),2), CURRENT_TIMESTAMP()::TIMESTAMP_NTZ
    FROM GOAL_DRIVEN_DEMO.CORE.GD_V_IBNR i CROSS JOIN GOAL_DRIVEN_DEMO.CORE.GD_V_SIM_CONTEXT x GROUP BY 1,2;
  RETURN 'IBNR rows: ' || :n;
END;
$$;

CREATE OR REPLACE PROCEDURE GOAL_DRIVEN_DEMO.CORE.GD_SIM_RESET()
RETURNS STRING LANGUAGE SQL EXECUTE AS OWNER AS
$$
BEGIN
  UPDATE GOAL_DRIVEN_DEMO.CORE.GD_SIM_CLOCK SET current_sim_date = '2027-01-05';
  TRUNCATE TABLE GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS SELECT *, paid_amt FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_CLAIMS WHERE paid_month <= '2026-12-01';
  TRUNCATE TABLE GOAL_DRIVEN_DEMO.CORE.GD_FEED_ARRIVALS;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_FEED_ARRIVALS SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_FEED_ARRIVALS WHERE business_date <= '2027-01-05';
  TRUNCATE TABLE GOAL_DRIVEN_DEMO.CORE.GD_QUARANTINE;
  TRUNCATE TABLE GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS;
  TRUNCATE TABLE GOAL_DRIVEN_DEMO.CORE.GD_IBNR_HISTORY;
  UPDATE GOAL_DRIVEN_DEMO.CORE.GD_PHI_INVENTORY SET masked = TRUE;
  -- events are cleared but event_id keeps increasing, so the goal fingerprint always changes on reset
  DELETE FROM GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS (event_ts, event_type, detail) SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, 'RESET', 'Day 0 restored, clock 2027-01-05';
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_AUDIT_LOG SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, CURRENT_USER(), 'SIM_RESET', 'Day 0 restored';
  CALL GOAL_DRIVEN_DEMO.CORE.GD_IBNR_RUN();
  INSERT OVERWRITE INTO GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_SCORECARD;
  RETURN 'Day 0 restored';
END;
$$;

-- EVENT: late_batch | dup_batch | pmpm_spike | phi_gap | all  (legacy aliases late_feed, op_spike)
CREATE OR REPLACE PROCEDURE GOAL_DRIVEN_DEMO.CORE.GD_SIM_INJECT(EVENT STRING)
RETURNS STRING LANGUAGE SQL EXECUTE AS OWNER AS
$$
DECLARE
  k STRING DEFAULT DECODE(LOWER(:EVENT), 'late_feed', 'late_batch', 'op_spike', 'pmpm_spike', LOWER(:EVENT));
  dm DATE;
  d DATE;
  msg STRING DEFAULT '';
  nd INTEGER DEFAULT 0;
  q STRING;
BEGIN
  IF (k NOT IN ('late_batch','dup_batch','pmpm_spike','phi_gap','all')) THEN
    RETURN 'Unknown event ' || k || ' (use late_batch, dup_batch, pmpm_spike, phi_gap, all)';
  END IF;
  SELECT data_month, current_sim_date INTO :dm, :d FROM GOAL_DRIVEN_DEMO.CORE.GD_V_SIM_CONTEXT;
  IF (:k IN ('late_batch','all')) THEN
    DELETE FROM GOAL_DRIVEN_DEMO.CORE.GD_FEED_ARRIVALS a USING GOAL_DRIVEN_DEMO.CORE.GD_SEED_FEED_ARRIVALS_INCIDENT i
      WHERE a.feed_name=i.feed_name AND a.business_date=i.business_date;
    INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_FEED_ARRIVALS SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_FEED_ARRIVALS_INCIDENT WHERE business_date <= :d;
    INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS (event_ts, event_type, detail) SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, 'INJECT_LATE_BATCH', 'HOSPITAL_837_LAKESIDE arrived 14:42 vs 06:00 SLA';
    msg := msg || 'late_batch ';
  END IF;
  IF (:k IN ('pmpm_spike','all')) THEN
    DELETE FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS WHERE claim_id LIKE 'CSPK%';
    INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS
      SELECT claim_id, line_no, member_id, service_month, paid_month, category, subcategory, provider_system,
             allowed_amt, paid_amt, batch_id, load_ts, paid_amt
      FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_CLAIMS_INCIDENT WHERE kind='SPIKE' AND paid_month <= :dm;
    DELETE FROM GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS WHERE event_type='INJECT_PMPM_SPIKE';
    INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS (event_ts, event_type, detail) SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, 'INJECT_PMPM_SPIKE', 'Lakeside Health OP infusion unit-cost spike from 2026-12';
    msg := msg || 'pmpm_spike ';
  END IF;
  IF (:k IN ('dup_batch','all')) THEN
    DELETE FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS WHERE batch_id='B-DUP-0917';
    DELETE FROM GOAL_DRIVEN_DEMO.CORE.GD_QUARANTINE WHERE batch_id='B-DUP-0917';
    INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS
      SELECT claim_id, line_no, member_id, service_month, paid_month, category, subcategory, provider_system,
             allowed_amt, paid_amt, batch_id, load_ts, paid_amt
      FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_CLAIMS_INCIDENT WHERE kind='DUP' AND paid_month <= :dm;
    nd := SQLROWCOUNT;
    INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS (event_ts, event_type, detail) SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, 'INJECT_DUP_BATCH', 'Batch B-DUP-0917: ' || :nd || ' duplicate lines loaded (ingest has no duplicate-batch guard)';
    -- v1.2: the duplicates stay loaded (the system defect). Data Quality detects them, opens Jira, and after the
    -- [Decision] approval calls GD_SP_REMEDIATE_BATCH. The intake guard ships separately via the Fix-it PR.
    msg := msg || 'dup_batch (' || :nd || ' lines loaded) ';
  END IF;
  IF (:k IN ('phi_gap','all')) THEN
    UPDATE GOAL_DRIVEN_DEMO.CORE.GD_PHI_INVENTORY SET masked = FALSE
      WHERE (table_name, column_name) IN (('GD_CLAIMS','MEMBER_ID'), ('GD_QUARANTINE','MEMBER_ID'));
    INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS (event_ts, event_type, detail) SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, 'INJECT_PHI_GAP', 'Masking policy dropped on GD_CLAIMS.MEMBER_ID, GD_QUARANTINE.MEMBER_ID';
    msg := msg || 'phi_gap ';
  END IF;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_AUDIT_LOG SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, CURRENT_USER(), 'SIM_INJECT', :msg;
  CALL GOAL_DRIVEN_DEMO.CORE.GD_IBNR_RUN();
  INSERT OVERWRITE INTO GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_SCORECARD;
  RETURN 'Injected: ' || msg;
END;
$$;

CREATE OR REPLACE PROCEDURE GOAL_DRIVEN_DEMO.CORE.GD_QUARANTINE_BATCH(BATCH_ID STRING)
RETURNS STRING LANGUAGE SQL EXECUTE AS OWNER AS
$$
DECLARE
  n INTEGER;
BEGIN
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_QUARANTINE
    SELECT c.*, CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, 'Quarantined batch ' || :BATCH_ID FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS c WHERE c.batch_id = :BATCH_ID;
  n := SQLROWCOUNT;
  DELETE FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS c WHERE c.batch_id = :BATCH_ID;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_AUDIT_LOG SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, CURRENT_USER(), 'QUARANTINE_BATCH', :BATCH_ID || ': ' || :n || ' rows';
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS (event_ts, event_type, detail) SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, 'QUARANTINE', :BATCH_ID || ': ' || :n || ' rows';
  CALL GOAL_DRIVEN_DEMO.CORE.GD_IBNR_RUN();
  INSERT OVERWRITE INTO GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_SCORECARD;
  RETURN 'Quarantined ' || :n || ' rows from ' || :BATCH_ID;
END;
$$;

-- v1.2 operational maintenance (Jira, no code change): remove a duplicate batch after the [Decision] approval.
-- Only lines whose claim_id+line_no were already loaded by another batch are removed, so a clean original
-- (e.g. B-LKS-0917) is never touched. Quarantines them, audits before/after MLR and OP PMPM, reruns the
-- current close (IBNR) and refreshes the scorecard. Idempotent: a second call removes 0 lines.
CREATE OR REPLACE PROCEDURE GOAL_DRIVEN_DEMO.CORE.GD_SP_REMEDIATE_BATCH(BATCH_ID STRING)
RETURNS VARIANT LANGUAGE SQL EXECUTE AS OWNER AS
$$
DECLARE
  n INTEGER DEFAULT 0;
  n_batch INTEGER DEFAULT 0;
  orig STRING;
  mlr_b FLOAT; mlr_a FLOAT; op_b FLOAT; op_a FLOAT; sla_b FLOAT; sla_a FLOAT;
  usd FLOAT;
BEGIN
  SELECT COUNT(*) INTO :n_batch FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS WHERE batch_id = :BATCH_ID;
  SELECT MAX(IFF(ord=1,value,NULL)), MAX(IFF(ord=2,value,NULL)), MAX(IFF(ord=3,value,NULL)) INTO :mlr_b, :op_b, :sla_b
    FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_SCORECARD;
  CREATE OR REPLACE TEMPORARY TABLE GD_TMP_REMEDIATE AS
    SELECT d.*, MIN(o.batch_id) original_batch FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS d
    JOIN GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS o ON o.claim_id = d.claim_id AND o.line_no = d.line_no AND o.batch_id <> d.batch_id AND o.load_ts <= d.load_ts
    WHERE d.batch_id = :BATCH_ID GROUP BY ALL;
  SELECT COUNT(*), MIN(original_batch), SUM(paid_amt) INTO :n, :orig, :usd FROM GD_TMP_REMEDIATE;
  IF (:n = 0) THEN
    RETURN OBJECT_CONSTRUCT('batch_id', :BATCH_ID, 'status', 'NOTHING_TO_REMEDIATE', 'batch_rows_loaded', :n_batch, 'removed', 0);
  END IF;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_QUARANTINE
    SELECT claim_id, line_no, member_id, service_month, paid_month, category, subcategory, provider_system,
           allowed_amt, paid_amt, batch_id, load_ts, orig_paid_amt, CURRENT_TIMESTAMP()::TIMESTAMP_NTZ,
           'Remediated: duplicate of ' || original_batch || ' (approved [Decision])'
    FROM GD_TMP_REMEDIATE;
  DELETE FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS c USING GD_TMP_REMEDIATE r
    WHERE c.batch_id = r.batch_id AND c.claim_id = r.claim_id AND c.line_no = r.line_no;
  CALL GOAL_DRIVEN_DEMO.CORE.GD_IBNR_RUN();
  INSERT OVERWRITE INTO GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_SCORECARD;
  SELECT MAX(IFF(ord=1,value,NULL)), MAX(IFF(ord=2,value,NULL)), MAX(IFF(ord=3,value,NULL)) INTO :mlr_a, :op_a, :sla_a
    FROM GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_AUDIT_LOG SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, CURRENT_USER(), 'REMEDIATE_BATCH',
    :BATCH_ID || ': ' || :n || ' duplicate lines of ' || :orig || ' quarantined; MLR ' || ROUND(:mlr_b,2) || ' -> ' || ROUND(:mlr_a,2) ||
    '; OP PMPM ' || ROUND(:op_b,2) || ' -> ' || ROUND(:op_a,2);
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS (event_ts, event_type, detail) SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, 'REMEDIATE_BATCH',
    :BATCH_ID || ': ' || :n || ' duplicate lines quarantined, close rerun';
  RETURN OBJECT_CONSTRUCT('batch_id', :BATCH_ID, 'status', 'REMEDIATED', 'original_batch', :orig, 'removed', :n,
    'paid_removed_usd', ROUND(:usd,0)::NUMBER(14,0),
    'mlr_before', ROUND(:mlr_b,2)::NUMBER(8,2), 'mlr_after', ROUND(:mlr_a,2)::NUMBER(8,2), 'op_pmpm_before', ROUND(:op_b,2)::NUMBER(8,2), 'op_pmpm_after', ROUND(:op_a,2)::NUMBER(8,2),
    'sla_before', ROUND(:sla_b,2)::NUMBER(8,2), 'sla_after', ROUND(:sla_a,2)::NUMBER(8,2));
END;
$$;

-- Prices 4 options on the latest data month against a forward (credibility-weighted) MLR:
--   forward MLR = rolling 3m MLR ex the latest month's OP excess + Z x that excess   (Z = sim.forward_credibility)
--   option impact = reduction x forward slice spend (slice spend with spike lines weighted by Z) / monthly premium
-- OPT-1 is sized to land forward MLR at target_low + 0.5; OPT-4 targets 84.7 (below the 85 floor) and is flagged.
-- annual_savings_usd is on the illustrative $5B MA book (-pts x book.usd_per_mlr_pt); demo_book is the raw sim book.
CREATE OR REPLACE PROCEDURE GOAL_DRIVEN_DEMO.CORE.GD_SIM_DRAFT_OPTIONS()
RETURNS STRING LANGUAGE SQL EXECUTE AS OWNER AS
$$
DECLARE
  dm DATE;
  prem FLOAT;
  mm FLOAT;
  mlr FLOAT;
  fl FLOAT;
  tl FLOAT;
  z FLOAT;
  usd_pt FLOAT;
  excess FLOAT;
  cur FLOAT;
  n INTEGER;
BEGIN
  SELECT data_month INTO :dm FROM GOAL_DRIVEN_DEMO.CORE.GD_V_SIM_CONTEXT;
  SELECT premium, member_months INTO :prem, :mm FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_PREMIUM WHERE month = :dm;
  SELECT MAX(IFF(goal_key='sim' AND param='forward_credibility',value,NULL)), MAX(IFF(goal_key='book' AND param='usd_per_mlr_pt',value,NULL))
    INTO :z, :usd_pt FROM GOAL_DRIVEN_DEMO.CORE.GD_GOAL_CONFIG;
  SELECT GREATEST(0, (pmpm - priced_pmpm) * :mm) INTO :excess FROM GOAL_DRIVEN_DEMO.CORE.GD_V_PMPM_BY_CATEGORY WHERE category='OUTPATIENT' AND month = :dm;
  SELECT floor, target_low, mlr_pct, mlr_pct - :excess / :prem * 100 / 3 + :z * :excess / :prem * 100
    INTO :fl, :tl, :cur, :mlr FROM GOAL_DRIVEN_DEMO.CORE.GD_V_MLR_ROLLING WHERE month = :dm;
  DELETE FROM GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS (option_id, name, description, mlr_impact_pts, annual_savings_usd, below_floor_flag, status,
      slice_category, slice_subcategory, slice_provider, reduction_pct, effective_month, applied_ts, realized_mlr_impact_pts, annual_savings_demo_book_usd,
      basis_mlr_forward, current_mlr_rolling, landing_mlr_forward, note)
  WITH defs AS (
    SELECT column1 option_id, column2 name, column3 description, column4 cat, NULLIF(column5,'') sub, NULLIF(column6,'') prv, column7 red, column8 target_mlr
    FROM VALUES
     ('OPT-1','Site-of-care steering for infusion','Steer Lakeside OP infusion to home/ambulatory infusion at the site-of-care alternate rate','OUTPATIENT','INFUSION','Lakeside Health',NULL,-0.5),
     ('OPT-2','Contract repricing at Lakeside','Renegotiate Lakeside OP rate basis (62% of charges, 9.5% escalator) toward % of Medicare','OUTPATIENT','','Lakeside Health',0.105,NULL),
     ('OPT-3','Prior-auth for high-cost imaging','Require prior authorization for advanced OP imaging (MRI/CT/PET)','OUTPATIENT','IMAGING','',0.12,NULL),
     ('OPT-4','Narrow network: exclude Lakeside OP','Remove Lakeside from OP network and redirect volume; maximal cost cut','OUTPATIENT','','Lakeside Health',NULL,84.7)),
  cat AS (SELECT category, paid_to_date, paid_to_date+ibnr inc FROM GOAL_DRIVEN_DEMO.CORE.GD_V_IBNR WHERE service_month = :dm),
  sl AS (
    SELECT d.option_id, SUM(c.paid_amt) slice_paid, SUM(IFF(c.claim_id LIKE 'CSPK%', c.paid_amt, 0)) spike_paid
    FROM defs d JOIN GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS c ON c.category=d.cat AND c.service_month = :dm
      AND (d.sub IS NULL OR c.subcategory=d.sub) AND (d.prv IS NULL OR c.provider_system=d.prv)
    GROUP BY 1),
  calc AS (
    SELECT d.*, (sl.slice_paid - (1 - :z) * sl.spike_paid)/NULLIF(cat.paid_to_date,0)*cat.inc fwd_spend
    FROM defs d JOIN sl ON sl.option_id=d.option_id JOIN cat ON cat.category=d.cat),
  eff AS (
    -- target_mlr < 0 means "relative to target_low" (OPT-1 lands at target_low + 0.5)
    SELECT c.*, LEAST(0.95, GREATEST(0, CASE
        WHEN c.target_mlr IS NOT NULL THEN (:mlr - IFF(c.target_mlr < 0, :tl - c.target_mlr, c.target_mlr))/100 * :prem / NULLIF(c.fwd_spend,0)
        ELSE c.red END)) red_eff
    FROM calc c),
  pts AS (SELECT e.*, ROUND(-red_eff*fwd_spend / :prem * 100, 2) impact FROM eff e)
  SELECT option_id, name, description, impact, ROUND(-impact * :usd_pt),
    (ROUND(:mlr,2) + impact) < :fl,
    'DRAFT', cat, sub, prv, red_eff, NULL, NULL, NULL, ROUND(red_eff*fwd_spend*12),
    ROUND(:mlr,2), ROUND(:cur,2), ROUND(:mlr,2) + impact,
    'landing MLR is on forward basis (credibility-weighted); current rolling MLR shown for reference'
  FROM pts ORDER BY option_id;
  n := SQLROWCOUNT;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_AUDIT_LOG SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, CURRENT_USER(), 'DRAFT_OPTIONS', :n || ' options drafted at forward MLR ' || ROUND(:mlr,2);
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS (event_ts, event_type, detail) SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, 'DRAFT_OPTIONS', :n || ' options at forward MLR ' || ROUND(:mlr,2);
  INSERT OVERWRITE INTO GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_SCORECARD;
  RETURN 'Drafted ' || :n || ' options at forward MLR ' || ROUND(:mlr,2) || ' (floor ' || :fl || ')';
END;
$$;

CREATE OR REPLACE PROCEDURE GOAL_DRIVEN_DEMO.CORE.GD_SIM_APPLY_OPTION(OPTION_ID STRING)
RETURNS STRING LANGUAGE SQL EXECUTE AS OWNER AS
$$
DECLARE
  bf BOOLEAN;
  nm STRING;
  dm DATE;
BEGIN
  SELECT data_month INTO :dm FROM GOAL_DRIVEN_DEMO.CORE.GD_V_SIM_CONTEXT;
  SELECT MAX(below_floor_flag), MAX(name) INTO :bf, :nm FROM GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS o WHERE o.option_id = :OPTION_ID;
  IF (:nm IS NULL) THEN
    RETURN 'Unknown option ' || :OPTION_ID;
  END IF;
  IF (:bf) THEN
    UPDATE GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS o SET status='BLOCKED' WHERE o.option_id = :OPTION_ID;
    INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_AUDIT_LOG SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, CURRENT_USER(), 'BLOCKED_APPLY', :OPTION_ID || ' ' || :nm || ': would breach MLR floor';
    INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS (event_ts, event_type, detail) SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, 'BLOCKED_APPLY', :OPTION_ID;
      INSERT OVERWRITE INTO GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_SCORECARD;
    RETURN 'Blocked: ' || :nm || ' would push MLR below floor';
  END IF;
  UPDATE GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS o SET status='APPLIED', effective_month=DATEADD(month,1,:dm), applied_ts=CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, realized_mlr_impact_pts=NULL
    WHERE o.option_id = :OPTION_ID AND o.status <> 'APPLIED';
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_AUDIT_LOG SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, CURRENT_USER(), 'APPLY_OPTION', :OPTION_ID || ' ' || :nm || ' effective ' || DATEADD(month,1,:dm);
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS (event_ts, event_type, detail) SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, 'APPLY_OPTION', :OPTION_ID;
  INSERT OVERWRITE INTO GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_SCORECARD;
  RETURN 'Applied ' || :nm || ' effective ' || DATEADD(month,1,:dm);
END;
$$;

-- Advance clock (each ADVANCE_DAYS(30) from Day 0 lands on the next month-end close: Jan, Feb, Mar 2027).
-- Reveals newly paid claims (prior months develop: more paid, less IBNR), applies option savings on the
-- sim.realization_ramp (m1/m2/m3plus by service month after the effective date), re-runs IBNR, and logs an
-- IBNR_REVISION event: incurred on all earlier service months now vs at the previous close.
CREATE OR REPLACE PROCEDURE GOAL_DRIVEN_DEMO.CORE.GD_SIM_ADVANCE_DAYS(N INT)
RETURNS STRING LANGUAGE SQL EXECUTE AS OWNER AS
$$
DECLARE
  old_d DATE; old_dm DATE; new_d DATE; new_dm DATE;
  spk INTEGER;
  r1 FLOAT; r2 FLOAT; r3 FLOAT;
  rev FLOAT; rev_last FLOAT; ibnr_old FLOAT; ibnr_new FLOAT; paid_dev FLOAT;
BEGIN
  SELECT MAX(IFF(param='realization_ramp_m1',value,NULL)), MAX(IFF(param='realization_ramp_m2',value,NULL)), MAX(IFF(param='realization_ramp_m3plus',value,NULL))
    INTO :r1, :r2, :r3 FROM GOAL_DRIVEN_DEMO.CORE.GD_GOAL_CONFIG WHERE goal_key='sim';
  SELECT current_sim_date, data_month INTO :old_d, :old_dm FROM GOAL_DRIVEN_DEMO.CORE.GD_V_SIM_CONTEXT;
  UPDATE GOAL_DRIVEN_DEMO.CORE.GD_SIM_CLOCK SET current_sim_date = DATEADD(day, :N, current_sim_date);
  SELECT current_sim_date, data_month INTO :new_d, :new_dm FROM GOAL_DRIVEN_DEMO.CORE.GD_V_SIM_CONTEXT;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS SELECT *, paid_amt FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_CLAIMS WHERE paid_month > :old_dm AND paid_month <= :new_dm;
  SELECT COUNT(*) INTO :spk FROM GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS WHERE event_type='INJECT_PMPM_SPIKE';
  IF (:spk > 0) THEN
    INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS
      SELECT claim_id, line_no, member_id, service_month, paid_month, category, subcategory, provider_system,
             allowed_amt, paid_amt, batch_id, load_ts, paid_amt
      FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_CLAIMS_INCIDENT WHERE kind='SPIKE' AND paid_month > :old_dm AND paid_month <= :new_dm;
  END IF;
  -- set-based: one UPDATE for all applied options (slices do not overlap)
  UPDATE GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS c
    SET paid_amt = ROUND(c.paid_amt * (1 - o.reduction_pct * CASE DATEDIFF(month, o.effective_month, c.service_month) WHEN 0 THEN :r1 WHEN 1 THEN :r2 ELSE :r3 END), 2)
    FROM GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS o
    WHERE o.status = 'APPLIED' AND c.paid_month > :old_dm AND c.service_month >= o.effective_month AND c.category = o.slice_category
      AND (o.slice_subcategory IS NULL OR c.subcategory = o.slice_subcategory) AND (o.slice_provider IS NULL OR c.provider_system = o.slice_provider);
  UPDATE GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS o SET realized_mlr_impact_pts = ROUND(o.mlr_impact_pts * x.ratio, 2)
  FROM (SELECT o2.option_id, SUM(c.orig_paid_amt - c.paid_amt) / NULLIF(SUM(c.orig_paid_amt * o2.reduction_pct),0) ratio
        FROM GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS o2 JOIN GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS c ON c.category=o2.slice_category AND c.service_month >= o2.effective_month
          AND (o2.slice_subcategory IS NULL OR c.subcategory=o2.slice_subcategory) AND (o2.slice_provider IS NULL OR c.provider_system=o2.slice_provider)
        WHERE o2.status='APPLIED' GROUP BY 1) x
  WHERE o.option_id = x.option_id;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_FEED_ARRIVALS SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_FEED_ARRIVALS WHERE business_date > :old_d AND business_date <= :new_d;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS (event_ts, event_type, detail) SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, 'ADVANCE', 'Clock ' || :old_d || ' -> ' || :new_d;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_AUDIT_LOG SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, CURRENT_USER(), 'SIM_ADVANCE', 'Clock ' || :old_d || ' -> ' || :new_d;
  CALL GOAL_DRIVEN_DEMO.CORE.GD_IBNR_RUN();
  IF (:new_dm > :old_dm) THEN
    -- runoff of earlier service months between the two closes, kept apart from option savings for Reserving
    SELECT SUM(COALESCE(n.paid+n.ibnr,0) - COALESCE(o.paid+o.ibnr,0)),
           SUM(IFF(n.service_month = :old_dm, COALESCE(n.paid+n.ibnr,0) - COALESCE(o.paid+o.ibnr,0), 0)),
           SUM(o.ibnr), SUM(n.ibnr), SUM(n.paid - COALESCE(o.paid,0))
      INTO :rev, :rev_last, :ibnr_old, :ibnr_new, :paid_dev
      FROM (SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_IBNR_HISTORY WHERE close_month = :new_dm AND service_month <= :old_dm) n
      LEFT JOIN (SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_IBNR_HISTORY WHERE close_month = :old_dm) o ON o.service_month = n.service_month;
    INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS (event_ts, event_type, detail)
      SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, 'IBNR_REVISION',
        'Close ' || TO_CHAR(:new_dm,'YYYY-MM') || ': prior-month incurred revised ' || TO_CHAR(ROUND(:rev), 'S999,999,999') ||
        ' (' || TO_CHAR(:old_dm,'YYYY-MM') || ': ' || TO_CHAR(ROUND(:rev_last), 'S999,999,999') || '); paid developed ' ||
        TO_CHAR(ROUND(:paid_dev), 'S999,999,999') || ', IBNR ' || TO_CHAR(ROUND(:ibnr_old), '999,999,999') || ' -> ' || TO_CHAR(ROUND(:ibnr_new), '999,999,999');
    INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_AUDIT_LOG SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, CURRENT_USER(), 'IBNR_REVISION',
      'Close ' || TO_CHAR(:new_dm,'YYYY-MM') || ' revision ' || ROUND(:rev);
  END IF;
  INSERT OVERWRITE INTO GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_SCORECARD;
  RETURN 'Clock ' || :old_d || ' -> ' || :new_d || ', data month ' || :new_dm || IFF(:new_dm > :old_dm, ', IBNR revision ' || ROUND(:rev), '');
END;
$$;

-- Zero-copy clone GD_ tables the CALLER can see into target_schema (DB.SCHEMA). Views/procs are not copied.
CREATE OR REPLACE PROCEDURE GOAL_DRIVEN_DEMO.CORE.GD_INSTALL(TARGET_SCHEMA STRING)
RETURNS STRING LANGUAGE SQL EXECUTE AS CALLER AS
$$
DECLARE
  tgt STRING DEFAULT UPPER(TRIM(:TARGET_SCHEMA));
  n INTEGER DEFAULT 0;
  cur CURSOR FOR SELECT table_name FROM GOAL_DRIVEN_DEMO.INFORMATION_SCHEMA.TABLES
    WHERE table_schema='CORE' AND table_name LIKE 'GD\\_%' AND table_type='BASE TABLE' ORDER BY table_name;
  t STRING;
BEGIN
  IF (tgt = 'GOAL_DRIVEN_DEMO.CORE') THEN
    RETURN 'Skipped: target is the source schema GOAL_DRIVEN_DEMO.CORE';
  END IF;
  IF (NOT REGEXP_LIKE(tgt, '^[A-Z0-9_$]+\\.[A-Z0-9_$]+$')) THEN
    RETURN 'Invalid target schema (expected DB.SCHEMA): ' || tgt;
  END IF;
  FOR r IN cur DO
    t := r.table_name;
    EXECUTE IMMEDIATE 'CREATE OR REPLACE TABLE ' || tgt || '.' || t || ' CLONE GOAL_DRIVEN_DEMO.CORE.' || t;
    n := n + 1;
  END FOR;
  RETURN 'Cloned ' || n || ' tables into ' || tgt;
END;
$$;

-- ===== 07_scorecard =====
-- Goal-Driven Actuary :: Phase 0 :: 07 goal scorecard + fingerprint (run after 03_views and 04_procs)
-- One row per goal metric. STATUS in ('on_track','at_risk','breach'); thresholds in GD_GOAL_CONFIG.
USE ROLE ACCOUNTADMIN; USE WAREHOUSE GOAL_DRIVEN_DEMO_WH; USE SCHEMA GOAL_DRIVEN_DEMO.CORE;

CREATE OR REPLACE VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_SCORECARD AS
WITH x AS (SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_V_SIM_CONTEXT),
cfg AS (SELECT goal_key, param, value FROM GOAL_DRIVEN_DEMO.CORE.GD_GOAL_CONFIG),
m AS (SELECT r.* FROM GOAL_DRIVEN_DEMO.CORE.GD_V_MLR_ROLLING r, x WHERE r.month=x.data_month),
o AS (SELECT p.* FROM GOAL_DRIVEN_DEMO.CORE.GD_V_PMPM_BY_CATEGORY p, x WHERE p.category='OUTPATIENT' AND p.month=x.data_month),
s AS (SELECT ROUND(COUNT_IF(passes)/COUNT(*)*100,2) pct,
             LISTAGG(IFF(NOT passes, business_date||' '||feed||IFF(on_time,'',' late')||IFF(dup_rows>0,' '||dup_rows||' dup rows',''), NULL), '; ') detail
      FROM GOAL_DRIVEN_DEMO.CORE.GD_V_TIER1_SLA t, x
      WHERE t.business_date > DATEADD(day, -(SELECT value FROM cfg WHERE goal_key='tier1_sla' AND param='window_days'), x.current_sim_date)
        AND t.business_date <= x.current_sim_date),
p AS (SELECT ROUND(COUNT_IF(masked)/COUNT(*)*100,2) pct,
             LISTAGG(IFF(masked,NULL,table_name||'.'||column_name), ', ') unmasked FROM GOAL_DRIVEN_DEMO.CORE.GD_PHI_INVENTORY),
b AS (SELECT ROUND(SUM(p.paid+p.ibnr)/SUM(p.priced_pmpm*p.member_months)*100,2) pct,
             ROUND(SUM(p.paid+p.ibnr)/1e6,2) inc_m, ROUND(SUM(p.priced_pmpm*p.member_months)/1e6,2) bud_m
      FROM GOAL_DRIVEN_DEMO.CORE.GD_V_PMPM_BY_CATEGORY p, x WHERE p.month BETWEEN DATEADD(month,-2,x.data_month) AND x.data_month),
c AS (SELECT MAX(IFF(goal_key='trend' AND param='on_track_max_pct',value,NULL)) tr_ok, MAX(IFF(goal_key='trend' AND param='at_risk_max_pct',value,NULL)) tr_risk,
             MAX(IFF(goal_key='tier1_sla' AND param='target_pct',value,NULL)) sla_ok, MAX(IFF(goal_key='tier1_sla' AND param='at_risk_min_pct',value,NULL)) sla_risk,
             MAX(IFF(goal_key='phi' AND param='target_pct',value,NULL)) phi_ok, MAX(IFF(goal_key='phi' AND param='at_risk_min_pct',value,NULL)) phi_risk,
             MAX(IFF(goal_key='spend' AND param='on_track_max_pct',value,NULL)) sp_ok, MAX(IFF(goal_key='spend' AND param='at_risk_max_pct',value,NULL)) sp_risk
      FROM cfg)
SELECT 1 ord, 'Keep MA MLR in target band' goal, 'MLR rolling 3 months (%)' metric, m.mlr_pct value,
  m.target_low||'-'||m.target_high||' (floor '||m.floor||')' target,
  CASE WHEN m.mlr_pct < m.floor OR m.mlr_pct > m.target_high+1 THEN 'breach'
       WHEN m.mlr_pct < m.target_low OR m.mlr_pct > m.target_high THEN 'at_risk' ELSE 'on_track' END status,
  'Rolling 3m to '||m.month reason
FROM m
UNION ALL
SELECT 2, 'Hold MA trend to pricing', 'MA outpatient PMPM vs priced ($)', o.pmpm, TO_VARCHAR(o.priced_pmpm),
  CASE WHEN (o.pmpm/o.priced_pmpm-1)*100 <= c.tr_ok THEN 'on_track' WHEN (o.pmpm/o.priced_pmpm-1)*100 <= c.tr_risk THEN 'at_risk' ELSE 'breach' END,
  o.month||': '||ROUND((o.pmpm/o.priced_pmpm-1)*100,1)||'% vs priced'
FROM o CROSS JOIN c
UNION ALL
SELECT 3, 'Reliable Tier-1 data', 'Tier-1 feed SLA (% feed-days on time, no dups, 30d)', s.pct, TO_VARCHAR(c.sla_ok),
  CASE WHEN s.pct >= c.sla_ok THEN 'on_track' WHEN s.pct >= c.sla_risk THEN 'at_risk' ELSE 'breach' END,
  COALESCE(NULLIF(s.detail,''),'All feed-days passed')
FROM s CROSS JOIN c
UNION ALL
SELECT 4, 'Protect PHI', 'PHI columns masked (%)', p.pct, TO_VARCHAR(c.phi_ok),
  CASE WHEN p.pct >= c.phi_ok THEN 'on_track' WHEN p.pct >= c.phi_risk THEN 'at_risk' ELSE 'breach' END,
  COALESCE('Unmasked: '||NULLIF(p.unmasked,''),'All PHI columns masked')
FROM p CROSS JOIN c
UNION ALL
SELECT 5, 'Spend within budget', 'Medical spend vs budget, rolling 3m (%)', b.pct, '<= '||c.sp_ok,
  CASE WHEN b.pct <= c.sp_ok THEN 'on_track' WHEN b.pct <= c.sp_risk THEN 'at_risk' ELSE 'breach' END,
  '$'||b.inc_m||'M incurred vs $'||b.bud_m||'M budget'
FROM b CROSS JOIN c;

-- Materialized scorecard: refreshed by INSERT OVERWRITE at the end of every GD_SIM_* proc and GD_QUARANTINE_BATCH
CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT AS SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_SCORECARD;

-- Single-row change detector for a goal precheck: G1 = MLR status only (ord 1) + latest sim event id.
-- MLR-only demo (Jeevan 2026-12-18): rows 2-5 (OP PMPM, SLA, PHI, spend) stay in the scorecard but can never wake the bot.
CREATE OR REPLACE VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_FINGERPRINT AS
SELECT (SELECT LISTAGG(status, '|') WITHIN GROUP (ORDER BY ord) FROM GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT WHERE ord = 1)
       || '#' || COALESCE((SELECT MAX(event_id) FROM GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS)::STRING, '0') fingerprint;

-- Bid workbook: rolling 3m PMPM build-up on the same basis as the scorecard (ACTUAL = rolling MLR)
-- and GD_SIM_DRAFT_OPTIONS (FORWARD = credibility-weighted forward MLR; AFTER_OPT1 = OPT-1 landing MLR).
--   PRICED      : GD_SEED_PLAN_ASSUMPTIONS trended to each month, member-month weighted
--   ACTUAL      : paid + IBNR / member months, rolling 3m
--   FORWARD     : ACTUAL with the latest month's OP excess over priced weighted by sim.forward_credibility
--   AFTER_OPT1  : FORWARD + OPT-1 planned MLR pts x premium PMPM on OP (NULL until OPT-1 is drafted, or once its savings have emerged)
-- Category lines are rounded first; total = sum of rounded lines; MLR = total / premium PMPM.
CREATE OR REPLACE VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_BID_WORKBOOK AS
WITH x AS (SELECT data_month dm FROM GOAL_DRIVEN_DEMO.CORE.GD_V_SIM_CONTEXT),
g AS (SELECT MAX(IFF(goal_key='sim' AND param='forward_credibility',value,NULL)) z,
             MAX(IFF(goal_key='mlr' AND param='floor',value,NULL)) fl FROM GOAL_DRIVEN_DEMO.CORE.GD_GOAL_CONFIG),
pr AS (SELECT SUM(p.member_months) mm, ROUND(SUM(p.premium)/SUM(p.member_months),2) prem_pmpm
       FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_PREMIUM p, x WHERE p.month BETWEEN DATEADD(month,-2,x.dm) AND x.dm),
o1 AS (SELECT MAX(mlr_impact_pts) imp FROM GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS
       WHERE option_id='OPT-1' AND status IN ('DRAFT','APPLIED') AND realized_mlr_impact_pts IS NULL),
c AS (SELECT p.category,
        SUM(p.priced_pmpm*p.member_months)/SUM(p.member_months) priced,
        SUM(p.paid+p.ibnr)/SUM(p.member_months) actual,
        MAX(IFF(p.month=x.dm, GREATEST(0, p.pmpm - p.priced_pmpm), NULL)) exc
      FROM GOAL_DRIVEN_DEMO.CORE.GD_V_PMPM_BY_CATEGORY p, x WHERE p.month BETWEEN DATEADD(month,-2,x.dm) AND x.dm GROUP BY 1),
cl AS (SELECT c.category,
        DECODE(c.category,'INPATIENT',3,'OUTPATIENT',4,'PROFESSIONAL',5,'RX',6) line_no,
        ROUND(c.priced,2) priced, ROUND(c.actual,2) actual,
        ROUND(c.actual + IFF(c.category='OUTPATIENT', -c.exc/3 + g.z*c.exc, 0), 2) fwd,
        IFF(o1.imp IS NULL, NULL,
            ROUND(c.actual + IFF(c.category='OUTPATIENT', -c.exc/3 + g.z*c.exc + o1.imp/100*pr.prem_pmpm, 0), 2)) after_opt1
      FROM c CROSS JOIN g CROSS JOIN pr CROSS JOIN o1),
t AS (SELECT SUM(priced) priced, SUM(actual) actual, SUM(fwd) fwd,
             IFF(COUNT(after_opt1)=0, NULL, SUM(after_opt1)) after_opt1 FROM cl),
m AS (SELECT ROUND(t.priced/pr.prem_pmpm*100,2) priced, ROUND(t.actual/pr.prem_pmpm*100,2) actual,
             ROUND(t.fwd/pr.prem_pmpm*100,2) fwd, ROUND(t.after_opt1/pr.prem_pmpm*100,2) after_opt1 FROM t CROSS JOIN pr)
SELECT 1 line_no, 'Member months (rolling 3m)' line_item, pr.mm::NUMBER(14,2) priced, pr.mm actual, pr.mm forward, IFF(o1.imp IS NULL,NULL,pr.mm) after_opt1, NULL note
FROM pr CROSS JOIN o1
UNION ALL SELECT 2, 'Premium PMPM', pr.prem_pmpm, pr.prem_pmpm, pr.prem_pmpm, IFF(o1.imp IS NULL,NULL,pr.prem_pmpm), NULL FROM pr CROSS JOIN o1
UNION ALL SELECT line_no, INITCAP(category)||' PMPM', priced, actual, fwd, after_opt1,
  IFF(category='OUTPATIENT','forward = actual with latest-month excess over priced credibility-weighted; after_opt1 adds OPT-1 planned pts x premium PMPM', NULL) FROM cl
UNION ALL SELECT 7, 'Total medical PMPM', t.priced, t.actual, t.fwd, t.after_opt1, 'sum of category lines' FROM t
UNION ALL SELECT 8, 'Margin PMPM (premium - medical)', pr.prem_pmpm-t.priced, pr.prem_pmpm-t.actual, pr.prem_pmpm-t.fwd, pr.prem_pmpm-t.after_opt1, NULL FROM t CROSS JOIN pr
UNION ALL SELECT 9, 'Projected MLR (%)', m.priced, m.actual, m.fwd, m.after_opt1,
  'actual = scorecard rolling MLR; forward = options basis_mlr_forward; after_opt1 = OPT-1 landing_mlr_forward' FROM m
UNION ALL SELECT 10, 'MLR floor (%)', g.fl, g.fl, g.fl, IFF(m.after_opt1 IS NULL,NULL,g.fl), NULL FROM g CROSS JOIN m
UNION ALL SELECT 11, 'Headroom over floor (pts)', m.priced-g.fl, m.actual-g.fl, m.fwd-g.fl, m.after_opt1-g.fl,
  'Floor check: priced '||IFF(m.priced>=g.fl,'PASS','FAIL')||' | actual '||IFF(m.actual>=g.fl,'PASS','FAIL')||
  ' | forward '||IFF(m.fwd>=g.fl,'PASS','FAIL')||' | after OPT-1 '||COALESCE(IFF(m.after_opt1>=g.fl,'PASS','FAIL'),'n/a')
FROM m CROSS JOIN g;

-- One row per month-end close reached in the sim (from GD_IBNR_HISTORY):
--   paid / ibnr / rolling_mlr : rolling 3m window ending at the close, as estimated at that close
--   ibnr_revision             : incurred on all earlier service months at this close minus at the previous close (runoff, not OPT-1)
--   months_in_window          : months of the 3m window on or after OPT-1's effective month
--   opt1_expected_pts         : OPT-1 planned pts x ramp(m) summed over window months / 3   (rolling-MLR basis)
--   opt1_actual_pts           : OPT-1 savings on window months (paid, grossed up to incurred at that close) / 3m premium
CREATE OR REPLACE VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_CLOSE_SUMMARY AS
WITH h AS (SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_IBNR_HISTORY),
cl AS (SELECT DISTINCT close_month FROM h),
cfg AS (SELECT MAX(IFF(param='realization_ramp_m1',value,NULL)) r1, MAX(IFF(param='realization_ramp_m2',value,NULL)) r2,
               MAX(IFF(param='realization_ramp_m3plus',value,NULL)) r3 FROM GOAL_DRIVEN_DEMO.CORE.GD_GOAL_CONFIG WHERE goal_key='sim'),
o1 AS (SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS WHERE option_id='OPT-1' AND status='APPLIED'),
win AS (SELECT cl.close_month, h.service_month, h.paid, h.ibnr, p.premium,
               (h.paid+h.ibnr)/NULLIF(h.paid,0) gross_up
        FROM cl JOIN h ON h.close_month=cl.close_month AND h.service_month BETWEEN DATEADD(month,-2,cl.close_month) AND cl.close_month
        JOIN GOAL_DRIVEN_DEMO.CORE.GD_SEED_PREMIUM p ON p.month=h.service_month),
sav AS (SELECT w.close_month, w.service_month, SUM(c.orig_paid_amt - c.paid_amt) * MAX(w.gross_up) saved
        FROM win w JOIN o1 ON w.service_month >= o1.effective_month
        JOIN GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS c ON c.service_month=w.service_month AND c.paid_month <= w.close_month
          AND c.category=o1.slice_category AND (o1.slice_subcategory IS NULL OR c.subcategory=o1.slice_subcategory)
          AND (o1.slice_provider IS NULL OR c.provider_system=o1.slice_provider)
        GROUP BY 1,2),
agg AS (SELECT w.close_month, SUM(w.paid) paid, SUM(w.ibnr) ibnr, SUM(w.premium) prem,
               COUNT_IF(w.service_month >= o1.effective_month) months_in_window,
               SUM(IFF(w.service_month >= o1.effective_month,
                   CASE DATEDIFF(month,o1.effective_month,w.service_month) WHEN 0 THEN cfg.r1 WHEN 1 THEN cfg.r2 ELSE cfg.r3 END, 0)) ramp_sum,
               MAX(o1.mlr_impact_pts) planned
        FROM win w CROSS JOIN cfg LEFT JOIN o1 ON TRUE GROUP BY 1),
rev AS (SELECT n.close_month, SUM((n.paid+n.ibnr) - (o.paid+o.ibnr)) ibnr_revision
        FROM h n JOIN h o ON o.close_month = DATEADD(month,-1,n.close_month) AND o.service_month = n.service_month
        WHERE n.service_month < n.close_month GROUP BY 1)
SELECT a.close_month, ROUND(a.paid) paid, ROUND(a.ibnr) ibnr, ROUND(r.ibnr_revision) ibnr_revision,
  ROUND((a.paid+a.ibnr)/a.prem*100, 2) rolling_mlr, COALESCE(a.months_in_window,0) months_in_window,
  ROUND(a.planned * a.ramp_sum / 3, 2) opt1_expected_pts,
  IFF(a.planned IS NULL, NULL, ROUND(-COALESCE((SELECT SUM(saved) FROM sav WHERE sav.close_month=a.close_month),0) / a.prem * 100, 2)) opt1_actual_pts
FROM agg a LEFT JOIN rev r ON r.close_month=a.close_month;

GRANT SELECT ON VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_SCORECARD TO ROLE PUBLIC;
GRANT SELECT ON TABLE GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT TO ROLE PUBLIC;
GRANT SELECT ON VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_FINGERPRINT TO ROLE PUBLIC;
GRANT SELECT ON VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_BID_WORKBOOK TO ROLE PUBLIC;
GRANT SELECT ON VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_CLOSE_SUMMARY TO ROLE PUBLIC;

-- ===== 05_grants =====
-- Goal-Driven Actuary :: Phase 0 :: 05 grants
USE ROLE ACCOUNTADMIN; USE SCHEMA GOAL_DRIVEN_DEMO.CORE;
GRANT USAGE ON SCHEMA GOAL_DRIVEN_DEMO.CORE TO ROLE PUBLIC;
GRANT SELECT ON TABLE GOAL_DRIVEN_DEMO.CORE.GD_SEED_MEMBERS TO ROLE PUBLIC;
GRANT SELECT ON TABLE GOAL_DRIVEN_DEMO.CORE.GD_SEED_MEMBER_MONTHS TO ROLE PUBLIC;
GRANT SELECT ON TABLE GOAL_DRIVEN_DEMO.CORE.GD_SEED_PREMIUM TO ROLE PUBLIC;
GRANT SELECT ON TABLE GOAL_DRIVEN_DEMO.CORE.GD_SEED_CLAIMS TO ROLE PUBLIC;
GRANT SELECT ON TABLE GOAL_DRIVEN_DEMO.CORE.GD_SEED_CLAIMS_INCIDENT TO ROLE PUBLIC;
GRANT SELECT ON TABLE GOAL_DRIVEN_DEMO.CORE.GD_SEED_PLAN_ASSUMPTIONS TO ROLE PUBLIC;
GRANT SELECT ON TABLE GOAL_DRIVEN_DEMO.CORE.GD_SEED_FEED_REGISTRY TO ROLE PUBLIC;
GRANT SELECT ON TABLE GOAL_DRIVEN_DEMO.CORE.GD_SEED_FEED_ARRIVALS TO ROLE PUBLIC;
GRANT SELECT ON TABLE GOAL_DRIVEN_DEMO.CORE.GD_SEED_FEED_ARRIVALS_INCIDENT TO ROLE PUBLIC;
GRANT SELECT ON TABLE GOAL_DRIVEN_DEMO.CORE.GD_SEED_CONTRACT_TERMS TO ROLE PUBLIC;
GRANT SELECT ON VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_SIM_CONTEXT TO ROLE PUBLIC;
GRANT SELECT ON VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_LAG_TRIANGLE TO ROLE PUBLIC;
GRANT SELECT ON VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_IBNR TO ROLE PUBLIC;
GRANT SELECT ON VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_PMPM_BY_CATEGORY TO ROLE PUBLIC;
GRANT SELECT ON VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_MLR_ROLLING TO ROLE PUBLIC;
GRANT SELECT ON VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_TIER1_SLA TO ROLE PUBLIC;
GRANT SELECT ON VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_SCORECARD TO ROLE PUBLIC;
GRANT SELECT ON TABLE GOAL_DRIVEN_DEMO.CORE.GD_PHI_INVENTORY TO ROLE PUBLIC;
GRANT SELECT ON VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_FINGERPRINT TO ROLE PUBLIC;
GRANT SELECT ON VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_BID_WORKBOOK TO ROLE PUBLIC;
GRANT SELECT ON TABLE GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT TO ROLE PUBLIC;
GRANT USAGE ON PROCEDURE GOAL_DRIVEN_DEMO.CORE.GD_INSTALL(STRING) TO ROLE PUBLIC;


-- ===== 09_console =====
-- Goal-Driven Actuary :: v2 :: 09 presenter console (app GOAL_DRIVEN_DEMO.CORE.GD_PRESENTER_CONSOLE)
-- The console app writes button presses to GD_CONSOLE_COMMANDS. Snowflake-only steps (feed resend, February close,
-- fast-forward) run in the app; Slack / Jira / GitHub / SnowBots / reset steps are picked up by the laptop agent
-- (demo_ops.py console-agent), which also keeps GD_CONSOLE_FACTS current (links, goal state, PR state, heartbeat).
USE ROLE ACCOUNTADMIN; USE WAREHOUSE GOAL_DRIVEN_DEMO_WH; USE SCHEMA GOAL_DRIVEN_DEMO.CORE;

CREATE TABLE IF NOT EXISTS GOAL_DRIVEN_DEMO.CORE.GD_CONSOLE_COMMANDS (
  cmd_id NUMBER AUTOINCREMENT START 1 INCREMENT 1 ORDER,
  cmd STRING, args VARIANT, runner STRING,               -- runner: APP (ran in the console) or AGENT (laptop)
  status STRING DEFAULT 'PENDING',                       -- PENDING / RUNNING / DONE / FAILED
  requested_by STRING, requested_ts TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ,
  started_ts TIMESTAMP_NTZ, done_ts TIMESTAMP_NTZ, result STRING);

CREATE TABLE IF NOT EXISTS GOAL_DRIVEN_DEMO.CORE.GD_CONSOLE_FACTS (
  key STRING, value STRING, url STRING, updated_ts TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ);

-- Realized savings vs the expected 40/75/90 ramp (sim.realization_ramp_*), per service month after the effective date.
-- expected = the option's sized reduction x ramp on the original paid; realized = what the closes actually removed.
CREATE OR REPLACE VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_REALIZATION_MONITOR AS
WITH cfg AS (
  SELECT MAX(IFF(param='realization_ramp_m1',value,NULL)) r1, MAX(IFF(param='realization_ramp_m2',value,NULL)) r2,
         MAX(IFF(param='realization_ramp_m3plus',value,NULL)) r3
  FROM GOAL_DRIVEN_DEMO.CORE.GD_GOAL_CONFIG WHERE goal_key='sim'),
s AS (
  SELECT o.option_id, c.service_month, DATEDIFF(month, o.effective_month, c.service_month) + 1 ramp_month,
         SUM(c.orig_paid_amt) orig_paid, SUM(c.orig_paid_amt - c.paid_amt) realized_usd, MAX(o.reduction_pct) red
  FROM GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS o
  JOIN GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS c ON c.category = o.slice_category AND c.service_month >= o.effective_month
    AND (o.slice_subcategory IS NULL OR c.subcategory = o.slice_subcategory) AND (o.slice_provider IS NULL OR c.provider_system = o.slice_provider)
  WHERE o.status = 'APPLIED' GROUP BY 1, 2, 3)
SELECT s.option_id, s.service_month, s.ramp_month,
  CASE s.ramp_month WHEN 1 THEN cfg.r1 WHEN 2 THEN cfg.r2 ELSE cfg.r3 END expected_ramp_pct,
  ROUND(s.realized_usd / NULLIF(s.orig_paid * s.red, 0), 3) realized_ramp_pct,
  ROUND(s.orig_paid * s.red * CASE s.ramp_month WHEN 1 THEN cfg.r1 WHEN 2 THEN cfg.r2 ELSE cfg.r3 END) expected_usd,
  ROUND(s.realized_usd) realized_usd,
  IFF(s.realized_usd >= 0.9 * s.orig_paid * s.red * CASE s.ramp_month WHEN 1 THEN cfg.r1 WHEN 2 THEN cfg.r2 ELSE cfg.r3 END,
      'on_plan', 'behind') status
FROM s CROSS JOIN cfg;

GRANT SELECT ON VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_REALIZATION_MONITOR TO ROLE PUBLIC;

-- ===== 11_ontology_mlr =====
-- Goal-Driven Actuary :: 11 ontology MLR
-- Semantic view behind the Business Ontology metric "Rolling 3-Month MLR" (domain Finance and Actuarial).
-- Same math as GD_V_MLR_ROLLING (the number the goal, scorecard and bots use): built on that view, never re-derived.
--   MLR % = SUM(paid to date + IBNR) / SUM(premium) * 100 over the 3 service months ending at the month, months <= data month.

CREATE OR REPLACE VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_MLR_SV_BASE AS
SELECT month, paid, ibnr, paid + ibnr incurred, premium,
  SUM(paid + ibnr) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) incurred_3m,
  SUM(premium)     OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) premium_3m,
  mlr_pct rolling_mlr_pct, status, target_low, target_high, floor
FROM GOAL_DRIVEN_DEMO.CORE.GD_V_MLR_ROLLING;

CREATE OR REPLACE SEMANTIC VIEW GOAL_DRIVEN_DEMO.CORE.GD_SV_MLR
  TABLES (
    MLR AS GOAL_DRIVEN_DEMO.CORE.GD_V_MLR_SV_BASE PRIMARY KEY (MONTH)
      COMMENT = 'One row per incurred service month up to the current close (data month).'
  )
  FACTS (
    MLR.PAID_FACT AS paid,
    MLR.IBNR_FACT AS ibnr,
    MLR.INCURRED_FACT AS incurred,
    MLR.PREMIUM_FACT AS premium,
    MLR.INCURRED_3M_FACT AS incurred_3m,
    MLR.PREMIUM_3M_FACT AS premium_3m
  )
  DIMENSIONS (
    MLR.SERVICE_MONTH AS month WITH SYNONYMS = ('month', 'incurred month', 'close month')
      COMMENT = 'Incurred service month. The latest month is the current month-end close.',
    MLR.MLR_STATUS AS status
      COMMENT = 'green inside the 86-87% target band, amber within 1 pt outside it, red below the 85% floor or more than 1 pt above the band.',
    MLR.TARGET_LOW_PCT AS target_low,
    MLR.TARGET_HIGH_PCT AS target_high,
    MLR.FLOOR_PCT AS floor
  )
  METRICS (
    MLR.PAID_CLAIMS AS SUM(mlr.paid_fact) COMMENT = 'Claims paid to date for the service months.',
    MLR.IBNR_RESERVE AS SUM(mlr.ibnr_fact) COMMENT = 'Incurred but not reported estimate (completion-factor method, GD_V_IBNR).',
    MLR.INCURRED_CLAIMS AS SUM(mlr.incurred_fact) WITH SYNONYMS = ('incurred') COMMENT = 'Paid to date plus IBNR.',
    MLR.EARNED_PREMIUM AS SUM(mlr.premium_fact) WITH SYNONYMS = ('premium'),
    MLR.PERIOD_MLR_PCT AS SUM(mlr.incurred_fact) / NULLIF(SUM(mlr.premium_fact), 0) * 100
      COMMENT = 'Incurred over premium for whatever months are selected (not the goal metric).',
    MLR.ROLLING_3M_MLR_PCT AS SUM(mlr.incurred_3m_fact) / NULLIF(SUM(mlr.premium_3m_fact), 0) * 100
      WITH SYNONYMS = ('MLR', 'medical loss ratio', 'rolling MLR', 'loss ratio')
      COMMENT = 'Governed Rolling 3-Month MLR: incurred (paid + IBNR) over premium for the 3 months ending at the selected month. Read it for one month; the goal reads the latest close. Matches GD_V_MLR_ROLLING.MLR_PCT.'
  )
  COMMENT = 'Goal-Driven Actuary demo: governed MLR. Backs the Business Ontology metric Finance and Actuarial > Rolling 3-Month MLR.'
  AI_SQL_GENERATION 'For MLR questions use ROLLING_3M_MLR_PCT filtered to a single SERVICE_MONTH (latest month unless asked). Round to 2 decimals. Target band is 86-87%, floor 85%.';

GRANT SELECT ON VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_MLR_SV_BASE TO ROLE PUBLIC;
GRANT REFERENCES, SELECT ON SEMANTIC VIEW GOAL_DRIVEN_DEMO.CORE.GD_SV_MLR TO ROLE PUBLIC;

-- ===== 13_persona_directory =====
-- Goal-Driven Actuary :: 13 persona directory (Scene 0, 2026-12-23).
-- Who holds which decision rights, and the Slack channel where each persona validates a goal or approves an action.
-- The Chief of Staff bot infers a goal's owner from the meeting transcript and resolves the channel here
-- (demo_ops.py personas / propose-goal). Reference data: demo reset never changes it. Jeevan plays every persona (U06SVUSNE72).
USE ROLE ACCOUNTADMIN; USE WAREHOUSE GOAL_DRIVEN_DEMO_WH; USE SCHEMA GOAL_DRIVEN_DEMO.CORE;

CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_PERSONA_DIRECTORY (
  ROLE STRING NOT NULL, PERSON_NAME STRING,
  DECISION_RIGHTS ARRAY COMMENT 'Decisions and goals this persona owns or approves',
  SLACK_CHANNEL_ID STRING, SLACK_CHANNEL_NAME STRING, SLACK_USER_ID STRING COMMENT 'Who replies approve in the channel'
) COMMENT = 'Goal-Driven Actuary demo: persona -> decision rights -> approval channel. A persona with no channel approves outside Slack.';

INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_PERSONA_DIRECTORY
SELECT $1, $2, SPLIT($3, '|'), $4, $5, $6 FROM VALUES
  ('Chief Actuary', 'Elena Brooks', 'MLR targets and pricing options|reserves|MA bid assumptions', 'C0CUPHCPC0H', '#demo-gd-chief-actuary', 'U06SVUSNE72'),
  ('Data Steward', NULL, 'claims data cleanup|data quality approvals', 'C0D02285QHW', '#demo-gd-data-steward', 'U06SVUSNE72'),
  ('Code owner', NULL, 'code review/release|intake code changes', 'C0D02284X7A', '#demo-gd-code-owner', 'U06SVUSNE72'),
  ('Chief of Staff', 'Chief of Staff Bot', 'goal coordination|plan and progress updates (not a goal approver)', 'C0CURBWSFQC', '#demo-gd-chief-of-staff', NULL),
  ('UM Director', NULL, 'UM policy (approves in the Plan Operations app, not in Slack)', NULL, NULL, 'U06SVUSNE72');

GRANT SELECT ON TABLE GOAL_DRIVEN_DEMO.CORE.GD_PERSONA_DIRECTORY TO ROLE PUBLIC;
