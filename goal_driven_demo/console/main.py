"""GD Presenter Console: drives the two-part Goal-Driven Actuary demo (synthetic data).

Snowflake-only steps run here (feed resend, February close, fast-forward). Steps that touch Slack, Jira,
GitHub, SnowBots or the full reset are queued in GD_CONSOLE_COMMANDS for the laptop agent
(demo_ops.py console-agent), which also keeps GD_CONSOLE_FACTS (links, goal and PR state) current.
"""
from __future__ import annotations

import json
import logging
import os
import queue
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import snowflake.connector
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from snowflake_access import CALLER_TOKEN_HEADER, owner_connection

log = logging.getLogger("gd-console")
CORE = "GOAL_DRIVEN_DEMO.CORE"
WH = "GOAL_DRIVEN_DEMO_WH"
HERE = Path(__file__).parent
STATIC = HERE / "static"
# build id = hash of the static files; an open tab reloads itself when this changes, so no screen runs old code after a deploy
BUILD = __import__("hashlib").sha1(b"".join(p.read_bytes() for p in sorted(STATIC.iterdir()) if p.is_file() and p.suffix in (".js", ".css", ".html"))).hexdigest()[:12]
STALE_AGENT_S = 45
STALE_IDLE_AGENT_S = 25 * 60
# Facts freshness (2026-12-24): each agent fact source stamps its last write in fact 'src_at'. The screen shows how old the
# live sources are and marks them stale past FACTS_STALE_S, so a stuck source is visible instead of silently old data.
LIVE_SOURCES = ("slack_links", "bots_now", "bots_busy", "handoffs")
FACTS_STALE_S = 20

# cmd -> (runner, SQL or None). AGENT commands are executed by demo_ops.py console-agent on the laptop.
COMMANDS = {
    "play_meeting": ("AGENT", None),
    "feed_resend": ("APP", f"CALL {CORE}.GD_SIM_FEED_RESEND()"),
    "merge_pr": ("AGENT", None),
    "feb_close": ("APP", f"CALL {CORE}.GD_SIM_FEB_CLOSE()"),
    "fast_forward": ("APP", f"CALL {CORE}.GD_SIM_FAST_FORWARD(3)"),
    "reset": ("AGENT", None),
}

# A small pool of owner's-rights sessions: queries run side by side instead of queueing on one shared connection
# (one connection behind a lock made /api/state queue up and time out with two screens polling, 2026-12-20).
POOL_SIZE = 6
_pool: "queue.Queue" = queue.Queue()
for _ in range(POOL_SIZE):
    _pool.put(None)  # sessions open lazily


def q(sql: str, params=None) -> list[dict]:
    """Owner's rights: the console reads and drives demo state, the same for every presenter."""
    conn = _pool.get()
    try:
        for attempt in (1, 2):
            try:
                if conn is None or conn.is_closed():
                    conn = owner_connection()
                    conn.cursor().execute(f"USE WAREHOUSE {WH}")
                with conn.cursor(snowflake.connector.DictCursor) as cur:
                    cur.execute(sql, params)
                    return cur.fetchall() if cur.description else []
            except snowflake.connector.errors.ProgrammingError:
                raise
            except Exception:
                log.exception("snowflake error (attempt %s)", attempt)
                conn = None
                if attempt == 2:
                    raise
        return []
    finally:
        _pool.put(conn)


def facts() -> dict:
    return {r["KEY"]: {"value": r["VALUE"], "url": r["URL"], "ts": str(r["UPDATED_TS"])}
            for r in q(f"SELECT key, value, url, updated_ts FROM {CORE}.GD_CONSOLE_FACTS")}


def fv(f, k, default=None):
    return (f.get(k) or {}).get("value", default)


