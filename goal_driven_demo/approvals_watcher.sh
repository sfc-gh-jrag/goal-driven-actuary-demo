#!/usr/bin/env bash
# Approvals watcher: Slack replies in #demo-gd-chief-actuary wake GD_Demo_Chief_of_Staff.
#   ./approvals_watcher.sh start | stop | status | once | log
set -uo pipefail
cd "$(dirname "$0")"
S=.demo_state; mkdir -p "$S"; PIDF=$S/watcher.pid; LOG=$S/watcher.log
pid() { python3 -c "import json;print(json.load(open('$PIDF'))['pid'])" 2>/dev/null; }
running() { local p; p=$(pid); [[ -n "$p" ]] && kill -0 "$p" 2>/dev/null; }
case "${1:-status}" in
  start) if running; then echo "already running (pid $(pid))"; exit 0; fi
         nohup python3 ops/approvals_watcher.py >>"$LOG" 2>&1 &
         echo "{\"pid\": $!}" >"$PIDF"; sleep 3
         if running; then echo "started (pid $(pid)); log $PWD/$LOG"; else echo "failed to start"; tail -5 "$LOG"; exit 1; fi ;;
  stop)  if running; then kill "$(pid)"; echo "stopped"; else echo "not running"; fi; rm -f "$PIDF" ;;
  status) if running; then echo "running (pid $(pid))"; tail -3 "$LOG"; else echo "not running"; exit 1; fi ;;
  once)  python3 ops/approvals_watcher.py --once ;;
  log)   tail -f "$LOG" ;;
  *) sed -n 2,3p "$0"; exit 2 ;;
esac
