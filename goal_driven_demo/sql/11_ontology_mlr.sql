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