def compute(sc, ev, f, pipe, cmds):
    """Step tracker, gates and the current narrative step, all from Snowflake state."""
    types = [e["EVENT_TYPE"] for e in ev]
    mlr = next((s for s in sc if s["ORD"] == 1), {})
    op = next((s for s in sc if s["ORD"] == 2), {})
    resend = [e for e in ev if e["EVENT_TYPE"] == "FEED_RESEND"]
    loaded = any("in claims 0" not in (e["DETAIL"] or "") for e in resend)
    act = next((p for p in pipe if p.get("OPTION_ID") == "OPT-1"), {})
    ops_action = fv(f, "ops_action_status") or act.get("ACTION_STATUS")
    ops_policy = fv(f, "ops_policy_status") or act.get("POLICY_STATUS")
    goals_live = int(fv(f, "goals_live", "0") or 0)
    pending = {c["CMD"] for c in cmds if c["STATUS"] in ("PENDING", "RUNNING")}
    played = any(c["CMD"] == "play_meeting" and c["STATUS"] in ("DONE", "RUNNING", "PENDING") for c in cmds) or bool(f.get("slack_kickoff"))
    in_band = mlr.get("STATUS") == "on_track"
    try:  # the goal the Chief of Staff drafted from the transcript and the owner it resolved (demo_ops.py goal-propose)
        gp = json.loads(fv(f, "goal_proposal") or "null") or {}
    except ValueError:
        gp = {}
    owner = gp.get("owner_role") or "Goal owner"

    s0 = [
        ("meeting", "Meeting notes handed to Chief of Staff", played),
        ("kickoff", "Bot posts [Kickoff] + goal proposal", bool(f.get("goal_proposal") or f.get("slack_proposals"))),
        ("goals", f"{owner} approves in Slack: goal live", goals_live >= 1),
    ]
    remediated = "REMEDIATE_BATCH" in types
    pr_merged = fv(f, "pr_merged") == "true"
    p1 = [
        ("breach", "Duplicate claims load: MLR breaches the band", bool(resend) and loaded),
        ("routed", "Chief of Staff routes to Data Quality", bool(f.get("slack_plan")) or bool(f.get("jira"))),
        ("jira", "Data Quality opens Jira + recommends cleanup", bool(f.get("jira"))),
        ("remediated", "Approved: GD_SP_REMEDIATE_BATCH", remediated),
        ("pr", "Fix-it PR merged + gated deploy", pr_merged and fv(f, "guard_deployed") == "true"),
    ]
    p1_met = remediated and in_band and p1[4][2]
    accepted = ops_action in ("ACCEPTED", "ENABLED")
    p2 = [
        ("trend", "Provider claims spike: MLR breaches again", "FEB_CLOSE" in types),  # logged after the close refreshed the scorecard
        ("actuarial", "Chief Actuary approves OPT-1 in Slack", bool(ops_action)),
        ("um", "UM Director accepts in the UM application", accepted),
        ("policy", "Agent activates the UM policy upstream", ops_policy == "ACTIVE"),
        ("monitoring", "Monitoring: realized vs 40/75/90", fv(f, "monitoring") == "on"),
    ]
    p2_met = p2[3][2] and p2[4][2]
    close = [("epilogue", "Simulated: 3 months later", "FAST_FORWARD" in types),
             ("review", "Bot drafts next month's review update", bool(f.get("review_draft")))]

    def mk(steps, active):
        out, cur = [], not active  # only the part being presented has a current step
        for k, label, done in steps:
            st = "done" if done else ("current" if not cur else "todo")
            cur = cur or not done
            out.append({"key": k, "label": label, "state": st})
        return out

    gates = {
        "play_meeting": goals_live < 1,
        "feed_resend": goals_live >= 1 and (not resend or pr_merged),
        "merge_pr": bool(f.get("pr")) and not pr_merged,
        # Scenario 2 only once Part 1 is fully complete (Jeevan 2026-12-20): in band, the fix in production, the Chief of
        # Staff Bot's Part 1 wrap-up posted, and no demo bot still mid-task
        "feb_close": (p1_met and fv(f, "guard_deployed") == "true" and fv(f, "p1_wrap") == "true"
                      and fv(f, "bots_busy", "[]") in ("[]", "") and "FEB_CLOSE" not in types),
        "fast_forward": p2_met and "FAST_FORWARD" not in types,
        "reset": True,
    }
    for c in pending:
        if c in gates:
            gates[c] = False
    waiting = who_is_up(f, gates, pending, s0, p1, p2, close, remediated, accepted, ops_action, types)
    order = [("s0", s0, goals_live >= 1), ("p1", p1, p1_met), ("p2", p2, p2_met), ("close", close, close[1][2])]
    current = next(((pid, k) for pid, st, met in order for k, _, d in st if not d), ("close", "review"))
    return {
        "parts": {pid: {"steps": mk(st, pid == current[0]), "met": met} for pid, st, met in order},
        "gates": gates, "pending": sorted(pending), "current": {"part": current[0], "step": current[1]},
        "mlr_in_band": in_band, "op_status": op.get("STATUS"), "waiting": waiting,
    }


