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
  -- v1.1: policies enabled in operations (via the Postgres mirror) apply before the clock moves.
  CALL GOAL_DRIVEN_DEMO.CORE.GD_SYNC_OPS_POLICIES();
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

-- v2 Part 1 (presenter console "Claims vendor resends September file"): the 837 vendor resends file 0917 as batch
-- B-DUP-0917. It lands in INTAKE.CLAIMS_INBOX and goes through whatever LOAD_INBOX_BATCH is deployed in PROD:
-- the demo-baseline code loads all 1,842 lines again (MLR 86.83 -> 88.43, breach); after the Fix-it PR is merged
-- and released, every line is rejected at intake. Records the late arrival, reruns IBNR and refreshes the scorecard.
CREATE OR REPLACE PROCEDURE GOAL_DRIVEN_DEMO.CORE.GD_SIM_FEED_RESEND()
RETURNS VARIANT LANGUAGE SQL EXECUTE AS OWNER AS
$$
DECLARE
  d DATE;
  res STRING;
  n_loaded INTEGER;
  n_rej INTEGER;
BEGIN
  SELECT current_sim_date INTO :d FROM GOAL_DRIVEN_DEMO.CORE.GD_V_SIM_CONTEXT;
  DELETE FROM GOAL_DRIVEN_DEMO.INTAKE.CLAIMS_INBOX WHERE batch_id = 'B-DUP-0917';
  INSERT INTO GOAL_DRIVEN_DEMO.INTAKE.CLAIMS_INBOX
    SELECT claim_id, line_no, member_id, service_month, paid_month, category, subcategory, provider_system,
           allowed_amt, paid_amt, batch_id, load_ts
    FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_CLAIMS_INCIDENT WHERE kind = 'DUP';
  CALL GOAL_DRIVEN_DEMO.INTAKE.LOAD_INBOX_BATCH('B-DUP-0917') INTO :res;
  SELECT COUNT(*) INTO :n_loaded FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS WHERE batch_id = 'B-DUP-0917';
  SELECT COUNT(*) INTO :n_rej FROM GOAL_DRIVEN_DEMO.CORE.GD_QUARANTINE WHERE batch_id = 'B-DUP-0917' AND reason LIKE 'Rejected at intake%';
  DELETE FROM GOAL_DRIVEN_DEMO.CORE.GD_FEED_ARRIVALS a USING GOAL_DRIVEN_DEMO.CORE.GD_SEED_FEED_ARRIVALS_INCIDENT i
    WHERE a.feed_name = i.feed_name AND a.business_date = i.business_date;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_FEED_ARRIVALS SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_FEED_ARRIVALS_INCIDENT WHERE business_date <= :d;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS (event_ts, event_type, detail) SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, 'FEED_RESEND',
    'HOSPITAL_837_LAKESIDE resent file 0917 as B-DUP-0917 via intake: ' || :res || '; in claims ' || :n_loaded || ', rejected ' || :n_rej;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_AUDIT_LOG SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, CURRENT_USER(), 'FEED_RESEND', :res;
  CALL GOAL_DRIVEN_DEMO.CORE.GD_IBNR_RUN();
  INSERT OVERWRITE INTO GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_SCORECARD;
  RETURN OBJECT_CONSTRUCT('result', :res, 'loaded_in_claims', :n_loaded, 'rejected_at_intake', :n_rej,
    'mlr', (SELECT value FROM GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT WHERE ord = 1));
END;
$$;

-- v2 Part 2 (console "Run February close"): the January data closes in early February and carries the genuine
-- Lakeside OP infusion unit-cost trend (Dec-2026 service onward), independent of the duplicate batch. Same spike
-- population as GD_SIM_INJECT('pmpm_spike'), then one close (ADVANCE_DAYS 30), so the scorecard refreshes once.
CREATE OR REPLACE PROCEDURE GOAL_DRIVEN_DEMO.CORE.GD_SIM_FEB_CLOSE()
RETURNS STRING LANGUAGE SQL EXECUTE AS OWNER AS
$$
DECLARE
  dm DATE;
  res STRING;
BEGIN
  SELECT data_month INTO :dm FROM GOAL_DRIVEN_DEMO.CORE.GD_V_SIM_CONTEXT;
  IF (:dm <> '2026-12-01') THEN
    RETURN 'Skipped: February close runs from the Day-0 clock (data month 2026-12), now ' || :dm;
  END IF;
  DELETE FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS WHERE claim_id LIKE 'CSPK%';
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS
    SELECT claim_id, line_no, member_id, service_month, paid_month, category, subcategory, provider_system,
           allowed_amt, paid_amt, batch_id, load_ts, paid_amt
    FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_CLAIMS_INCIDENT WHERE kind = 'SPIKE' AND paid_month <= :dm;
  DELETE FROM GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS WHERE event_type = 'INJECT_PMPM_SPIKE';
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS (event_ts, event_type, detail) SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, 'INJECT_PMPM_SPIKE',
    'February close: Lakeside Health OP infusion unit-cost trend from 2026-12 service';
  CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_ADVANCE_DAYS(30) INTO :res;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS (event_ts, event_type, detail) SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, 'FEB_CLOSE', :res;
  RETURN 'February close: ' || :res;
END;
$$;

-- v2 epilogue (console "Fast-forward 3 closes", labelled Simulated): N more month-end closes in one call.
CREATE OR REPLACE PROCEDURE GOAL_DRIVEN_DEMO.CORE.GD_SIM_FAST_FORWARD(N INT)
RETURNS STRING LANGUAGE SQL EXECUTE AS OWNER AS
$$
DECLARE
  res STRING;
  out STRING DEFAULT '';
BEGIN
  FOR i IN 1 TO N DO
    CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_ADVANCE_DAYS(30) INTO :res;
    out := out || :res || '; ';
  END FOR;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS (event_ts, event_type, detail) SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, 'FAST_FORWARD',
    'Simulated: ' || :N || ' closes';
  INSERT OVERWRITE INTO GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_SCORECARD;
  RETURN 'Simulated ' || :N || ' closes: ' || :out;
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
