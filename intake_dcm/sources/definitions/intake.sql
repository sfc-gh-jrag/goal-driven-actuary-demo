-- Claims intake: payer 837 batches land in CLAIMS_INBOX, LOAD_INBOX_BATCH moves them into claims.
{% set sch = "GOAL_DRIVEN_DEMO.INTAKE" ~ sfx %}
{% if sandbox %}
  {% set claims = sch ~ ".GD_CLAIMS_SANDBOX" %}
  {% set quarantine = sch ~ ".GD_QUARANTINE_SANDBOX" %}
{% else %}
  {% set claims = "GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS" %}
  {% set quarantine = "GOAL_DRIVEN_DEMO.CORE.GD_QUARANTINE" %}
{% endif %}

DEFINE SCHEMA {{ sch }} COMMENT = 'Claims intake (managed by DCM project GD_INTAKE{{ sfx }})';

DEFINE TABLE {{ sch }}.CLAIMS_INBOX (
  CLAIM_ID VARCHAR, LINE_NO NUMBER(1,0), MEMBER_ID VARCHAR, SERVICE_MONTH DATE, PAID_MONTH DATE,
  CATEGORY VARCHAR(12), SUBCATEGORY VARCHAR(10), PROVIDER_SYSTEM VARCHAR(17),
  ALLOWED_AMT NUMBER(37,2), PAID_AMT NUMBER(30,2), BATCH_ID VARCHAR, LOAD_TS TIMESTAMP_NTZ
) COMMENT = 'Incoming 837 claim lines, one batch per file';

{% if sandbox %}
DEFINE TABLE {{ claims }} (
  CLAIM_ID VARCHAR, LINE_NO NUMBER(1,0), MEMBER_ID VARCHAR, SERVICE_MONTH DATE, PAID_MONTH DATE,
  CATEGORY VARCHAR(12), SUBCATEGORY VARCHAR(10), PROVIDER_SYSTEM VARCHAR(17),
  ALLOWED_AMT NUMBER(37,2), PAID_AMT NUMBER(30,2), BATCH_ID VARCHAR, LOAD_TS TIMESTAMP_NTZ, ORIG_PAID_AMT NUMBER(30,2)
) COMMENT = 'DEV stand-in for CORE.GD_CLAIMS';

DEFINE TABLE {{ quarantine }} (
  CLAIM_ID VARCHAR, LINE_NO NUMBER(1,0), MEMBER_ID VARCHAR, SERVICE_MONTH DATE, PAID_MONTH DATE,
  CATEGORY VARCHAR(12), SUBCATEGORY VARCHAR(10), PROVIDER_SYSTEM VARCHAR(17),
  ALLOWED_AMT NUMBER(37,2), PAID_AMT NUMBER(30,2), BATCH_ID VARCHAR, LOAD_TS TIMESTAMP_NTZ, ORIG_PAID_AMT NUMBER(30,2),
  QUARANTINED_TS TIMESTAMP_NTZ, REASON VARCHAR
) COMMENT = 'DEV stand-in for CORE.GD_QUARANTINE';
{% endif %}

DEFINE PROCEDURE {{ sch }}.LOAD_INBOX_BATCH(P_BATCH_ID VARCHAR)
RETURNS VARCHAR
LANGUAGE SQL
COMMENT = 'Load one inbox batch into claims; lines already loaded go to quarantine'
EXECUTE AS OWNER
AS
$$
DECLARE
  n_loaded INTEGER DEFAULT 0;
  n_rejected INTEGER DEFAULT 0;
BEGIN
  -- A claim line (claim_id + line_no) that is already in claims, or repeated within the batch,
  -- is a resubmission: quarantine it instead of paying it twice.
  CREATE OR REPLACE TEMPORARY TABLE batch_lines AS
    SELECT i.*,
           (EXISTS (SELECT 1 FROM {{ claims }} c WHERE c.claim_id = i.claim_id AND c.line_no = i.line_no)
            OR ROW_NUMBER() OVER (PARTITION BY i.claim_id, i.line_no ORDER BY i.load_ts) > 1) AS is_duplicate
    FROM {{ sch }}.CLAIMS_INBOX i WHERE i.batch_id = :P_BATCH_ID;

  INSERT INTO {{ quarantine }}
    SELECT claim_id, line_no, member_id, service_month, paid_month, category, subcategory, provider_system,
           allowed_amt, paid_amt, batch_id, load_ts, paid_amt,
           CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, 'Rejected at intake: duplicate claim line already loaded'
    FROM batch_lines WHERE is_duplicate;
  n_rejected := SQLROWCOUNT;

  INSERT INTO {{ claims }}
    SELECT claim_id, line_no, member_id, service_month, paid_month, category, subcategory, provider_system,
           allowed_amt, paid_amt, batch_id, load_ts, paid_amt
    FROM batch_lines WHERE NOT is_duplicate;
  n_loaded := SQLROWCOUNT;

  DELETE FROM {{ sch }}.CLAIMS_INBOX WHERE batch_id = :P_BATCH_ID;
  RETURN 'Batch ' || :P_BATCH_ID || ': loaded ' || :n_loaded || ', rejected ' || :n_rejected || ' duplicate lines';
END;
$$;
