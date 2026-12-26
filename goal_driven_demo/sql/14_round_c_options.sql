-- Round C (2026-12-26): options are built by Reserving from Trend's findings, not drafted from a canned list.
-- GD_SIM_PRICE_OPTIONS(OPTS, COMMIT_OPTS) prices a bot-built option set against the live data, on the same forward
-- (credibility-weighted) basis the canned GD_SIM_DRAFT_OPTIONS used:
--   option impact = -reduction x forward slice spend (paid grossed up to incurred, spike lines weighted by Z) / monthly premium
-- OPTS: array of {name, description, lever, category, subcategory?, provider?, reduction_pct (0 < r <= 0.95)}.
-- COMMIT_OPTS = FALSE: price only (try sizes). TRUE: write GD_OPTIONS, with the guardrails enforced in code:
--   * any option landing below the MLR floor -> the whole set is refused, nothing written (no breaching option is ever proposed)
--   * at least one option must land between target_low+0.1 and target_low+0.4 (the realized MLR ends ~0.5 pt above the forward
--     landing as savings ramp in: rc2 2026-12-26 landed 86.55 and ended 87.05); the in-band option nearest the band middle becomes OPT-1
--     (the recommendation), the rest OPT-2.. by size of impact.
CREATE OR REPLACE PROCEDURE GOAL_DRIVEN_DEMO.CORE.GD_SIM_PRICE_OPTIONS(OPTS VARIANT, COMMIT_OPTS BOOLEAN)
RETURNS VARIANT LANGUAGE SQL EXECUTE AS OWNER AS
$$
DECLARE
  dm DATE; prem FLOAT; mm FLOAT; mlr FLOAT; fl FLOAT; tl FLOAT; th FLOAT; z FLOAT; usd_pt FLOAT; excess FLOAT; cur FLOAT;
  priced VARIANT; n_bad INTEGER; n_band INTEGER; n_inv INTEGER; n INTEGER;
