#!/usr/bin/env bash
# Chief of Staff v1.1 ops path. The token is read from connections.toml into an owner-only temp file and deleted on exit.
#   cos_ops.sh recommend <OPT-n> <decision_ts>   -> create_recommended_action (prints action JSON)
#   cos_ops.sh status <action_id>                -> get_action_status
#   cos_ops.sh activate <action_id>              -> activate_policy (refused unless ACCEPTED)
#   cos_ops.sh reset                             -> POST /api/demo/reset (pair with GD_SIM_RESET)
set -euo pipefail
cd "$(dirname "$0")/../.."
BASE=https://fhb4ovyg-sfsenorthamerica-hcls-demo.snowflakecomputing.app
umask 077; T=$(mktemp); trap 'rm -f "$T"' EXIT
python3 - "$T" <<'EOF'
import sys,tomllib,os
c=tomllib.load(open(os.path.expanduser('~/.snowflake/connections.toml'),'rb'))['hcls_demo']
open(sys.argv[1],'w').write(c['token'])
EOF
mcp() { SF_TOKEN_FILE="$T" BASE="$BASE" node ops_v11/tests/mcp_call.js "$1" "$2"; }
case "$1" in
  recommend)
    OPT="$2"; DTS="$3"
    ROW=$(snow sql -c hcls_demo --format json -q "SELECT * FROM GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS WHERE option_id='$OPT'")
    ARGS=$(python3 -c '
import json,sys; o=json.loads(sys.argv[1])[0]; opt=sys.argv[2]; dts=sys.argv[3]
print(json.dumps({k:v for k,v in {"option_id":opt,"title":o["NAME"],
 "action_type":"SITE_OF_CARE_POLICY" if opt=="OPT-1" else "CONTRACT_AMENDMENT","owner_role":"UM_DIRECTOR",
 "provider_system":o.get("SLICE_PROVIDER"),"claim_category":o.get("SLICE_CATEGORY"),"claim_subcategory":o.get("SLICE_SUBCATEGORY"),
 "expected_mlr_pts":abs(float(o["MLR_IMPACT_PTS"])),"landing_mlr_pct":float(o["LANDING_MLR_FORWARD"]),
 "annual_value_usd":o["ANNUAL_SAVINGS_USD"],"reduction_pct":float(o["REDUCTION_PCT"]),
 "evidence":"Forward MLR "+str(o["BASIS_MLR_FORWARD"])+"% vs 86-87% band; "+opt+" lands "+str(o["LANDING_MLR_FORWARD"])+"%, above the 85% floor.",
 "endorsed_by":"Chief Actuary","agent":"GD Ops bot","idempotency_key":"approve-"+opt+"-"+dts,"requested_effective_date":"2027-02-01"}.items() if v is not None}))' "$ROW" "$OPT" "$DTS")
    mcp create_recommended_action "$ARGS" ;;
  status)   mcp get_action_status "{\"action_id\":\"$2\"}" ;;
  activate) mcp activate_policy "{\"action_id\":\"$2\",\"agent\":\"GD Ops bot\",\"effective_date\":\"2027-02-01\"}" ;;
  reset)    curl -s -m 60 -X POST -H "Authorization: Snowflake Token=\"$(cat "$T")\"" "$BASE/api/demo/reset" ;;
  *) echo "usage: $0 recommend|status|activate|reset ..." >&2; exit 2 ;;
esac
