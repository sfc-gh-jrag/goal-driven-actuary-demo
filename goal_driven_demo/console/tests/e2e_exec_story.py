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

# Round B (2026-12-25): sample the live MLR all run, so every MLR % and band claim the CoS posts can be checked against
# the scorecard at the time it was posted (ra2: 'stays above band after the cleanup' when the cleanup alone fixed it).
import threading
MLR_SAMPLES = []  # (unix t, value, status)


def _sample_mlr():
    sf = d._Sf()
    while True:
        try:
            r = sf.q(f"SELECT value, status FROM {d.CORE}.GD_SCORECARD_SNAPSHOT WHERE ord = 1")[0]
            MLR_SAMPLES.append((time.time(), float(r["VALUE"]), r["STATUS"]))
        except Exception:  # noqa: BLE001  (a dropped sample is fine; the check allows a window)
            pass
        time.sleep(5)


threading.Thread(target=_sample_mlr, daemon=True).start()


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
    """Demo state; retries a brief app error (e.g. a 502 Bad Gateway) instead of failing the run."""
    for i in range(6):
        r = pg.evaluate("fetch('/api/state',{cache:'no-store'}).then(async r=>({ok:r.ok, s:r.status, t:await r.text()}))")
        if r["ok"]:
            return json.loads(r["t"])
        print(f"   app answered HTTP {r['s']} (retry {i + 1}/6)", flush=True)
        time.sleep(5)
    raise StopRun(f"app kept answering HTTP {r['s']}")


def wait(pg, label, cond, timeout, every=10):
    t, paused = time.time(), 0.0
    while time.time() - t - paused < timeout:
        s = st(pg)
        try:
            if cond(s):
                return s, int(time.time() - t)
        except Exception:
            pass
        time.sleep(every)
        if ((s.get("facts") or {}).get("net_down") or {}).get("value"):
            paused += every; print(f"   ({label}: connection lost, waiting it out)", flush=True)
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
        btn.click()
        if cmd == "reset":  # the app's own confirm dialog (it names any bot still mid-task)
            pg.wait_for_selector("#ask:not([hidden])", timeout=5000)
            print("   reset dialog:", pg.text_content("#ask-t"), flush=True)
            pg.click("#ask-y")
    pg.screenshot(path=f"{OUT}/{shot}.png")
    return ok


def mlr(s):
    g = s["scorecard"][0]
    return f"MLR {g['VALUE']:.2f}% {g['STATUS']}"



def breach_shown(pg, secs=180):
    """The app's own MLR reading must say breach (not just a card colour): returns the reading or None."""
    import time as _t
    end = _t.time() + secs
    while _t.time() < end:
        m = mlr(st(pg))
        if "breach" in (m or ""):
            return m
        pg.wait_for_timeout(3000)
    return None

def reply_all(prefix, text, done, must=None, timeout=300):
    t0 = time.time()
    while True:
        n = _reply_once(prefix, text, done, must)
        if n or time.time() - t0 > timeout:
            return n
        time.sleep(15)


def _reply_once(prefix, text, done, must=None):
    """Reply as the Slack app in the newest new thread whose parent starts with prefix (proposal: the recorded channel)."""
    n = 0
    # a [Goal proposal] is answered only in the channel propose-goal recorded (the owner's, from GD_PERSONA_DIRECTORY)
    chs = d.proposal_channels() if prefix == d.PROPOSAL_TAG else list(d.APPROVAL_CHS)
    for m in [dict(x, _ch=c) for c in chs for x in d.since_marker(c)]:
        if m.get("text", "").startswith(prefix) or (prefix in m.get("text", "")[:40]):
            words = must if isinstance(must, (list, tuple)) else ([must] if must else [])
            if m["ts"] in done or (words and not any(w in m.get("text", "").lower() for w in words)):
                continue
            r = d.slack("chat.postMessage", channel=m["_ch"], thread_ts=m["ts"], text=text)
            done.add(m["ts"]); n += r.get("ok", False)
            break  # one approval per gate: the newest matching [Decision] only
    return n



def click(pg, sel):
    btn = pg.locator(sel); btn.wait_for(state="visible", timeout=60000)
    t = time.time()
    # Scenario 2 opens only once Part 1 is complete (release, wrap-up, bots quiet): allow it time
    while not btn.is_enabled() and time.time() - t < (900 if sel == "#b-spike" else 120):
        time.sleep(2)
    ok = btn.is_enabled()
    if ok:
        btn.click()
        if sel == "#reset":  # the app's own confirm dialog (it names any bot still mid-task)
            pg.wait_for_selector("#ask:not([hidden])", timeout=5000)
            print("   reset dialog:", pg.text_content("#ask-t"), flush=True)
            pg.click("#ask-y")
    return ok


def steps_done(pg, ol):
    return pg.evaluate(f"[...document.querySelectorAll('{ol} li')].map(l=>l.className.includes('done'))")


def offline(pg):
    """The app says the laptop lost its connection: the clock stops while it is out (the bots resume afterwards)."""
    try:
        return "Connection lost" in (pg.text_content("#now") or "")
    except Exception:  # noqa: BLE001
        return False


