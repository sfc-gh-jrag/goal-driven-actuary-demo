-- Goal-Driven Actuary demo v1.1: Plan Operations system of record (Snowflake Postgres GD_OPS_PG).
-- Synthetic data. Bots can only RECOMMEND and ENABLE an ACCEPTED recommendation (via the MCP server);
-- the operational leader accepts or rejects in the ops app. Every change is audited.
CREATE SCHEMA IF NOT EXISTS ops;

CREATE TABLE IF NOT EXISTS ops.provider_contracts (
  contract_id      text PRIMARY KEY,
  provider_system  text NOT NULL,
  line_of_business text NOT NULL,
  service_line     text NOT NULL,
  rate_basis       text NOT NULL,
  rate_value       numeric(8,2) NOT NULL,
  escalator_pct    numeric(6,2) NOT NULL,
  effective_date   date NOT NULL,
  term_end_date    date NOT NULL,
  contract_status  text NOT NULL DEFAULT 'IN_FORCE'
);

CREATE TABLE IF NOT EXISTS ops.recommended_actions (
  action_id          text PRIMARY KEY,
  option_id          text NOT NULL,
  title              text NOT NULL,
  action_type        text NOT NULL,           -- SITE_OF_CARE_POLICY | PRIOR_AUTH_RULE | CONTRACT_AMENDMENT
  owner_role         text NOT NULL,           -- UM_DIRECTOR | NETWORK_VP
  provider_system    text,
  claim_category     text NOT NULL,
  claim_subcategory  text,
  hcpcs_scope        text,
  expected_mlr_pts   numeric(6,2) NOT NULL,
  landing_mlr_pct    numeric(6,2),
  annual_value_usd   numeric(14,0),
  reduction_pct      numeric(6,4) NOT NULL,
  evidence           text NOT NULL,
  memo_url           text,
  jira_key           text,
  endorsed_by        text NOT NULL,           -- Chief Actuary endorsement (actuarial sign-off)
  endorsed_at        timestamptz NOT NULL,
  status             text NOT NULL DEFAULT 'QUEUED',   -- QUEUED | ACCEPTED | REJECTED | ENABLED | WITHDRAWN
  decided_by         text,
  decided_at         timestamptz,
  decision_note      text,
  requested_effective_date date,
  created_by_agent   text NOT NULL,
  idempotency_key    text NOT NULL UNIQUE,
  created_at         timestamptz NOT NULL DEFAULT now(),
  updated_at         timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT ck_status CHECK (status IN ('QUEUED','ACCEPTED','REJECTED','ENABLED','WITHDRAWN'))
);

CREATE TABLE IF NOT EXISTS ops.um_policies (
  policy_id          text PRIMARY KEY,
  action_id          text NOT NULL REFERENCES ops.recommended_actions(action_id),
  option_id          text NOT NULL,
  policy_name        text NOT NULL,
  provider_system    text,
  claim_category     text NOT NULL,
  claim_subcategory  text,
  hcpcs_scope        text,
  reduction_pct      numeric(6,4) NOT NULL,
  effective_date     date NOT NULL,
  policy_status      text NOT NULL DEFAULT 'ACTIVE',  -- ACTIVE | RETIRED
  approved_by        text NOT NULL,                   -- the operational leader who accepted
  enabled_by_agent   text NOT NULL,
  enabled_at         timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS ops.audit_log (
  audit_id    bigserial PRIMARY KEY,
  event_ts    timestamptz NOT NULL DEFAULT now(),
  actor       text NOT NULL,
  actor_type  text NOT NULL,                  -- AGENT | HUMAN
  tool_name   text NOT NULL,
  action_id   text,
  detail      text
);

INSERT INTO ops.provider_contracts VALUES
 ('C-LKS-OP-2025','Lakeside Health','MEDICARE_ADVANTAGE','OUTPATIENT','PCT_OF_BILLED_CHARGES',62.00,9.50,'2025-01-01','2027-12-31','IN_FORCE'),
 ('C-RVW-OP-2025','Riverview Health','MEDICARE_ADVANTAGE','OUTPATIENT','PCT_OF_MEDICARE',118.00,3.00,'2025-01-01','2027-12-31','IN_FORCE'),
 ('C-STM-OP-2025','St. Mary Medical','MEDICARE_ADVANTAGE','OUTPATIENT','PCT_OF_MEDICARE',121.00,3.00,'2025-01-01','2027-12-31','IN_FORCE')
ON CONFLICT DO NOTHING;
