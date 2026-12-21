"""Two-part E2E through the deployed presenter console (Playwright + PAT header).

  SF_TOKEN_FILE=/tmp/pat BASE=https://<console> python3 e2e_two_part.py

Presses every console button in order and plays the humans: replies in Slack as the Slack app (the approvals
watcher must run with GD_APPROVER=<app user> and a GD_TEST_NOTE) and accepts OPT-1 in Plan Operations
(POST /api/actions/<id>/decision, the same call the UM Director's Accept button makes). Writes
tests/evidence/e2e_report.md plus a screenshot after every step. Ends at the epilogue (does not reset).
"""
import json, os, sys, time
from datetime import datetime, timezone
from playwright.sync_api import sync_playwright

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "ops"))
import demo_ops as d  # noqa: E402

# Live run: needs Snowy's go-ahead (cleared with Jeevan), and never runs while a reset is running.
if "--i-have-approval" not in sys.argv:
    raise SystemExit("refused: a live E2E run needs Snowy's go-ahead first; rerun with --i-have-approval once cleared")

B = os.environ["BASE"].rstrip("/")
T = open(os.environ["SF_TOKEN_FILE"]).read().strip()
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evidence")
os.makedirs(OUT, exist_ok=True)
T0 = time.time()
rows, fails = [], 0


class StopRun(Exception):
    pass


def now():
    return f"{int(time.time() - T0) // 60:02d}:{int(time.time() - T0) % 60:02d}"


def rec(step, ok, detail, final=False):
    global fails
    rows.append((now(), step, "PASS" if ok else "FAIL", detail))
    fails += not ok
    print(rows[-1], flush=True)
    if not ok and not final and "--keep-going" not in sys.argv:
        raise StopRun(step)


def st(pg):
    return pg.evaluate("fetch('/api/state',{cache:'no-store'}).then(r=>r.json())")


def wait(pg, label, cond, timeout, every=10):
    t = time.time()
    while time.time() - t < timeout:
        s = st(pg)
        try:
            if cond(s):
                return s, int(time.time() - t)
        except Exception:
            pass
        time.sleep(every)
    return st(pg), None


def stepdone(s, part, key):
    return next(x for x in s["parts"][part]["steps"] if x["key"] == key)["state"] == "done"


def press(pg, cmd, shot):
    btn = pg.locator(f".act[data-cmd={cmd}]")
    btn.wait_for(state="visible")
    t = time.time()
    while not btn.is_enabled() and time.time() - t < 60:
        time.sleep(3)
    ok = btn.is_enabled()
    if ok:
        if cmd == "reset":
            pg.once("dialog", lambda dlg: dlg.accept())
        btn.click()
    pg.screenshot(path=f"{OUT}/{shot}.png")
    return ok


def mlr(s):
    g = s["scorecard"][0]
    return f"MLR {g['VALUE']:.2f}% {g['STATUS']}"


def reply_all(prefix, text, done, must=None, timeout=300):
    t0 = time.time()
    while True:
        n = _reply_once(prefix, text, done, must)
        if n or time.time() - t0 > timeout:
            return n
        time.sleep(15)


def _reply_once(prefix, text, done, must=None):
    """Reply as the Slack app in every new thread of #demo-gd-chief-actuary whose parent starts with prefix."""
    n = 0
    for m in [dict(x, _ch=c) for c in d.APPROVAL_CHS for x in d.since_marker(c)]:
        if m.get("text", "").startswith(prefix) or (prefix in m.get("text", "")[:40]):
            words = must if isinstance(must, (list, tuple)) else ([must] if must else [])
            if m["ts"] in done or (words and not any(w in m.get("text", "").lower() for w in words)):
                continue
            r = d.slack("chat.postMessage", channel=m["_ch"], thread_ts=m["ts"], text=text)
            done.add(m["ts"]); n += r.get("ok", False)
            break  # one approval per gate: the newest matching [Decision] only
    return n


