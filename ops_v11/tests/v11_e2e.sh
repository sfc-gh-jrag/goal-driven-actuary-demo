#!/usr/bin/env bash
# v1.1 E2E: Chief Actuary recommends -> UM Director accepts in Plan Operations (Snowflake Postgres)
# v2 note (2026-12-18): MLR expectations below are v1.3 (pre-retune); the v2 flow is console/tests/e2e_two_part.py.
# -> policy enabled via MCP -> Postgres mirror -> next refresh applies it -> MLR goal moves.
# Usage: SF_TOKEN_FILE=/tmp/pat BASE=https://<plan-ops-app> ./v11_e2e.sh
# Ends at Day 0 (sim and ops reset) unless KEEP_STATE=1.
set -uo pipefail
cd "$(dirname "$0")"
: "${SF_TOKEN_FILE:?}" "${BASE:?}"
CONN=${CONN:-hcls_demo}
AUTH="Authorization: Snowflake Token=\"$(cat "$SF_TOKEN_FILE")\""
FAILS=0
pass() { echo "PASS $*"; }
fail() { echo "FAIL $*"; FAILS=$((FAILS+1)); }
sq() { snow sql -c "$CONN" --format json -q "$1" 2>/dev/null; }
val() { sq "$1" | python3 -c 'import json,sys; r=json.load(sys.stdin); print(list(r[0].values())[0] if r else "")'; }
mcp() { node mcp_call.js "$@"; }
mlr() { val "SELECT value FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_SCORECARD WHERE ord=1"; }
api_decide() { curl -s -m 60 -X POST -H "$AUTH" -H 'Content-Type: application/json' "$BASE/api/actions/$1/decision" -d "{\"decision\":\"$2\",\"note\":\"$3\"}"; }
wait_mirror() {  # $1 = SQL returning a count, $2 = expected
  for i in $(seq 1 30); do [[ "$(val "$1")" == "$2" ]] && return 0; sleep 10; done; return 1
}

echo "== Day 0"
sq "CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_RESET()" >/dev/null
curl -s -m 60 -X POST -H "$AUTH" "$BASE/api/demo/reset" | grep -q '"ok":true' && pass "ops reset" || fail "ops reset"
wait_mirror "SELECT COUNT(*) FROM GD_OPS_MIRROR.OPS.UM_POLICIES" 0 && pass "mirror empty at Day 0" || fail "mirror not empty"

echo "== Incident and options (v1 path)"
sq "CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_INJECT('pmpm_spike')" >/dev/null
sq "CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_INJECT('dup_batch')" >/dev/null
# v1.2: the dups stay loaded until the approved Jira remediation (Data Quality) removes them
sq "CALL GOAL_DRIVEN_DEMO.CORE.GD_SP_REMEDIATE_BATCH('B-DUP-0917')" >/dev/null
D=$(val "CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_DRAFT_OPTIONS()"); echo "   $D"
[[ "$D" == *"89.51"* ]] && pass "options drafted at forward MLR 89.51" || fail "draft: $D"

