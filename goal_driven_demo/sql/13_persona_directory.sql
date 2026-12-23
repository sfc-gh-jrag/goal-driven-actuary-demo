-- Goal-Driven Actuary :: 13 persona directory (Scene 0, 2026-12-23).
-- Who holds which decision rights, and the Slack channel where each persona validates a goal or approves an action.
-- The Chief of Staff bot infers a goal's owner from the meeting transcript and resolves the channel here
-- (demo_ops.py personas / propose-goal). Reference data: demo reset never changes it. Jeevan plays every persona (U06SVUSNE72).
USE ROLE ACCOUNTADMIN; USE WAREHOUSE GOAL_DRIVEN_DEMO_WH; USE SCHEMA GOAL_DRIVEN_DEMO.CORE;

CREATE OR REPLACE TABLE GOAL_DRIVEN_DEMO.CORE.GD_PERSONA_DIRECTORY (
  ROLE STRING NOT NULL, PERSON_NAME STRING,
  DECISION_RIGHTS ARRAY COMMENT 'Decisions and goals this persona owns or approves',
  SLACK_CHANNEL_ID STRING, SLACK_CHANNEL_NAME STRING, SLACK_USER_ID STRING COMMENT 'Who replies approve in the channel'
) COMMENT = 'Goal-Driven Actuary demo: persona -> decision rights -> approval channel. A persona with no channel approves outside Slack.';

INSERT INTO GOAL_DRIVEN_DEMO.CORE.GD_PERSONA_DIRECTORY
SELECT $1, $2, SPLIT($3, '|'), $4, $5, $6 FROM VALUES
  ('Chief Actuary', 'Elena Brooks', 'MLR targets and pricing options|reserves|MA bid assumptions', 'C0CUPHCPC0H', '#demo-gd-chief-actuary', 'U06SVUSNE72'),
  ('Data Steward', NULL, 'claims data cleanup|data quality approvals', 'C0D02285QHW', '#demo-gd-data-steward', 'U06SVUSNE72'),
  ('Code owner', NULL, 'code review/release|intake code changes', 'C0D02284X7A', '#demo-gd-code-owner', 'U06SVUSNE72'),
  ('Chief of Staff', 'Chief of Staff Bot', 'goal coordination|plan and progress updates (not a goal approver)', 'C0CURBWSFQC', '#demo-gd-chief-of-staff', NULL),
  ('UM Director', NULL, 'UM policy (approves in the Plan Operations app, not in Slack)', NULL, NULL, 'U06SVUSNE72');

GRANT SELECT ON TABLE GOAL_DRIVEN_DEMO.CORE.GD_PERSONA_DIRECTORY TO ROLE PUBLIC;