stopped = False
try:
    with sync_playwright() as p:
        br = p.chromium.launch()
        ctx = br.new_context(viewport={"width": 1440, "height": 900}, extra_http_headers={"Authorization": f'Snowflake Token="{T}"'})
        pg = ctx.new_page()
        pg.goto(B + "/"); pg.wait_for_selector(".g", state="attached", timeout=180000)
        rec("console loads (deployed SAR)", True, B)
        s = st(pg)
        rec("laptop agent live", s["agent"]["alive"], f"heartbeat {s['agent']['age_s']}s")
        done = set()

        # Reset through the console
        if "--no-reset" not in sys.argv:
            rec("press Reset to Day 0", press(pg, "reset", "00_reset"), "")
            s, t = wait(pg, "reset", lambda s: not any(c["CMD"] == "reset" and c["STATUS"] in ("PENDING", "RUNNING") for c in s["commands"])
                        and s["sim"]["CURRENT_SIM_DATE"] == "2027-01-05", 1800, 15)
            res = next((c for c in s["commands"] if c["CMD"] == "reset"), {})
            rec("reset done, Day 0", t is not None and "ALL PASS" in (res.get("RESULT") or ""), f"{t}s, {res.get('RESULT', '')[-120:]}; {mlr(s)}")
        _LOCK = d.run_lock("E2E test e2e_two_part.py")  # after the console reset, which takes the same lock itself
        done |= {m["ts"] for c in d.APPROVAL_CHS for m in d.since_marker(c)}

        # Scene 0
        rec("press 1 Hand to Chief of Staff", press(pg, "play_meeting", "01_meeting"), "")
        s, t = wait(pg, "proposals", lambda s: bool(s["facts"].get("slack_proposals")), 900)
        rec("CoS posts [Kickoff] + 1 [Goal proposal]", t is not None, f"{t}s; kickoff {bool(s['facts'].get('slack_kickoff'))}")
        time.sleep(20)
        n = reply_all(d.PROPOSAL_TAG, "approve", done)
        s, t = wait(pg, "goals", lambda s: s["parts"]["s0"]["met"], 900)
        rec("Chief Actuary approves in Slack: 1 goal live", t is not None and n == 1, f"{n} approvals, {t}s; goals_live {s['facts'].get('goals_live', {}).get('value')}")
        pg.screenshot(path=f"{OUT}/02_goals_live.png")

        # Part 1
        rec("press 2 vendor resends September file", press(pg, "feed_resend", "03_resend"), "")
        s, t = wait(pg, "breach", lambda s: stepdone(s, "p1", "breach") and s["scorecard"][0]["STATUS"] == "breach", 300, 5)
        rec("MLR breaches the band from the DQ issue alone", t is not None, mlr(s))
        pg.screenshot(path=f"{OUT}/04_breach.png")
        s, t = wait(pg, "jira", lambda s: stepdone(s, "p1", "jira") and bool(s["facts"].get("slack_dq_decision")), 1500)
        rec("Data Quality opens Jira + [Decision]", t is not None, f"{t}s; {s['facts'].get('jira', {}).get('value')}")
        time.sleep(15)
        reply_all("[Decision]", "approve", done, must=d.DECISION_KINDS["cleanup"])
        s, t = wait(pg, "remediated", lambda s: stepdone(s, "p1", "remediated"), 1200)
        rec("approved remediation: back in band", t is not None and s["mlr_in_band"], f"{t}s; {mlr(s)}")
        s, t = wait(pg, "pr", lambda s: s["gates"]["merge_pr"], 1500)
        rec("Fix-it PR opened, linked to Jira", t is not None, f"{t}s; {s['facts'].get('pr', {}).get('url')}")
        rec("press 2b Approve + merge PR", press(pg, "merge_pr", "05_merge"), "")
        s, t = wait(pg, "merged", lambda s: s["parts"]["p1"]["met"], 1500, 15)
        rec("PR merged + gated deploy: Part 1 goal met", t is not None, f"{t}s; deploy {s['facts'].get('deploy_run', {}).get('value')}")
        pg.screenshot(path=f"{OUT}/06_part1_met.png")

        # Part 2
        rec("press 3 Run February close", press(pg, "feb_close", "07_feb"), "")
        s, t = wait(pg, "trend", lambda s: stepdone(s, "p2", "trend") and s["scorecard"][0]["REASON"].endswith("2027-01-01"), 600, 5)
        sc = {g["ORD"]: g for g in s["scorecard"]}
        rec("February close: real OP trend on clean data", t is not None and sc[1]["STATUS"] == "breach", f"{mlr(s)}")
        s, t = wait(pg, "options", lambda s: bool(s["facts"].get("slack_options_decision")) and len(s["options"]) == 4, 1800)
        o = {x["OPTION_ID"]: x for x in s["options"]}
        rec("bots price options; OPT-4 floor-blocked", t is not None and o.get("OPT-4", {}).get("BELOW_FLOOR_FLAG") is True,
            f"{t}s; OPT-1 lands {o.get('OPT-1', {}).get('LANDING_MLR_FORWARD')}, OPT-4 {o.get('OPT-4', {}).get('LANDING_MLR_FORWARD')}")
        time.sleep(15)
        reply_all("[Decision]", "approve OPT-1", done, must=d.DECISION_KINDS["options"])
        s, t = wait(pg, "actuarial", lambda s: stepdone(s, "p2", "actuarial"), 1200)
        rec("ACTUARIAL approves OPT-1: filed in Plan Ops via MCP", t is not None, f"{t}s; action {s['facts'].get('ops_action_status', {}).get('value')}")
        _, acts = d.app("GET", "/api/actions")
        a = next((x for x in (acts or []) if x.get("option_id") == "OPT-1"), None) or {"action_id": "none"}
        c, r = d.app("POST", f"/api/actions/{a['action_id']}/decision", {"decision": "ACCEPTED", "note": "UM Director: accept, home infusion network from 2/1"})
        rec("UM Director accepts in Plan Operations", c == 200, f"{a['action_id']} HTTP {c}")
        s, t = wait(pg, "policy", lambda s: stepdone(s, "p2", "policy") and any(x.get("POLICY_STATUS") == "ACTIVE" for x in s["pipeline"]), 1200)  # UM app first, then the ~1 min mirror
        rec("agent activate_policy; mirror shows ACTIVE", t is not None and any(x.get("POLICY_STATUS") == "ACTIVE" for x in s["pipeline"]),
            f"{t}s; pipeline {[(x['OPTION_ID'], x['ACTION_STATUS'], x['POLICY_STATUS']) for x in s['pipeline']]}")
        s, t = wait(pg, "monitoring", lambda s: s["parts"]["p2"]["met"], 1200)
        rec("monitoring in place: Part 2 goal met", t is not None, f"{t}s; {s['facts'].get('monitoring', {}).get('url')}")
        pg.click(".tabs button[data-tab=options]"); pg.screenshot(path=f"{OUT}/08_part2_met.png"); pg.click(".tabs button[data-tab=goals]")
        s, t = wait(pg, "review", lambda s: bool(s["facts"].get("review_draft")), 900)
        rec("CoS drafts next month's review update", t is not None, f"{t}s; {s['facts'].get('review_draft', {}).get('url')}")

        # Epilogue
        rec("press 4 Fast-forward 3 closes (simulated)", press(pg, "fast_forward", "09_ff"), "")
        s, t = wait(pg, "ff", lambda s: stepdone(s, "close", "epilogue") and not s["pending"], 600, 5)
        rec("simulated 3 months later: realized vs ramp", t is not None and len(s["monitor"]) >= 3,
            f"{mlr(s)}; ramp {[(m['RAMP_MONTH'], m['EXPECTED_RAMP_PCT'], m['REALIZED_RAMP_PCT']) for m in s['monitor']]}")
        pg.click(".tabs button[data-tab=monitor]"); pg.screenshot(path=f"{OUT}/10_monitor.png")
        br.close()