BEGIN
  SELECT data_month INTO :dm FROM GOAL_DRIVEN_DEMO.CORE.GD_V_SIM_CONTEXT;
  SELECT premium, member_months INTO :prem, :mm FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_PREMIUM WHERE month = :dm;
  SELECT MAX(IFF(goal_key='sim' AND param='forward_credibility',value,NULL)), MAX(IFF(goal_key='book' AND param='usd_per_mlr_pt',value,NULL))
    INTO :z, :usd_pt FROM GOAL_DRIVEN_DEMO.CORE.GD_GOAL_CONFIG;
  SELECT GREATEST(0, (pmpm - priced_pmpm) * :mm) INTO :excess FROM GOAL_DRIVEN_DEMO.CORE.GD_V_PMPM_BY_CATEGORY WHERE category='OUTPATIENT' AND month = :dm;
  SELECT floor, target_low, target_high, mlr_pct, mlr_pct - :excess / :prem * 100 / 3 + :z * :excess / :prem * 100
    INTO :fl, :tl, :th, :cur, :mlr FROM GOAL_DRIVEN_DEMO.CORE.GD_V_MLR_ROLLING WHERE month = :dm;
  CREATE OR REPLACE TEMPORARY TABLE GD_TMP_PRICED AS
  WITH defs AS (
    SELECT f.index idx, f.value:name::STRING name, COALESCE(f.value:description::STRING, '') description,
           COALESCE(f.value:lever::STRING, '') lever, UPPER(f.value:category::STRING) cat,
           NULLIF(UPPER(f.value:subcategory::STRING),'') sub, NULLIF(f.value:provider::STRING,'') prv,
           f.value:reduction_pct::FLOAT red
    FROM TABLE(FLATTEN(input => :OPTS)) f),
  cat AS (SELECT category, paid_to_date, paid_to_date+ibnr inc FROM GOAL_DRIVEN_DEMO.CORE.GD_V_IBNR WHERE service_month = :dm),
  sl AS (
    SELECT d.idx, SUM(c.paid_amt) slice_paid, SUM(IFF(c.claim_id LIKE 'CSPK%', c.paid_amt, 0)) spike_paid
    FROM defs d JOIN GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS c ON c.category=d.cat AND c.service_month = :dm
      AND (d.sub IS NULL OR c.subcategory=d.sub) AND (d.prv IS NULL OR c.provider_system=d.prv)
    GROUP BY 1),
  calc AS (
    SELECT d.*, (sl.slice_paid - (1 - :z) * sl.spike_paid)/NULLIF(cat.paid_to_date,0)*cat.inc fwd_spend
    FROM defs d LEFT JOIN sl ON sl.idx=d.idx LEFT JOIN cat ON cat.category=d.cat)
  SELECT c.*, ROUND(-c.red*c.fwd_spend / :prem * 100, 2) impact,
         ROUND(:mlr,2) + ROUND(-c.red*c.fwd_spend / :prem * 100, 2) landing,
         ROUND(c.fwd_spend / :prem * 100 * 0.10, 2) pts_per_10pct,
         CASE WHEN c.name IS NULL OR c.cat IS NULL THEN 'name and category are required'
              WHEN c.red IS NULL OR c.red <= 0 OR c.red > 0.95 THEN 'reduction_pct must be > 0 and <= 0.95'
              WHEN c.fwd_spend IS NULL OR c.fwd_spend <= 0 THEN 'no claims in this slice for the latest data month' END invalid
  FROM calc c;
  SELECT ARRAY_AGG(OBJECT_CONSTRUCT_KEEP_NULL('name', name, 'lever', lever, 'category', cat, 'subcategory', sub, 'provider', prv,
           'reduction_pct', red, 'slice_forward_spend_month_usd', ROUND(fwd_spend), 'mlr_pts_per_10pct_reduction', pts_per_10pct,
           'mlr_impact_pts', impact, 'landing_mlr_forward', landing, 'annual_savings_usd', ROUND(-impact * :usd_pt),
           'below_floor', landing < :fl, 'in_band', landing BETWEEN :tl AND :th, 'warning_below_85_5', landing < :fl + 0.5, 'invalid', invalid))
           WITHIN GROUP (ORDER BY idx),
         COUNT_IF(invalid IS NOT NULL), COUNT_IF(invalid IS NULL AND landing < :fl), COUNT_IF(invalid IS NULL AND landing BETWEEN :tl + 0.1 AND :tl + 0.4)
    INTO :priced, :n_inv, :n_bad, :n_band FROM GD_TMP_PRICED;
  IF (NOT :COMMIT_OPTS) THEN
    RETURN OBJECT_CONSTRUCT('committed', FALSE, 'basis_mlr_forward', ROUND(:mlr,2), 'current_mlr_rolling', ROUND(:cur,2),
      'band', :tl || '-' || :th, 'floor', :fl, 'options', :priced);
  END IF;
  IF (:n_inv > 0 OR :n_bad > 0 OR :n_band = 0) THEN
    INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_AUDIT_LOG SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, CURRENT_USER(), 'REFUSED_OPTIONS',
      :n_inv || ' invalid, ' || :n_bad || ' below floor, ' || :n_band || ' in band';
    RETURN OBJECT_CONSTRUCT('committed', FALSE, 'refused', IFF(:n_bad > 0,
        'Refused: ' || :n_bad || ' option(s) would push forward MLR below the ' || :fl || '% floor. Drop or resize them; never propose them.',
        IFF(:n_inv > 0, 'Refused: invalid option(s), see invalid', 'Refused: no option lands between ' || (:tl + 0.1) || '% and ' || (:tl + 0.4) || '% (the realized MLR ends ~0.5 pt above the forward landing as savings ramp in, so the recommendation must land low in the band); resize the one you recommend')),
      'basis_mlr_forward', ROUND(:mlr,2), 'floor', :fl, 'options', :priced);
  END IF;
  DELETE FROM GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS (option_id, name, description, mlr_impact_pts, annual_savings_usd, below_floor_flag, status,
      slice_category, slice_subcategory, slice_provider, reduction_pct, effective_month, applied_ts, realized_mlr_impact_pts, annual_savings_demo_book_usd,
      basis_mlr_forward, current_mlr_rolling, landing_mlr_forward, note)
  SELECT 'OPT-' || ROW_NUMBER() OVER (ORDER BY IFF(landing BETWEEN :tl + 0.1 AND :tl + 0.4, ABS(landing - (:tl + 0.25)), 999), impact),
    name, description || IFF(lever = '', '', ' (lever: ' || lever || ')'), impact, ROUND(-impact * :usd_pt), FALSE, 'DRAFT',
    cat, sub, prv, red, NULL, NULL, NULL, ROUND(red*fwd_spend*12), ROUND(:mlr,2), ROUND(:cur,2), landing,
    'built by Reserving from the drivers; priced by GD_SIM_PRICE_OPTIONS on the forward basis (credibility-weighted); current rolling MLR shown for reference'
    || IFF(landing < :fl + 0.5, '; WARNING: within 0.5 pt of the floor', '')
  FROM GD_TMP_PRICED;
  n := SQLROWCOUNT;
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_AUDIT_LOG SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, CURRENT_USER(), 'DRAFT_OPTIONS', :n || ' options built and priced at forward MLR ' || ROUND(:mlr,2);
  INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS (event_ts, event_type, detail) SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, 'DRAFT_OPTIONS', :n || ' options at forward MLR ' || ROUND(:mlr,2);
  INSERT OVERWRITE INTO GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_SCORECARD;
  RETURN OBJECT_CONSTRUCT('committed', TRUE, 'basis_mlr_forward', ROUND(:mlr,2), 'current_mlr_rolling', ROUND(:cur,2), 'floor', :fl,
    'options', (SELECT ARRAY_AGG(OBJECT_CONSTRUCT('option_id', option_id, 'name', name, 'mlr_impact_pts', mlr_impact_pts,
       'landing_mlr_forward', landing_mlr_forward, 'annual_savings_usd', annual_savings_usd)) WITHIN GROUP (ORDER BY option_id) FROM GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS));