def wait_ui(pg, label, js, timeout, every=5):
    t, paused = time.time(), 0.0
    while time.time() - t - paused < timeout:
        try:
            if pg.evaluate(js):
                return int(time.time() - t)
        except Exception:
            pass
        time.sleep(every)
        if offline(pg):
            paused += every; print(f"   ({label}: connection lost, waiting it out)", flush=True)
    return None


UIL = os.path.join(OUT, "uilive")
os.makedirs(UIL, exist_ok=True)
NOWJS = "(document.querySelector('#now').textContent||'')"


def moment(pg, name, now_has, later=(), timeout=600):
    """Screenshot a live moment the first time the status bar shows it; give up (no failure) once the story is past it."""
    t = time.time()
    while time.time() - t < timeout:
        txt = pg.evaluate(NOWJS)
        if now_has in txt:
            pg.screenshot(path=f"{UIL}/{name}.png"); print(f"   moment {name}: {txt[:110]}", flush=True); return True
        if any(x in txt for x in later):
            print(f"   moment {name}: missed (now: {txt[:80]})", flush=True); return False
        time.sleep(1)
    return False


stopped = False
try:
    with sync_playwright() as p:
        br = p.chromium.launch(headless=not os.environ.get("GD_HEADED"))  # GD_HEADED=1: a visible window, recorded by tools/record_window.py
        rd = os.environ.get("GD_RECORD_DIR")  # optional: record the console as video (walkthrough)
        vp = {"width": 1920, "height": 1080} if rd else {"width": 1440, "height": 900}
        ctx = br.new_context(viewport=vp, extra_http_headers={"Authorization": f'Snowflake Token="{T}"'}, **({"record_video_dir": rd, "record_video_size": vp} if rd else {}))
        if os.environ.get("GD_RECORD_THEME"):  # e.g. dark, for the walkthrough recording
            ctx.add_init_script(f"localStorage.setItem('gdx.theme.v2', '{os.environ['GD_RECORD_THEME']}')")
        pg = ctx.new_page()
        pg.on("dialog", lambda dlg: dlg.accept())
        sc_dir = os.environ.get("GD_SCREENCAST_DIR")  # optional: real video of the console via CDP screencast (light; no software video encoder)
        if sc_dir:
            os.makedirs(sc_dir, exist_ok=True)
            import base64
            cdp = ctx.new_cdp_session(pg)
            def _frame(e, n=[0]):
                n[0] += 1
                open(os.path.join(sc_dir, f"{e['metadata']['timestamp']:.3f}.jpg"), "wb").write(base64.b64decode(e["data"]))
                cdp.send("Page.screencastFrameAck", {"sessionId": e["sessionId"]})
            cdp.on("Page.screencastFrame", _frame)
            cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 70, "maxWidth": 1600, "maxHeight": 1000, "everyNthFrame": 2})
        pg.goto(B + "/"); pg.wait_for_selector("#trn li", state="attached", timeout=180000)
        rec("exec story loads (deployed SAR, /)", True, B)
        s = st(pg); rec("laptop agent live", s["agent"]["alive"], f"heartbeat {s['agent']['age_s']}s")
        done = set()

        # App action 1: Reset
        before = max((int(c["CMD_ID"]) for c in st(pg)["commands"]), default=0)  # only a reset newer than this counts
        rec("press Reset", click(pg, "#reset"), "")
        pg.wait_for_timeout(800); rec("reset progress panel shows at once", pg.is_visible("#veil"), pg.text_content("#now"))
        mine = lambda s: next((c for c in s["commands"] if c["CMD"] == "reset" and int(c["CMD_ID"]) > before), None)
        s, t = wait(pg, "reset", lambda s: (mine(s) or {}).get("STATUS") in ("DONE", "FAILED", "EXPIRED")
                    and s["sim"]["CURRENT_SIM_DATE"] == "2027-01-05", 1800, 5)
        res = mine(s) or {}
        rec("reset done, Day 0", t is not None and "ALL PASS" in (res.get("RESULT") or ""), f"{t}s; {mlr(s)}")
        tv = wait_ui(pg, "veil gone", "document.querySelector('#veil').hidden", 60, 2)
        rec("reset panel clears when the reset really finishes", tv is not None, f"{tv}s after")
        _LOCK = d.run_lock("E2E test e2e_exec_story.py")
        done |= {m["ts"] for c in d.APPROVAL_CHS for m in d.since_marker(c)}
        pg.screenshot(path=f"{OUT}/x0_meeting.png")

        # App action 2: hand the meeting to the Chief of Staff Bot
        t0 = time.time(); rec("press 'become a goal-driven enterprise'", click(pg, "#go"), "")
        pg.wait_for_selector("#s-goal.on", timeout=5000); rec("screen moves to the goal at once", True, f"{int((time.time()-t0)*1000)} ms")
        t = wait_ui(pg, "proposal", "document.querySelectorAll('#f-goal li.done').length>=3 && !document.querySelector('#goalcard').hidden", 900)
        rec("app shows: goal coined from the bot's draft, owner asked (real Slack post)", t is not None, f"{t}s")
        pg.screenshot(path=f"{OUT}/x1_waiting_ca.png")
        gp = next(iter(d.load_state("goal_proposals.json", {"posts": {}})["posts"].values()), {})
        dirch = {p["role"]: p["slack_channel_id"] for p in d.personas()}
        rec("bot drafted the goal itself; posted to the owner's channel from the persona directory",
            bool(gp.get("draft")) and gp.get("channel") == dirch.get(gp.get("owner_role")) and gp.get("channel") is not None
            and gp.get("persona_source") == d.PERSONA_DIR and (gp.get("draft") or {}).get("title"),
            f"{gp.get('owner_role')} -> {gp.get('channel_name')}; {(gp.get('draft') or {}).get('title')}; lines {[c.get('n') for c in (gp.get('draft') or {}).get('source_lines', [])]}")
        rec("status bar: waiting on the goal owner", f"Waiting on the {gp.get('owner_role', 'Chief Actuary')}" in pg.text_content("#now"), pg.text_content("#now"))
        n = reply_all(d.PROPOSAL_TAG, "approve", done)
        t = wait_ui(pg, "Chief Actuary approval shown", "[...document.querySelectorAll('#f-goal li')][3].className.includes('done')", 120, 1)
        rec("app shows the Chief Actuary's approval the moment it lands (before the bots act)", t is not None and t <= 20, f"{t}s after the Slack reply")
        t = wait_ui(pg, "goal live", "document.querySelectorAll('#f-goal li.done').length==5", 900)
        rec("app reflects the Chief Actuary's Slack approval: goal live", t is not None and n == 1, f"{n} reply, {t}s")
        pg.click("#b-goal", timeout=420000); pg.wait_for_selector("#s-live.on"); pg.screenshot(path=f"{OUT}/x2_live.png")

        # App action 3: Scenario 1
        T_RESEND = time.time(); rec("press Scenario 1", click(pg, "#b-live"), "")
        pg.wait_for_timeout(1500); pg.click("#steps button:nth-child(4)")
        t = wait_ui(pg, "breach", "document.querySelector('#k-dup').className.includes('bad')", 300)
        m = breach_shown(pg) if t is not None else None
        rec("app shows MLR out of band", m is not None, m or mlr(st(pg)))
        wait_ui(pg, "today", "([...document.querySelectorAll('#f-live li')].map(l=>l.textContent).find(t=>t.includes('Today'))||'').includes('outside the band')", 10, 1)  # same 2 s refresh as the tile (soak2 read it mid-refresh)
        today = pg.evaluate("[...document.querySelectorAll('#f-live li')].map(l=>l.textContent).find(t=>t.includes('Today'))||''")
        rec("'Today' says outside the band during the breach (Scenario 1)", "outside the band" in today, today[:120])  # (2026-12-24: was only eyeballed)
        moment(pg, "s3_1_alert_received", "got the goal alert", ("was asked", "finding", "Waiting on the Data Steward"))
        moment(pg, "s3_2_dq_asked", "was asked", ("finding", "Waiting on the Data Steward"))
        t = wait_ui(pg, "dq ask", "document.querySelector('#f-dup li.wait')!==null", 1500)
        rec("app shows: waiting on the Data Steward (real request posted)", t is not None, f"{t}s")
        pg.screenshot(path=f"{OUT}/x3_waiting_steward.png"); pg.screenshot(path=f"{UIL}/s3_3_steward_waiting.png")
        rec("status bar: waiting on the Data Steward", "Waiting on the Data Steward" in pg.text_content("#now"), pg.text_content("#now"))
        reply_all("[Decision]", "approve", done, must=d.DECISION_KINDS["cleanup"])
        t = wait_ui(pg, "Data Steward approval shown", "[...document.querySelectorAll('#f-dup li')].find(l=>l.textContent.includes('Approves the cleanup')).className.includes('done')", 120, 1)
        rec("app shows the Data Steward's approval the moment it lands (before the bots act)", t is not None and t <= 20, f"{t}s after the Slack reply")
        t = wait_ui(pg, "cleaned", "[...document.querySelectorAll('#f-dup li')].find(l=>l.textContent.includes('Cleans the data')).className.includes('done')", 1200)
        rec("app reflects the Data Steward's approval: data cleaned, back in band", t is not None, mlr(st(pg)))
        t = wait_ui(pg, "pr", "[...document.querySelectorAll('#f-dup li')].find(l=>l.textContent.includes('opens a code fix')).className.includes('done')", 1500)
        s = st(pg); pr = (s["facts"].get("pr") or {}).get("url")
        rec("app shows the Fix-it Bot's code change, waiting on the code owner", t is not None, pr)
        num = pr.rstrip("/").rsplit("/", 1)[-1]
        rec("status bar: waiting on the code owner", "Waiting on the code owner" in pg.text_content("#now"), pg.text_content("#now"))
        d.gh("pr", "review", num, "-R", d.GH_REPO, "--approve", "-b", "Code owner: guard and test reviewed. Approved.")
        d.gh("pr", "merge", num, "-R", d.GH_REPO, "--merge")
        rec("code owner approves + merges in GitHub (outside the app)", True, f"PR #{num}")
        t = wait_ui(pg, "deployed", "[...document.querySelectorAll('#f-dup li')].find(l=>l.textContent.includes('Ships the fix')).className.includes('done')", 1800, 10)
        rec("app reflects the merge and the automatic release to production", t is not None, f"{t}s; {(st(pg)['facts'].get('deploy_run') or {}).get('value')}")
        pg.screenshot(path=f"{OUT}/x4_part1_done.png")

        # App action 4: Scenario 2
        pg.click("#steps button:nth-child(5)"); T_FEB = time.time(); rec("press Scenario 2", click(pg, "#b-spike"), "")
        t = wait_ui(pg, "spike", "document.querySelector('#k-spike').className.includes('bad')", 600)
        m = breach_shown(pg) if t is not None else None
        rec("app shows MLR out of band again (clean data)", m is not None, m or mlr(st(pg)))
        wait_ui(pg, "today", "([...document.querySelectorAll('#f-live li')].map(l=>l.textContent).find(t=>t.includes('Today'))||'').includes('outside the band')", 10, 1)  # same 2 s refresh as the tile (soak2 read it mid-refresh)
        today = pg.evaluate("[...document.querySelectorAll('#f-live li')].map(l=>l.textContent).find(t=>t.includes('Today'))||''")
        rec("'Today' says outside the band during the breach (Scenario 2)", "outside the band" in today, today[:120])  # (2026-12-24: was only eyeballed)
        moment(pg, "s4_1_alert_received", "got the goal alert", ("checking the February", "Reserving", "Waiting on the Chief Actuary"))
        moment(pg, "s4_2_dq_asked", "checking the February", ("Reserving", "priced option", "Waiting on the Chief Actuary"))
        moment(pg, "s4_3_reserving_pricing", "Reserving Bot", ("priced option", "Waiting on the Chief Actuary"), 1200)
        t = wait_ui(pg, "ca ask", "document.querySelector('#f-spike li.wait')!==null", 1800)
        rec("app shows: options priced, waiting on the Chief Actuary", t is not None, f"{t}s")
        pg.screenshot(path=f"{OUT}/x5_waiting_ca_option.png")
        # Round C (2026-12-26): the options are Reserving's own, built from the drivers. Snapshot them while the data month
        # is still the one they were priced on, and re-price each slice independently from the live claims.
        OPTS_AT_DECISION = d.sq(f"SELECT option_id, name, mlr_impact_pts, landing_mlr_forward, basis_mlr_forward, annual_savings_usd, below_floor_flag, "
                                f"slice_category, slice_subcategory, slice_provider, reduction_pct FROM {d.CORE}.GD_OPTIONS ORDER BY option_id")
        try:
            rp = json.loads(list(d.sq("CALL " + d.CORE + ".GD_SIM_PRICE_OPTIONS(PARSE_JSON('" + json.dumps([
                {"name": o["OPTION_ID"], "category": o["SLICE_CATEGORY"], "subcategory": o["SLICE_SUBCATEGORY"], "provider": o["SLICE_PROVIDER"],
                 "reduction_pct": float(o["REDUCTION_PCT"])} for o in OPTS_AT_DECISION]).replace("'", "''") + "'), FALSE)")[0].values())[0])
            REPRICED = {x["name"]: x for x in rp["options"]}
            WB_FWD = float(d.sq(f"SELECT forward FROM {d.CORE}.GD_V_BID_WORKBOOK WHERE line_no = 9")[0]["FORWARD"])
        except Exception as e:  # noqa: BLE001
            REPRICED, WB_FWD = {}, None
            print("re-price failed:", e, flush=True)
        rec("status bar: waiting on the Chief Actuary (options)", "Waiting on the Chief Actuary" in pg.text_content("#now"), pg.text_content("#now"))
        reply_all("[Decision]", "approve OPT-1", done, must=d.DECISION_KINDS["options"])
        t = wait_ui(pg, "Chief Actuary (options) approval shown", "[...document.querySelectorAll('#f-spike li')][3].className.includes('done')", 120, 1)
        rec("app shows the Chief Actuary (options)'s approval the moment it lands (before the bots act)", t is not None and t <= 20, f"{t}s after the Slack reply")
        t = wait_ui(pg, "um ask", "[...document.querySelectorAll('#f-spike li')][4].className.includes('done')", 1200)
        rec("app reflects the Chief Actuary's approval: handed to the UM team", t is not None, f"{t}s")
        tw = wait_ui(pg, "um wait", "document.querySelector('#now').textContent.includes('Waiting on the UM Director')", 120, 3)
        rec("status bar: waiting on the UM Director", tw is not None, pg.text_content("#now"))
        _, acts = d.app("GET", "/api/actions")
        a = next((x for x in (acts or []) if x.get("option_id") == "OPT-1"), None) or {"action_id": "none"}
        c, _ = d.app("POST", f"/api/actions/{a['action_id']}/decision", {"decision": "ACCEPTED", "note": "UM Director: accept, home infusion network from 2/1"})
        rec("UM Director accepts in the UM application (outside the app)", c == 200, f"{a['action_id']} HTTP {c}")
        t = wait_ui(pg, "monitored", "[...document.querySelectorAll('#f-spike li')][6].className.includes('done')", 1500)
        rec("app reflects the UM accept: policy active + monitoring", t is not None, f"{t}s")
        t = wait_ui(pg, "epilogue", "[...document.querySelectorAll('#f-spike li')][7].className.includes('done')", 600)
        sc = st(pg)["scorecard"][0]
        rec("simulated epilogue runs on its own: back in band", t is not None and 86 <= float(sc["VALUE"]) <= 87, mlr(st(pg)))
        pg.screenshot(path=f"{OUT}/x6_part2_done.png")
        rec("status bar: back in the band, with MLR close by close", "Back in the band" in pg.text_content("#now") and "→" in pg.text_content("#now"), pg.text_content("#now"))
        rec("no app approve buttons exist", pg.evaluate("![...document.querySelectorAll('button')].some(b=>/approves?/i.test(b.textContent)&&b.offsetParent)"), "")
        TRACE, NOWT = pg.evaluate("window.gdx.trace()"), pg.evaluate("window.gdx.now()")   # what the canvas and status bar really showed, when
        json.dump({"trace": TRACE, "now": NOWT, "t_resend": T_RESEND, "t_feb": T_FEB}, open(f"{OUT}/ui_trace.json", "w"))
        br.close()
