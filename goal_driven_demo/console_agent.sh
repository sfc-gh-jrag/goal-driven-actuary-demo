#!/usr/bin/env bash
# v2 presenter console agent: runs the console commands that need the laptop (pickup, PR merge, reset) and keeps its links current.
#   ./console_agent.sh start | stop | status | once | log
set -uo pipefail
cd "$(dirname "$0")"
S=.demo_state; mkdir -p "$S"; PIDF=$S/console_agent.pid; LOG=$S/console_agent.log
pid() { python3 -c "import json;print(json.load(open('$PIDF'))['pid'])" 2>/dev/null; }
running() { local p; p=$(pid); [[ -n "$p" ]] && kill -0 "$p" 2>/dev/null; }
case "${1:-status}" in
  start) if running; then echo "already running (pid $(pid))"; exit 0; fi
         if pgrep -f "demo_ops.py console-agent" >/dev/null; then echo "another console agent is running (pids $(pgrep -f 'demo_ops.py console-agent' | tr '\n' ' ')): run stop first"; exit 1; fi
         nohup python3 ops/demo_ops.py console-agent >>"$LOG" 2>&1 &
         echo "{\"pid\": $!}" >"$PIDF"; sleep 3
         if running; then echo "started (pid $(pid)); log $PWD/$LOG"; else echo "failed to start"; tail -5 "$LOG"; exit 1; fi ;;
  stop)  # every agent and its watcher, not only the pid file's: a survivor would double-wake the bots (2026-12-21)
         pkill -f "demo_ops.py console-agent"; pkill -f "ops/approvals_watcher.py"; sleep 3
         pkill -9 -f "demo_ops.py console-agent"; pkill -9 -f "ops/approvals_watcher.py"
         if pgrep -f "demo_ops.py console-agent|ops/approvals_watcher.py" >/dev/null; then echo "could not stop all"; exit 1; fi
         echo "stopped"; rm -f "$PIDF" ;;
  status) if running; then echo "running (pid $(pid))"; tail -3 "$LOG"; else echo "not running"; exit 1; fi ;;
  once)  python3 ops/demo_ops.py console-agent --once ;;
  log)   tail -f "$LOG" ;;
  *) sed -n 2,3p "$0"; exit 2 ;;
esac
