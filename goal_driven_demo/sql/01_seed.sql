-- Goal-Driven Actuary :: Phase 0 :: 01 seed (read-only masters). Deterministic (HASH-based).
-- Tunables: premium PMPM 3080; ancillary LAB line ~$96 (v2: the B-DUP-0917 resend alone lifts MLR 86.83 -> 88.43, breach); spike line ~$7,129 (41% persists from Jan-2027); Dec OP base scale 0.515 (offsets the LAB lines so Day 0 stays 86.83 / OP $305).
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
      * (0.8+0.4*u_amt) * POWER(1.004, idx-23) * IFF(category='OUTPATIENT' AND idx=23, 0.515, 1)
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
-- Lakeside 837 batch B-LKS-0917: 1,842 OP ancillary LAB lines (~$96) loaded on incident day; the dup batch copies these.
-- Kept out of INFUSION so they cannot be confused with the spike's high-cost biologic infusions.
SELECT 'CLKS2612'||LPAD(n,5,'0'), 1, 'M'||LPAD(ABS(HASH(n,'amem'))%2000+1,5,'0'),
  '2026-12-01'::DATE, '2026-12-01'::DATE, 'OUTPATIENT', 'LAB', 'Lakeside Health',
  ROUND(96*(0.5+(ABS(HASH(n,'aamt'))%100000)/100000.0)/0.92,2), ROUND(96*(0.5+(ABS(HASH(n,'aamt'))%100000)/100000.0),2),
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
