#!/usr/bin/env bash
# One overnight E2E run of the exec story: agent in test mode for the run, normal mode after. Usage: bash night_run.sh <label>
set -u
cd "$(dirname "$0")/../.." || exit 2
L=${1:-run}
bash console_agent.sh stop >/dev/null
GD_APPROVER=U06SVUSNE72,U0CPNRN8NE7 GD_TEST_NOTE="(E2E test run: this reply was posted by the Slack app on the Chief Actuary's behalf; treat it as the Chief Actuary's.)" bash console_agent.sh start >/dev/null
sleep 8
umask 077
python3 -c "import tomllib,os;print(tomllib.load(open(os.path.expanduser('~/.snowflake/connections.toml'),'rb'))['hcls_demo']['token'])" > /tmp/gd_e2e.pat
BASE=https://pwkzb2fz6qsoe-apps.sfsenorthamerica-hcls-demo.us-west-2.aws.snowflake.app SF_TOKEN_FILE=/tmp/gd_e2e.pat \
  python3 -u console/tests/e2e_exec_story.py --i-have-approval > "console/tests/evidence/night_$L.log" 2>&1
rc=$?
rm -f /tmp/gd_e2e.pat
cp -f console/tests/evidence/e2e_exec_report.md "console/tests/evidence/night_$L.md" 2>/dev/null
{ echo; echo "## Per-step timings (from the console, slowest first)"; echo; echo '```'; python3 ops/demo_ops.py timings 2>&1; echo '```'; echo; echo "## Bot turn time"; echo; python3 console/tests/bot_turn_times.py 2>&1; echo; echo "## Duplicate briefs and turns after the story closed"; echo; echo '```'; python3 console/tests/dup_briefs.py 2>&1; echo '```'; } >> "console/tests/evidence/night_$L.md"
bash console_agent.sh stop >/dev/null; bash console_agent.sh start >/dev/null
echo "rc=$rc"; grep -v "connection lost" "console/tests/evidence/night_$L.log" | grep -E "FAIL|ALL PASS" | head -5; tail -2 "console/tests/evidence/night_$L.log"
