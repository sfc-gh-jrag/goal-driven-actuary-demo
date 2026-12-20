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