def who_is_up(f, gates, pending, s0, p1, p2, close, remediated, accepted, ops_action, types):
    """The one thing the presenter needs next: a human gate (who, where, link), the bots at work, or the next button."""
    url = lambda k: (f.get(k) or {}).get("url")
    done = lambda steps, k: next(x for x in steps if x[0] == k)[2]
    human = lambda who, what, k, where="Slack": {"kind": "human", "who": who, "what": what, "where": where, "url": url(k)}
    bots = lambda what: {"kind": "bots", "who": "Agents working", "what": what}
    btn = lambda n, what: {"kind": "press", "who": "Your move", "what": f"Press {n}: {what}"}
    try:  # the owner the Chief of Staff resolved from the persona directory (same fact compute() reads)
        gp = json.loads(fv(f, "goal_proposal") or "null") or {}
    except ValueError:
        gp = {}
    owner = gp.get("owner_role") or "Goal owner"
    if pending:
        return bots("Running " + ", ".join(sorted(pending)).replace("_", " ") + "…")
    if not done(s0, "meeting"):
        return btn(1, "hand the meeting notes to the Chief of Staff")
    if not done(s0, "kickoff"):
        return bots("Chief of Staff is turning the meeting into a goal")
    if not done(s0, "goals"):
        return human(owner, "approve the goal proposal" + (f" in {gp['channel_name']}" if gp.get("channel_name") else ""), "slack_proposals")
    if not done(p1, "breach"):
        return btn(2, "the claims vendor resends September's file")
    if not done(p1, "jira"):
        return bots("Chief of Staff spotted the breach; Data Quality is tracing it and opening Jira")
    if not remediated:
        if f.get("slack_dq_decision"):
            return human("Claims Data Steward", "approve the cleanup recommendation", "slack_dq_decision")
        return bots("Data Quality is drafting the cleanup recommendation")
    if gates.get("merge_pr"):
        return {**human("Code owner", "review and approve the fix PR, then press 2b", "pr", "GitHub")}
    if not done(p1, "pr"):
        return bots("Fix-it Engineer is opening the code-fix PR" if not f.get("pr") else "CI/CD is deploying the fix to PROD")
    if "FEB_CLOSE" not in types:
        return btn(3, "run the February close (provider claims spike)")
    if not ops_action:
        if f.get("slack_options_decision"):
            return human("Chief Actuary", "approve OPT-1 (site-of-care steering)", "slack_options_decision")
        return bots("Chief of Staff is working the spike with the Specialist Bots (data check first, then pricing)")
    if not accepted:
        return human("UM Director", "accept the policy in the UM application", "plan_ops_url", "UM application")
    if not done(p2, "monitoring"):
        return bots("Agent is activating the policy upstream and setting up monitoring")
    if "FAST_FORWARD" not in types:
        return btn(4, "fast-forward 3 closes (simulated epilogue)")
    if not done(close, "review"):
        return bots("Chief of Staff is drafting next month's review update")
    return {"kind": "done", "who": "Story complete", "what": "Goal loop closed: meeting → goal → agents → humans approve → systems of record"}


app = FastAPI(title="GD Presenter Console")


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/api/config")
def config():
    try:
        plan_ops = fv(facts(), "plan_ops_url")
    except Exception:
        plan_ops = None
    return {"plan_ops_url": plan_ops}


_STATE_SQL = {
    "sc": f"SELECT ord, goal, metric, value, target, status, reason FROM {CORE}.GD_SCORECARD_SNAPSHOT WHERE ord = 1",  # MLR-only
    "ctx": f"SELECT current_sim_date, data_month FROM {CORE}.GD_V_SIM_CONTEXT",
    "ev": f"SELECT event_id, event_ts, event_type, detail FROM {CORE}.GD_SIM_EVENTS ORDER BY event_id DESC LIMIT 40",
    "f": None,
    "cmds": f"SELECT cmd_id, cmd, runner, status, requested_ts, done_ts, result FROM {CORE}.GD_CONSOLE_COMMANDS ORDER BY cmd_id DESC LIMIT 12",
    "pipe": f"SELECT option_id, action_status, policy_status, option_status, effective_month, realized_mlr_impact_pts, "
            f"decided_by, enabled_by_agent FROM {CORE}.GD_V_OPS_PIPELINE",
    "mon": f"SELECT option_id, service_month, ramp_month, expected_ramp_pct, realized_ramp_pct, expected_usd, realized_usd, "
           f"status FROM {CORE}.GD_V_REALIZATION_MONITOR ORDER BY service_month",
    "opts": f"SELECT option_id, name, mlr_impact_pts, landing_mlr_forward, annual_savings_usd, below_floor_flag, status "
            f"FROM {CORE}.GD_OPTIONS ORDER BY option_id",
    "mlr_hist": f"SELECT month, ROUND(mlr_pct,2) mlr FROM {CORE}.GD_V_MLR_ROLLING WHERE month >= '2026-10-01' "
                f"AND month <= (SELECT data_month FROM {CORE}.GD_V_SIM_CONTEXT) ORDER BY month",
}
_STATE_TTL = 1.5  # every screen polls every 2 s: they share one read instead of each costing nine queries
_state_lock = threading.Lock()
_state_cache: dict = {"at": 0.0, "data": None}
_exec = ThreadPoolExecutor(max_workers=POOL_SIZE)


