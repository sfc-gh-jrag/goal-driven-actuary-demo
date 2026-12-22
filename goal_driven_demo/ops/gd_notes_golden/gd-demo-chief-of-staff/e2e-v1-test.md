---
name: e2e-v1-test
description: State of the in-flight v1 goal-led E2E test (2026-12-17); read on any heartbeat or watcher wake
updated: 2026-12-17T19:41:55.532Z
---

# v1 E2E test in flight (task 'v1 full goal-led E2E test of the actuary demo (no Zoom)')
- Step1 PASS: Day0 on_track x5 #39.
- Step2: injected pmpm_spike + dup_batch, done at epoch 1797528231 (fingerprint breach|breach|at_risk|on_track|breach#42, matches RUNBOOK). Heartbeat next run 1797528300. On wake: record wake epoch, latency = wake - 1797528231.
- Then steps 3-8 per the task: delegate DQ/Trend/FinOps/Reserving; [Decision] in C0CUPHCPC0H + Gmail draft; ask Jeevan in C0CQCTTGLT0 (user explicitly requested this for the test) to reply approve; watcher applies; Fix-it Jira+before/after; send Gmail; ADVANCE x4; Act 3 OPT-4 refuse + 85.5% warning; reset; RUNBOOK update; report table.
- Jeevan reply 'approve' (no OPT-n) = approve the recommended option.
- RETEST IN FLIGHT (2026-12-17 ~14:40 ET): baseline heartbeat on Day 0 #71, then pmpm_spike + dup_batch injected INJECT_DONE_EPOCH=1797536482 (19:41:22Z; baseline run 19:40:51Z on #71; now breach|breach|at_risk|on_track|breach#74). Expected wake ~19:45:51Z; latency = wake - 1797536482. If there is no wake by 19:51Z, step 2 FAILs again: check app-server.log. The next heartbeat wake should arrive unaided. On wake: record latency, DRAFT_OPTIONS, Gmail draft + [Decision] (v1 path), and ask Jeevan in C0CQCTTGLT0. On approve, verify the watcher pass does apply + Jira + CFO email + [CoS] Applied with no hand step, then GD_SIM_RESET. 85.5% threshold is DONE.
- RETEST (after reset): confirm a heartbeat run on Day 0, inject, measure the wake latency, and draft a [Decision] with a Gmail draft. On approve, verify with NO hand step that the watcher pass applied the option, commented on COCD-9, sent the CFO brief (internal), trashed the draft, and posted one [CoS] Applied reply with the ids. Then reset again.
