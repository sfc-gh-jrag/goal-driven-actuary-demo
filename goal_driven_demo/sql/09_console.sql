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
