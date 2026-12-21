#!/bin/bash
# Starts the demo's laptop agent (it runs the Slack approvals watcher itself, only during a demo session).
# Run at login by ~/Library/LaunchAgents/com.jrag.gd-demo-agent.plist. Mode: .demo_state/agent.env (test or live approvers).
cd "$(dirname "$0")/.." || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:/usr/bin:/bin"
[ -f .demo_state/agent.env ] && set -a && . .demo_state/agent.env && set +a
exec /usr/local/bin/python3 ops/demo_ops.py console-agent >> .demo_state/console_agent.log 2>&1
