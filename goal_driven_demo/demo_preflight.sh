#!/usr/bin/env bash
# Goal-Driven Actuary demo v1.1 preflight: run right before presenting. Exit 1 on any FAIL.
# Checks the hcls_demo connection, warehouse, Plan Ops app + MCP, mirror lag, gd-* bots and heartbeat,
# approvals watcher, Slack and Jira auth, then the full Day-0 verify.
set -uo pipefail
cd "$(dirname "$0")"
exec python3 ops/demo_ops.py preflight
