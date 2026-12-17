-- v1.1: operations -> data layer. UM policies enabled in Plan Operations (Snowflake Postgres GD_OPS_PG)
-- arrive here through the Postgres mirror GD_OPS_MIRROR. Each ACTIVE policy applies its option through
-- GD_SIM_APPLY_OPTION, so the MLR floor guard, audit and scorecard behave exactly as in v1.
-- GD_SIM_ADVANCE_DAYS calls this first, so a policy enabled in operations shows in the next refresh.
-- No mirror (v1-only install): returns without doing anything.
CREATE OR REPLACE PROCEDURE GOAL_DRIVEN_DEMO.CORE.GD_SYNC_OPS_POLICIES()
RETURNS STRING LANGUAGE SQL EXECUTE AS OWNER AS
$$
DECLARE
  has_mirror INTEGER;
  n INTEGER DEFAULT 0;
  out STRING DEFAULT '';
  res STRING;
  c1 CURSOR FOR
    SELECT p.policy_id, p.option_id, p.approved_by, p.enabled_by_agent
    FROM GD_OPS_MIRROR.OPS.UM_POLICIES p
    JOIN GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS o ON o.option_id = p.option_id
    WHERE p.policy_status = 'ACTIVE' AND o.status NOT IN ('APPLIED', 'BLOCKED')
    ORDER BY p.enabled_at;
BEGIN
  SELECT COUNT(*) INTO :has_mirror FROM GD_OPS_MIRROR.INFORMATION_SCHEMA.TABLES
    WHERE table_schema = 'OPS' AND table_name = 'UM_POLICIES';
  IF (:has_mirror = 0) THEN
    RETURN 'No ops mirror';
  END IF;
  FOR r IN c1 DO
    LET pid STRING := r.policy_id;
    LET oid STRING := r.option_id;
    LET who STRING := r.approved_by;
    LET agent STRING := r.enabled_by_agent;
    CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_APPLY_OPTION(:oid) INTO :res;
    INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_AUDIT_LOG SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, CURRENT_USER(), 'OPS_POLICY_SYNC',
      :pid || ' (' || :oid || ') approved by ' || :who || ', enabled by ' || :agent || ': ' || :res;
    INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS (event_ts, event_type, detail)
      SELECT CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, 'OPS_POLICY_SYNC', :pid || ' ' || :oid || ' approved by ' || :who;
    n := n + 1;
    out := out || :oid || ' ';
  END FOR;
  RETURN IFF(:n = 0, 'No new ops policies', 'Synced ' || :n || ': ' || TRIM(:out));
EXCEPTION
  WHEN STATEMENT_ERROR THEN
    -- Mirror database missing or not readable: v1 keeps working.
    RETURN 'Ops sync skipped: ' || SQLERRM;
END;
$$;

-- Ops status the bots and scorecard can read without touching Postgres.
CREATE OR REPLACE VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_OPS_PIPELINE AS
SELECT a.action_id, a.option_id, a.title, a.status AS action_status, a.endorsed_by, a.decided_by, a.decided_at,
       p.policy_id, p.policy_status, p.effective_date, p.enabled_by_agent, p.enabled_at,
       o.status AS option_status, o.effective_month, o.realized_mlr_impact_pts
FROM GD_OPS_MIRROR.OPS.RECOMMENDED_ACTIONS a
LEFT JOIN GD_OPS_MIRROR.OPS.UM_POLICIES p ON p.action_id = a.action_id
LEFT JOIN GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS o ON o.option_id = a.option_id;
