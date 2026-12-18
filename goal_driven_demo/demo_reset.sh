#!/usr/bin/env bash
# Goal-Driven Actuary demo v1.1: one-command reset to Day 0, then a PASS/FAIL verify.
#   ./demo_reset.sh            dry run: shows what would be reset or deleted, changes nothing
#   ./demo_reset.sh --yes      executes, then verifies (exit 1 on any FAIL)
#   ./demo_reset.sh --verify   verify only
# Scope: sim, Plan Ops + mirror, the three #demo-gd-* Slack channels, Jira COCD gd-demo run issues
# (COCD-8/COCD-9 protected), SnowBots demo-run tasks, run-created Drive memos, and v1.2: intake inbox,
# remediation log, open demo PR + fix branch, main intake code and DCM PROD back to tag demo-baseline.
set -uo pipefail
cd "$(dirname "$0")"
case "${1:-}" in
  --yes) exec python3 ops/demo_ops.py reset --yes ;;
  --verify) exec python3 ops/demo_ops.py verify ;;
  ""|--dry-run) exec python3 ops/demo_ops.py reset ;;
  *) sed -n 2,7p "$0"; exit 2 ;;
esac
