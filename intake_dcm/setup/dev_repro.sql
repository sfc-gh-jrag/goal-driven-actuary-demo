-- DEV reproduction: clean claims in the sandbox, then the duplicate 837 file arrives via intake.
USE ROLE ACCOUNTADMIN;
TRUNCATE TABLE GOAL_DRIVEN_DEMO.INTAKE_DEV.GD_CLAIMS_SANDBOX;
TRUNCATE TABLE GOAL_DRIVEN_DEMO.INTAKE_DEV.GD_QUARANTINE_SANDBOX;
TRUNCATE TABLE GOAL_DRIVEN_DEMO.INTAKE_DEV.CLAIMS_INBOX;
INSERT INTO GOAL_DRIVEN_DEMO.INTAKE_DEV.GD_CLAIMS_SANDBOX
  SELECT *, paid_amt FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_CLAIMS;
INSERT INTO GOAL_DRIVEN_DEMO.INTAKE_DEV.CLAIMS_INBOX
  SELECT claim_id, line_no, member_id, service_month, paid_month, category, subcategory, provider_system,
         allowed_amt, paid_amt, batch_id, load_ts
  FROM GOAL_DRIVEN_DEMO.CORE.GD_SEED_CLAIMS_INCIDENT WHERE kind = 'DUP';
USE ROLE GD_DCM_DEV;
CALL GOAL_DRIVEN_DEMO.INTAKE_DEV.LOAD_INBOX_BATCH('B-DUP-0917');

-- The resent file must be fully rejected and must not create duplicate claim lines.
SELECT
  (SELECT COUNT(*) FROM GOAL_DRIVEN_DEMO.INTAKE_DEV.GD_CLAIMS_SANDBOX WHERE batch_id = 'B-DUP-0917') AS loaded_duplicate_rows,
  (SELECT COUNT(*) FROM GOAL_DRIVEN_DEMO.INTAKE_DEV.GD_QUARANTINE_SANDBOX WHERE batch_id = 'B-DUP-0917' AND reason LIKE 'Rejected at intake:%') AS quarantined_duplicate_rows,
  (SELECT COUNT(*) - COUNT(DISTINCT line_key) FROM GOAL_DRIVEN_DEMO.INTAKE_DEV.V_CLAIM_LINE_KEYS) AS duplicate_line_keys;
