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