def _read_state() -> dict:
    """The nine state reads, side by side (about the slowest one, ~1 s, instead of their sum)."""
    def one(k):
        if k == "f":
            return facts()
        try:
            return q(_STATE_SQL[k])
        except Exception:
            if k == "pipe":  # the Plan Ops mirror may be absent: an empty pipeline, not an error
                return []
            raise
    futs = {k: _exec.submit(one, k) for k in _STATE_SQL}
    return {k: fu.result(timeout=30) for k, fu in futs.items()}


def read_state(fresh: bool = False) -> dict:
    with _state_lock:
        if fresh or not _state_cache["data"] or time.time() - _state_cache["at"] > _STATE_TTL:
            _state_cache["data"], _state_cache["at"] = _read_state(), time.time()
        return _state_cache["data"]


@app.get("/api/state")
def state(request: Request, fresh: bool = False):
    try:
        r = read_state(fresh)
        sc, ctx, ev, f, cmds = r["sc"], r["ctx"], r["ev"], r["f"], r["cmds"]
        pipe, mon, opts, mlr_hist = r["pipe"], r["mon"], r["opts"], r["mlr_hist"]
    except Exception:
        log.exception("state")
        raise HTTPException(503, "Snowflake is not reachable from the console right now.")
    hb = fv(f, "agent_heartbeat")
    age = time.time() - float(hb) if hb else None
    idle = fv(f, "agent_mode") == "idle"  # idle between demos: heartbeat every 20 min, wakes within seconds of a press
    try:
        src = json.loads(fv(f, "src_at") or "{}")
    except ValueError:
        src = {}
    seen = [src[k] for k in LIVE_SOURCES if src.get(k)]
    # the oldest live source (now, not when the cached read was taken): what the presenter sees is at most this old
    facts_age = max(0, int(time.time() - min(seen))) if seen else None
    stale_src = min((k for k in LIVE_SOURCES if src.get(k)), key=lambda k: src[k]) if seen else None   # the oldest live source
    return JSONResponse(json.loads(json.dumps({
        "scorecard": sc, "sim": ctx[0] if ctx else {}, "events": ev, "facts": f, "commands": cmds,
        "pipeline": pipe, "monitor": mon, "options": opts, "mlr_history": mlr_hist,
        "agent": {"alive": age is not None and age < (STALE_IDLE_AGENT_S if idle else STALE_AGENT_S),
                  "idle": idle, "age_s": None if age is None else int(age),
                  "facts_age_s": facts_age, "facts_stale": facts_age is not None and not idle and facts_age > FACTS_STALE_S,
                  "stale_src": stale_src},
        "viewer": "signed-in" if request.headers.get(CALLER_TOKEN_HEADER) else "local", "build": BUILD,
        **compute(sc, ev, f, pipe, cmds),
    }, default=str)))


def _run_app_cmd(cmd_id: int, sql: str):
    q(f"UPDATE {CORE}.GD_CONSOLE_COMMANDS SET status='RUNNING', started_ts=CURRENT_TIMESTAMP()::TIMESTAMP_NTZ WHERE cmd_id=%s", (cmd_id,))
    try:  # its own connection, so a 30 s close does not hold up the status polling
        with owner_connection() as c, c.cursor() as cur:
            cur.execute(f"USE WAREHOUSE {WH}")
            cur.execute(sql)
            row = cur.fetchone()
        res, ok = (str(row[0]) if row else "ok"), True
    except Exception as e:  # noqa: BLE001 - recorded on the command row, shown in the console log
        log.exception("command %s", cmd_id)
        res, ok = f"error {getattr(e, 'errno', '')}", False
    q(f"UPDATE {CORE}.GD_CONSOLE_COMMANDS SET status=%s, done_ts=CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, result=%s WHERE cmd_id=%s",
      ("DONE" if ok else "FAILED", res[:4000], cmd_id))


