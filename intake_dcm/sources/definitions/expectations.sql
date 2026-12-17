-- Data quality: a claim line (claim_id + line_no) must appear once in claims.
{% set sch = "GOAL_DRIVEN_DEMO.INTAKE" ~ sfx %}
{% set claims = (sch ~ ".GD_CLAIMS_SANDBOX") if sandbox else "GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS" %}

DEFINE VIEW {{ sch }}.V_CLAIM_LINE_KEYS
  DATA_METRIC_SCHEDULE = 'USING CRON 0 * * * * UTC'
  COMMENT = 'One row per claim line in claims, for the duplicate check'
AS SELECT claim_id || '-' || line_no AS line_key, batch_id FROM {{ claims }};

ATTACH DATA METRIC FUNCTION SNOWFLAKE.CORE.DUPLICATE_COUNT
  TO VIEW {{ sch }}.V_CLAIM_LINE_KEYS
  ON (LINE_KEY)
  EXPECTATION NO_DUPLICATE_CLAIM_LINES (value = 0);