except StopRun as e:
    stopped = True
    print(f"stopped at first failure: {e}", flush=True)

# Slack hygiene: exactly one top-level [Decision] per kind since the reset (Jeevan's bar, 2026-12-19)
top = [m for m in [dict(x, _ch=c) for c in d.APPROVAL_CHS for x in d.since_marker(c)] if "[Decision]" in m.get("text", "") and m.get("thread_ts", m["ts"]) == m["ts"]]
kinds = {k: [m["ts"] for m in top if any(w in m["text"].lower() for w in ws)] for k, ws in d.DECISION_KINDS.items()}
other = [m["ts"] for m in top if not any(m["ts"] in v for v in kinds.values())]
if not stopped:
  rec("one cleanup [Decision], one options [Decision], nothing else", all(len(v) == 1 for v in kinds.values()) and not other,
    f"cleanup {kinds['cleanup']}, options {kinds['options']}, other {other}", final=True)

with open(f"{OUT}/e2e_report.md", "w") as f:
    f.write(f"# GD two-part E2E through the presenter console\n\n{datetime.now(timezone.utc):%Y-%m-%d %H:%M}Z, console {B}\n\n"
            "| t (mm:ss) | Step | Result | Detail |\n|---|---|---|---|\n")
    for r in rows:
        f.write("| " + " | ".join(str(x).replace("|", "/") for x in r) + " |\n")
    f.write(f"\n{'ALL PASS' if not fails else f'{fails} FAIL'}\n")
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