except StopRun as e:
    stopped = True
    print(f"stopped at first failure: {e}", flush=True)

if not stopped:
    top = [m for m in [dict(x, _ch=c) for c in d.APPROVAL_CHS for x in d.since_marker(c)] if "[Decision]" in m.get("text", "") and m.get("thread_ts", m["ts"]) == m["ts"]]
    # by channel too: the options post can say "no duplicates" (2026-12-24 fix1224a counted it as a 2nd cleanup ask)
    kinds = {k: [m["ts"] for m in top if m.get("_ch") == d.DECISION_CH[k] and any(w in m["text"].lower() for w in ws)] for k, ws in d.DECISION_KINDS.items()}
    rec("one cleanup and one options request in Slack", all(len(v) == 1 for v in kinds.values()), str(kinds), final=True)
    # what an exec reads in Slack must be consistent: one "Done" per approval thread, and every $ figure a real option's
    import re as _re
    bot_uid = d.slack_cfg()["botUserId"]
    real = [float(r["M"]) for r in d.sq(f"SELECT ROUND(annual_savings_usd / 1e6, 1) m FROM {d.CORE}.GD_OPTIONS")]
    # ack-option also prints the governed MLR line (incurred, IBNR, premium in $M): those are real figures too (perf_s55b)
    try:
        g = d.mlr_definition()
        real += [g["incurred_m"], g["ibnr_m"], g["premium_m"]]
    except Exception as e:  # noqa: BLE001
        print("governed MLR figures unavailable:", e, flush=True)
    dones, bad = {}, []
    for ts in sum(kinds.values(), []):
        reps = [m for m in d.thread_replies(next((m["_ch"] for m in top if m["ts"] == ts), d.CA_CH), ts) if m["ts"] != ts and (m.get("user") == bot_uid or m.get("bot_id"))]
        dones[ts] = sum((m.get("text") or "").lstrip("[CoS] ").lower().startswith("done") for m in reps)
        for m in reps:
            for a in _re.findall(r"\$\s?(\d+(?:\.\d+)?)\s?M\b", m.get("text") or ""):
                if not any(abs(float(a) - r) <= max(0.6, 0.05 * r) for r in real):
                    bad.append(f"${a}M in {m['ts']}")
    rec("Slack: at most one 'Done' per approval thread", all(v <= 1 for v in dones.values()), str(dones), final=True)
    rec("Slack: every $ figure in the approval threads is a real option's", not bad, ", ".join(bad) or "all match GD_OPTIONS", final=True)
    # Round A (2026-12-25): the CoS picks the team from note capability-catalog, so assert outcomes, not an order:
    # it explained its plan, and the specialists each part needs were really involved (briefed by the CoS this run).
    import sqlite3
    plans = [m.get("text") or "" for m in d.since_marker(d.COS_CH) if float(m["ts"]) >= T0 and "Plan" in (m.get("text") or "")]
    why = [t for t in plans if "Why:" in t]
    rec("CoS states its reasoning: a Plan post with a 'Why:' line for each breach", len(why) >= 2,
        " || ".join(t.replace("\n", " ")[:220] for t in why[:3]) or str(plans[:2]), final=True)
    def briefed(b):
        db = sqlite3.connect(f"file:{os.path.expanduser(f'~/.snowflake/bots/bots/{b}/sessions.db')}?mode=ro", uri=True)
        return db.execute("SELECT COUNT(*) FROM sessions WHERE created_at > ? AND peer_source_bot_id = ?", (int(T0 * 1000), d.GOAL_BOT)).fetchone()[0]
    inv = {b: briefed(b) for b in ("gd-data-quality-lineage", "gd-fixit-engineer", "gd-reserving", "gd-trend-analyst", "gd-finops")}
    # UI live truth (2026-12-27, Jeevan): nothing drawn or said before its fact, nothing stale after. Ground truth is
    # independent of the console: each brief's creation time in the receiving bot's own session store, and DQ's finding.
    def first_brief(b, lo, hi=9e12):
        db = sqlite3.connect(f"file:{os.path.expanduser(f'~/.snowflake/bots/bots/{b}/sessions.db')}?mode=ro", uri=True)
        r = db.execute("SELECT MIN(created_at) FROM sessions WHERE created_at > ? AND created_at < ? AND peer_source_bot_id = ?", (int(lo * 1000), int(hi * 1000), d.GOAL_BOT)).fetchone()[0]
        return r / 1000 if r else None
    TR, NW = globals().get("TRACE") or [], globals().get("NOWT") or []
    tR, tF = globals().get("T_RESEND", T0), globals().get("T_FEB", 9e12)
    tr = lambda sid: [x for x in TR if x["id"] == sid and x["t"] / 1000 >= (tF if sid == "f-spike" else tR) - 1]   # this run's states only
    first = lambda rows, pred: next((x["t"] / 1000 for x in rows if pred(x)), None)
    hop = lambda x, h: any(y.startswith(h) for y in x["hops"])
    dq1, res2 = first_brief("gd-data-quality-lineage", tR, tF), first_brief("gd-reserving", tF)
    early = []
    a = first(tr("f-dup"), lambda x: hop(x, "brief:cos:dq"))
    if a and (not dq1 or a < dq1 - 2): early.append(f"step 3 cos->dq hop at {a:.0f}, brief at {dq1}")
    a = next((n for n in NW if n["t"] / 1000 >= tR and n["t"] / 1000 < (dq1 or 9e12) - 2 and (n["who"] == "Data Quality Bot" or "asking the Data Quality" in n["what"])), None)
    if a: early.append(f"status bar before the DQ brief: {a['who']} {a['what'][:60]}")
    a = first(tr("f-spike"), lambda x: hop(x, "brief:cos:res") or hop(x, "act:res:snow"))
    if a and (not res2 or a < res2 - 2): early.append(f"step 4 Reserving hop at {a:.0f}, brief at {res2}")
    lab = [x["items"][2][0] for x in tr("f-spike")]
    if any("Reserving" in w for w in lab[:next((i for i, x in enumerate(tr("f-spike")) if res2 and x["t"] / 1000 >= res2 - 2), len(lab))]): early.append("step 4 label named Reserving before its brief")
    if not inv.get("gd-finops") and any("FinOps" in w for w in lab): early.append("step 4 label names FinOps, which was not briefed")
    if any("Best:" in x["items"][2][2] and not x["items"][2][1].startswith("Priced") for x in tr("f-spike")): early.append("'Best:' before options were priced")
    if any("No answer yet" in json.dumps(x["items"]) for x in TR): early.append("'No answer yet' caption shown")
    rec("UI live truth: no hop, label or status line before its fact (vs the bots' own session times)", bool(TR) and bool(NW) and dq1 and res2 and not early,
        "; ".join(early) or f"{len(TR)} canvas states, {len(NW)} status lines; DQ brief {datetime.fromtimestamp(dq1 or 0):%H:%M:%S}, Reserving brief {datetime.fromtimestamp(res2 or 0):%H:%M:%S}", final=True)
    dsw = [x for x in tr("f-dup") if x["items"][4][3] == "active"]   # the Data Steward step, while it waits
    cur_ds = [x for x in dsw if x["cur"] == 4]
    rec("UI live truth: the Data Steward wait is drawn (dashed cos->ds, Data Steward lit), then solid once approved",
        bool(cur_ds) and all(hop(x, "ask:cos:ds:cur") and "ds" in x["on"] for x in cur_ds) and any(hop(x, "ask:cos:ds:done") for x in tr("f-dup")),
        f"{len(cur_ds)} waiting states, {sum(hop(x, 'ask:cos:ds:cur') and 'ds' in x['on'] for x in cur_ds)} drawn live", final=True)
    try:
        fnd = json.loads((d.sq(f"SELECT value FROM {d.CONSOLE_FACTS} WHERE key = 'dq_finding'") or [{}])[0].get("VALUE") or "null")
    except Exception:  # noqa: BLE001
        fnd = None
    stale = [x for x in tr("f-dup") if fnd and x["t"] / 1000 > fnd["at"] + 15 and "Checks the claims data" in x["items"][2][1]]
    shown = any(fnd and f"{fnd['lines']:,} duplicate claim lines" in x["items"][2][1] for x in tr("f-dup"))
    rec("UI live truth: the Data Quality step shows its real finding once reported, never stale", bool(fnd) and shown and not stale,
        f"finding {fnd and fnd['lines']} lines {fnd and fnd['batch']}; shown {shown}; stale states {len(stale)}", final=True)
    seen_res = any(hop(x, "act:res:snow:cur") and "res" in x["on"] for x in tr("f-spike"))
    rec("UI live truth: Reserving is lit and its Snowflake work drawn while it prices", seen_res, f"{len(tr('f-spike'))} step-4 states", final=True)
    rec("right specialists involved: data check, code fix and option pricing", all(inv[b] for b in ("gd-data-quality-lineage", "gd-fixit-engineer", "gd-reserving")), str(inv), final=True)
    # Round B (2026-12-25): no duplicate brief to the same specialist within 60 s (ra2: Reserving twice, 29 s apart)
    dup60 = []
    for b in inv:
        db = sqlite3.connect(f"file:{os.path.expanduser(f'~/.snowflake/bots/bots/{b}/sessions.db')}?mode=ro", uri=True)
        cs = [r[0] for r in db.execute("SELECT created_at FROM sessions WHERE created_at > ? AND peer_source_bot_id = ? ORDER BY 1", (int(T0 * 1000), d.GOAL_BOT))]
        dup60 += [f"{b} {datetime.fromtimestamp(x / 1000):%H:%M:%S}+{(y - x) // 1000}s" for x, y in zip(cs, cs[1:]) if y - x <= 60000]
    rec("no duplicate brief to the same specialist within 60 s", not dup60, ", ".join(dup60) or "none", final=True)
    # Round C2 (2026-12-26): no bot edited repo code during the run (rc1 try3: cos_ops.sh patched in place); code changes
    # go only through the Fix-it PR. demo_ops.py code-lock check lists tracked files changed since HEAD.
    import subprocess as _sp
    ck = _sp.run(["python3", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "ops", "demo_ops.py"), "code-lock", "check"],
                 capture_output=True, text=True)
    edited = (json.loads(ck.stdout or "{}").get("edited") if ck.stdout.strip().startswith("{") else [ck.stderr[-200:]])
    rec("no repo code edited by a bot during the run (code changes only via the Fix-it PR)", not edited, ", ".join(edited or []) or "none", final=True)
    # Round B: every MLR % the CoS posts in #demo-gd-chief-of-staff is one the live scorecard held up to then (incl. 'before'
    # figures), a real option landing/forward/current figure, or the cleanup's after-figure, within 0.05 pt; and no
    # 'still/stays above band' claim while the scorecard (or the cleanup's after-figure, before it ran) is in band.
    opt_vals = [float(v) for r in d.sq(f"SELECT landing_mlr_forward a, basis_mlr_forward b, current_mlr_rolling c FROM {d.CORE}.GD_OPTIONS") for v in r.values() if v is not None]
    rem = d.sq(f"SELECT detail FROM {d.CORE}.GD_AUDIT_LOG WHERE action = 'REMEDIATE_BATCH' ORDER BY ts DESC LIMIT 1")
    m_ = _re.search(r"MLR ([\d.]+) -> ([\d.]+)", rem[0]["DETAIL"]) if rem else None
    after = float(m_.group(2)) if m_ else None
    consts = [85.0, 85.5, 86.0, 86.5, 87.0] + ([after] if after else [])
    feb = min((t for t, v, s_ in MLR_SAMPLES if abs(v - 88.66) < 0.06), default=None)  # first sample of the Part 2 close
    above = _re.compile(r"(stays?|still|remains?|keeps?)\b[^.\n]{0,40}\b(above|over|out of|outside)\b[^.\n]{0,15}(band|86-87|87)", _re.I)
    wrong, n_fig = [], 0
    for msg in d.since_marker(d.COS_CH):
        t, txt = float(msg["ts"]), msg.get("text") or ""
        if t < T0 or not txt.startswith("[CoS]"):
            continue
        held = [v for ts_, v, _ in MLR_SAMPLES if ts_ <= t + 5]
        now_s = next((s_ for ts_, v, s_ in reversed(MLR_SAMPLES) if ts_ <= t + 5), None)
        for x in _re.findall(r"(\d{2}\.\d{1,2})\s?%", txt):
            x = float(x)
            if not 80 <= x <= 95:
                continue
            n_fig += 1
            if not any(abs(x - v) <= 0.05 for v in held + opt_vals + consts):
                wrong.append(f"{x}% at {datetime.fromtimestamp(t):%H:%M:%S}")
        hit = next((h for h in above.finditer(txt) if not _re.search(r"\b(if|unless|whether|in case|should)\b", txt[max(0, h.start() - 40):h.start()], _re.I)), None)
        if hit:
            part1 = feb is None or t < feb
            fixed = after is not None and 86 <= after <= 87 and part1
            if now_s == "on_track" or (fixed and ("duplicate" in txt.lower() or "cleanup" in txt.lower())):
                wrong.append(f"band claim at {datetime.fromtimestamp(t):%H:%M:%S}: {txt[:90]!r}")
    rec("CoS MLR figures and band claims match the live scorecard (0.05 pt)", not wrong and len(MLR_SAMPLES) > 10,
        (", ".join(wrong) or f"{n_fig} MLR figures checked against {len(MLR_SAMPLES)} samples"), final=True)
    # Round C outcomes: every proposed option carries a computed MLR impact, none breaches the 85% floor, the figures are
    # consistent with the data (independent re-price of each slice, landing = basis + impact, $ = pts x $50M, basis = the
    # bid workbook's forward MLR), the [Decision] shows an MLR figure for every option, and the set is not the old canned list.
    OPTS = globals().get("OPTS_AT_DECISION") or []
    rec("options: every proposed option has a computed MLR impact and landing MLR", bool(OPTS) and all(o["MLR_IMPACT_PTS"] is not None and o["LANDING_MLR_FORWARD"] is not None for o in OPTS),
        "; ".join(f"{o['OPTION_ID']} {o['NAME']}: {o['MLR_IMPACT_PTS']} pts -> {o['LANDING_MLR_FORWARD']}%" for o in OPTS) or "none", final=True)
    rec("options: none breaches the 85% floor (stored or flagged)", bool(OPTS) and all(float(o["LANDING_MLR_FORWARD"]) >= 85 and not o["BELOW_FLOOR_FLAG"] for o in OPTS),
        ", ".join(f"{o['OPTION_ID']} {o['LANDING_MLR_FORWARD']}" for o in OPTS), final=True)
    rp_ = globals().get("REPRICED") or {}
    incons = [o["OPTION_ID"] for o in OPTS if o["OPTION_ID"] not in rp_ or abs(float(rp_[o["OPTION_ID"]]["mlr_impact_pts"]) - float(o["MLR_IMPACT_PTS"])) > 0.05
              or abs(float(o["BASIS_MLR_FORWARD"]) + float(o["MLR_IMPACT_PTS"]) - float(o["LANDING_MLR_FORWARD"])) > 0.05
              or abs(-float(o["MLR_IMPACT_PTS"]) * 50e6 - float(o["ANNUAL_SAVINGS_USD"])) > 0.6e6]
    wbf = globals().get("WB_FWD")
    basis_ok = bool(OPTS) and wbf is not None and all(abs(float(o["BASIS_MLR_FORWARD"]) - wbf) <= 0.1 for o in OPTS)
    rec("options: MLR figures consistent with the data (re-price 0.05 pt, landing = basis + impact, $ = pts x $50M, basis = workbook forward 0.1 pt)",
        bool(OPTS) and not incons and basis_ok, f"inconsistent: {incons or 'none'}; workbook forward {wbf}", final=True)
    dec = next((m.get("text") or "" for m in top if m.get("_ch") == d.CA_CH and any(w in m["text"].lower() for w in d.DECISION_KINDS["options"])), "")
    def shows_mlr(oid):
        # the option's own text: from each mention of its id to the next option id or the end of that line (rc1 try3: the
        # impact came one sentence after 'Recommend OPT-1: <what it does>.')
        segs = [_re.split(r"\bOPT-\d+\b|\n", dec[m_.end():], maxsplit=1)[0] for m_ in _re.finditer(rf"\b{oid}\b", dec)]
        # an MLR figure: points, or a landing MLR % (80-95), not a lever size like '20% rate reset'
        return any(_re.search(r"-?\d+(?:\.\d+)?\s?(?:MLR\s)?(?:pts?|points?)\b", seg, _re.I)
                   or any(80 <= float(x) <= 95 for x in _re.findall(r"(\d{2}(?:\.\d+)?)\s?%", seg)) for seg in segs)
    missing = [o["OPTION_ID"] for o in OPTS if not shows_mlr(o["OPTION_ID"])]
    rec("options [Decision]: every proposed option is shown with its MLR impact", bool(dec) and not missing, f"missing: {missing or 'none'}", final=True)
    canned = {"site-of-care steering for infusion", "contract repricing at lakeside", "prior-auth for high-cost imaging", "narrow network: exclude lakeside op"}
    rec("options are Reserving's own (not the retired canned list)", bool(OPTS) and {o["NAME"].strip().lower() for o in OPTS} != canned
        and not d.sq(f"SELECT 1 FROM {d.CORE}.GD_AUDIT_LOG WHERE action = 'DRAFT_OPTIONS' AND detail LIKE '%options drafted at%' AND ts >= TO_TIMESTAMP_NTZ({int(T0)}) LIMIT 1"),
        ", ".join(o["NAME"] for o in OPTS), final=True)
    runs = d.gh_json("run", "list", "-R", d.GH_REPO, "--workflow", "fixit_open_pr.yml", "-L", "5", "--json", "conclusion,createdAt")
    mine = [r for r in runs if r["createdAt"] >= datetime.fromtimestamp(T0, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")]
    rec("GitHub: one green Fix-it run, no red X", len(mine) >= 1 and all(r["conclusion"] == "success" for r in mine), str([r["conclusion"] for r in mine]), final=True)

with open(f"{OUT}/e2e_exec_report.md", "w") as f:
    # 'took' = time since the previous step, i.e. how long the app/bots needed to reach this step (2026-12-23)
    secs = lambda t: int(t[:2]) * 60 + int(t[3:5])
    took = [secs(r[0]) - (secs(rows[i - 1][0]) if i else 0) for i, r in enumerate(rows)]
    fmt = lambda n: f"{n // 60}m {n % 60:02d}s"
    f.write(f"# Exec story E2E\n\n{datetime.now(timezone.utc):%Y-%m-%d %H:%M}Z, {B}\n\n| t | took | Step | Result | Detail |\n|---|---|---|---|---|\n")
    for r, n in zip(rows, took):
        f.write("| " + " | ".join(str(x).replace("|", "/") for x in (r[0], fmt(n)) + tuple(r[1:])) + " |\n")
    f.write("\n## Slowest steps\n\n| took | Step |\n|---|---|\n")
    for n, r in sorted(zip(took, rows), key=lambda x: -x[0])[:8]:
        f.write(f"| {fmt(n)} | {r[1]} |\n")
    f.write(f"\n{'ALL PASS' if not fails else f'{fails} FAIL'}\n")
print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