@app.post("/api/cmd")
async def command(request: Request):
    body = await request.json()
    cmd, override = body.get("cmd"), bool(body.get("override"))
    if cmd not in COMMANDS:
        raise HTTPException(400, "unknown command")
    st = state(request, fresh=True)  # gates from a fresh read, never a cached one
    gates = json.loads(st.body)["gates"]
    if not gates.get(cmd) and not override:
        raise HTTPException(409, "This step is not open yet (finish the earlier steps, or use presenter override).")
    runner, sql = COMMANDS[cmd]
    who = request.headers.get("sf-context-current-user") or "presenter"
    args = json.dumps({k: v for k, v in body.items() if k in ("mode", "override")})
    q(f"INSERT INTO {CORE}.GD_CONSOLE_COMMANDS (cmd, args, runner, status, requested_by) SELECT %s, PARSE_JSON(%s), %s, 'PENDING', %s",
      (cmd, args, runner, who))
    cmd_id = q(f"SELECT MAX(cmd_id) id FROM {CORE}.GD_CONSOLE_COMMANDS WHERE cmd=%s", (cmd,))[0]["ID"]
    with _state_lock:  # a press must show at once: the next read of any screen is fresh, never the cached one
        _state_cache["at"] = 0.0
    if runner == "APP":
        threading.Thread(target=_run_app_cmd, args=(cmd_id, sql), daemon=True).start()
    return {"ok": True, "cmd_id": cmd_id, "runner": runner}


@app.post("/api/timings")
async def timings(request: Request):
    """Per-step timings the presenter screen measured (start when a step became current, end when it was done),
    kept in GD_CONSOLE_FACTS 'step_timings' so a run's slow steps can be read afterwards (Jeevan 2026-12-21)."""
    body = await request.json()
    run = str(body.get("run", ""))[:40]
    # Several screens post (the presenter's, a late-opened tab, the E2E browser). Merge, never overwrite (2026-12-23: a tab opened
    # mid-run saw every earlier step already done and replaced the live-measured times with 0 s). Per step: a step this screen
    # watched go live ('seen') beats one it only found already done; keep the earliest start and the earliest end.
    old = {}
    try:
        r = q(f"SELECT value FROM {CORE}.GD_CONSOLE_FACTS WHERE key = 'step_timings'")
        prev = json.loads(r[0]["VALUE"]) if r and r[0]["VALUE"] else {}
        if prev.get("run") == run:
            old = {x["step"]: x for x in prev.get("steps", [])}
    except Exception:
        old = {}
    for x in body.get("steps", [])[:80]:
        k, o = x.get("step"), old.get(x.get("step"))
        if not o or (x.get("seen") and not o.get("seen")) or (not x.get("end") and o.get("end") and not o.get("seen")):
            # the last case: a screen that found the step "done" just after the reset (stale) loses to one timing it open
            old[k] = x
        elif x.get("seen") == o.get("seen"):
            st = min(o.get("start") or 9e15, x.get("start") or 9e15)
            ends = [e for e in (o.get("end"), x.get("end")) if e]
            en = min(ends) if ends else None
            old[k] = {**o, "start": st, "end": en, "done": bool(en), "secs": round(((en or time.time() * 1000) - st) / 1000)}
        if x.get("label") and k in old:
            old[k]["label"] = x["label"]  # the step's latest wording (its key is stable)
    steps = sorted(old.values(), key=lambda x: x.get("start") or 0)
    v = json.dumps({"run": run, "steps": steps[:120]})[:60000]
    q(f"MERGE INTO {CORE}.GD_CONSOLE_FACTS t USING (SELECT 'step_timings' k, %s v) s ON t.key = s.k "
      "WHEN MATCHED THEN UPDATE SET value = s.v, updated_ts = CURRENT_TIMESTAMP()::TIMESTAMP_NTZ "
      "WHEN NOT MATCHED THEN INSERT (key, value) VALUES (s.k, s.v)", (v,))
    return {"ok": True}


@app.get("/")
def index():
    """Exec story (default): the guided Goal-Driven Enterprise story, driven by live demo state."""
    return FileResponse(STATIC / "exec.html", headers={"Cache-Control": "no-store"})


@app.get("/console")
def console():
    """The original presenter console, kept as a backup."""
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/notes")
def notes():
    return FileResponse(STATIC / "notes.html", headers={"Cache-Control": "no-store"})


@app.middleware("http")
async def no_stale_code(request: Request, call_next):
    """JS/CSS must revalidate on every load: a cached exec.js kept showing the pre-fix reset screen after a redeploy (2026-12-22)."""
    resp = await call_next(request)
    if request.url.path.startswith("/static/") and request.url.path.endswith((".js", ".css", ".html")):
        resp.headers["Cache-Control"] = "no-cache"
    return resp


app.mount("/static", StaticFiles(directory=STATIC), name="static")