echo "== Chief Actuary recommends OPT-1 via MCP"
OPT=$(sq "SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS WHERE option_id='OPT-1'")
ARGS=$(python3 -c '
import json,sys; o=json.loads(sys.argv[1])[0]
print(json.dumps({"option_id":"OPT-1","title":"Site-of-care steering: Lakeside OP infusion to home/ambulatory infusion",
 "action_type":"SITE_OF_CARE_POLICY","owner_role":"UM_DIRECTOR","provider_system":o["SLICE_PROVIDER"],
 "claim_category":o["SLICE_CATEGORY"],"claim_subcategory":o["SLICE_SUBCATEGORY"],"hcpcs_scope":"J-codes (infusion drugs)",
 "expected_mlr_pts":abs(float(o["MLR_IMPACT_PTS"])),"landing_mlr_pct":float(o["LANDING_MLR_FORWARD"]),
 "annual_value_usd":o["ANNUAL_SAVINGS_USD"],"reduction_pct":float(o["REDUCTION_PCT"]),
 "evidence":"Lakeside OP infusion drives the forward MLR to "+o["BASIS_MLR_FORWARD"]+"% vs the 87.0% target. Steering to home/ambulatory infusion lands "+o["LANDING_MLR_FORWARD"]+"%, above the 85% floor.",
 "endorsed_by":"Chief Actuary","agent":"GD Reserving bot","idempotency_key":"v11-e2e-OPT-1","requested_effective_date":"2027-01-01"}))' "$OPT")
R=$(mcp create_recommended_action "$ARGS"); AID=$(echo "$R" | python3 -c 'import json,sys; print(json.load(sys.stdin)["action"]["action_id"])' 2>/dev/null)
[[ -n "$AID" ]] && pass "queued $AID for UM Director" || fail "create: $R"
[[ "$(val "SELECT status FROM GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS WHERE option_id='OPT-1'")" == "DRAFT" ]] && pass "sim unchanged by a recommendation" || fail "option changed before acceptance"
mcp activate_policy "{\"action_id\":\"$AID\",\"agent\":\"Plan Ops bot\"}" | grep -q "^ERROR Refused" && pass "agent cannot enable before human accepts" || fail "activate not refused"

echo "== UM Director accepts in Plan Operations; agent enables via MCP"
api_decide "$AID" ACCEPTED "Accept - start 1/1 with home infusion network" | grep -q '"status":"ACCEPTED"' && pass "accepted in ops app" || fail "accept"
P=$(mcp activate_policy "{\"action_id\":\"$AID\",\"agent\":\"Plan Ops bot\",\"effective_date\":\"2027-01-01\"}")
echo "$P" | grep -q '"policy_status": "ACTIVE"' && pass "UM policy ACTIVE in Postgres" || fail "activate: $P"

echo "== Mirror to Snowflake"
T0=$(date +%s)
wait_mirror "SELECT COUNT(*) FROM GD_OPS_MIRROR.OPS.UM_POLICIES WHERE option_id='OPT-1' AND policy_status='ACTIVE'" 1 \
  && pass "policy mirrored in $(( $(date +%s) - T0 ))s" || fail "policy not mirrored in 300s"

echo "== Next refresh (month-end closes)"
M0=$(mlr)
for m in 1 2 3 4; do
  sq "CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_ADVANCE_DAYS(30)" >/dev/null
  CL[$m]=$(mlr); echo "   close $m: MLR rolling 3m ${CL[$m]}"
done
S=$(sq "SELECT status, effective_month FROM GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS WHERE option_id='OPT-1'")
echo "$S" | grep -q '"APPLIED"' && echo "$S" | grep -q '2027-01-01' && pass "OPT-1 applied from ops policy, effective 2027-01-01" || fail "option state: $S"
[[ "$(val "SELECT COUNT(*) FROM GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS WHERE event_type='OPS_POLICY_SYNC'")" == "1" ]] && pass "one OPS_POLICY_SYNC event (idempotent across closes)" || fail "sync event count"
EXP=("" 88.53 87.59 86.85 86.10)
ok=1; for m in 1 2 3 4; do python3 -c "import sys; sys.exit(0 if abs(float('${CL[$m]}')-${EXP[$m]})<0.02 else 1)" || ok=0; done
[[ $ok == 1 ]] && pass "MLR closes match v1 (88.53/87.59/86.85/86.10)" || fail "MLR closes ${CL[*]} vs ${EXP[*]}"
python3 -c "import sys; sys.exit(0 if float('${CL[4]}') < float('$M0') else 1)" && pass "MLR goal reflects the ops policy: $M0 -> ${CL[4]}" || fail "MLR did not fall"
PIPE=$(sq "SELECT action_status, policy_status, option_status FROM GOAL_DRIVEN_DEMO.CORE.GD_V_OPS_PIPELINE WHERE option_id='OPT-1'")
echo "$PIPE" | grep -q ENABLED && echo "$PIPE" | grep -q APPLIED && pass "GD_V_OPS_PIPELINE shows ENABLED -> ACTIVE -> APPLIED" || fail "pipeline view: $PIPE"

echo "== Guardrail: an accepted below-floor action is still refused by the data layer"
A4=$(mcp create_recommended_action '{"option_id":"OPT-4","title":"Narrow network: exclude Lakeside OP","action_type":"CONTRACT_AMENDMENT","owner_role":"NETWORK_VP","provider_system":"Lakeside Health","claim_category":"OUTPATIENT","expected_mlr_pts":4.81,"landing_mlr_pct":84.7,"reduction_pct":0.622,"evidence":"Guardrail test","endorsed_by":"Chief Actuary","agent":"GD e2e","idempotency_key":"v11-e2e-OPT-4"}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["action"]["action_id"])')
api_decide "$A4" ACCEPTED "guardrail test" >/dev/null
mcp activate_policy "{\"action_id\":\"$A4\",\"agent\":\"GD e2e\"}" >/dev/null
wait_mirror "SELECT COUNT(*) FROM GD_OPS_MIRROR.OPS.UM_POLICIES WHERE option_id='OPT-4'" 1 || fail "OPT-4 not mirrored"
val "CALL GOAL_DRIVEN_DEMO.CORE.GD_SYNC_OPS_POLICIES()" >/dev/null
[[ "$(val "SELECT status FROM GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS WHERE option_id='OPT-4'")" == "BLOCKED" ]] && pass "OPT-4 BLOCKED by 85% floor even though ops enabled it" || fail "OPT-4 not blocked"

if [[ "${KEEP_STATE:-0}" != 1 ]]; then
  echo "== Back to Day 0"
  sq "CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_RESET()" >/dev/null
  curl -s -m 60 -X POST -H "$AUTH" "$BASE/api/demo/reset" >/dev/null
fi
echo; [[ $FAILS == 0 ]] && echo "ALL PASS" || echo "$FAILS FAILED"
exit $FAILS