END;
$$;

-- The canned four-option list is retired (Round C): it only points at the data-driven path.
CREATE OR REPLACE PROCEDURE GOAL_DRIVEN_DEMO.CORE.GD_SIM_DRAFT_OPTIONS()
RETURNS STRING LANGUAGE SQL EXECUTE AS OWNER AS
$$
BEGIN
  RETURN 'Retired (Round C): build the options from the drivers and price them with demo_ops.py price-options (GD_SIM_PRICE_OPTIONS).';
END;
$$;

-- Apply re-checks the floor from the stored landing figure too (belt and braces on top of below_floor_flag).
CREATE OR REPLACE PROCEDURE GOAL_DRIVEN_DEMO.CORE.GD_SIM_APPLY_OPTION(OPTION_ID STRING)
RETURNS STRING LANGUAGE SQL EXECUTE AS OWNER AS
$$
DECLARE
  bf BOOLEAN;
  nm STRING;
  dm DATE;
  fl FLOAT;
BEGIN
  SELECT data_month INTO :dm FROM GOAL_DRIVEN_DEMO.CORE.GD_V_SIM_CONTEXT;
  SELECT MAX(value) INTO :fl FROM GOAL_DRIVEN_DEMO.CORE.GD_GOAL_CONFIG WHERE goal_key='mlr' AND param='floor';
  SELECT MAX(below_floor_flag OR landing_mlr_forward < :fl),
         MAX(name) INTO :bf, :nm FROM GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS o WHERE o.option_id = :OPTION_ID;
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
