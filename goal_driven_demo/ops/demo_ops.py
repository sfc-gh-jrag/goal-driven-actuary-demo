#!/usr/bin/env python3
"""Goal-Driven Actuary demo v1.1: reset to Day 0, verify, and preflight.

  demo_ops.py reset [--yes]   dry run unless --yes; ends with verify
  demo_ops.py verify          PASS/FAIL table (exit 1 on any FAIL)
  demo_ops.py preflight       readiness checks before presenting
  v1.2 acts (called by the bots, or by hand):
  demo_ops.py dq-incident             Data Quality: detect B-DUP-0917, open the Jira data incident (prints key)
  demo_ops.py remediate <KEY> [who]   Data Quality, after approval: GD_SP_REMEDIATE_BATCH, comment + resolve KEY
  demo_ops.py fixit-pr <KEY>          Fix-it: rebuild the fix branch from tag demo-fix, open the PR (prints URL)
  demo_ops.py release <PR>            Presenter shortcut: approve + merge PR, start the PROD deploy, wait
  demo_ops.py replay                  Replay B-DUP-0917 into INTAKE.CLAIMS_INBOX (after the fix: all rejected)
  v2 presenter console (two-part story):
  demo_ops.py console-agent [--once]  laptop agent for the console: runs queued pickup / merge PR / reset, keeps links current
  demo_ops.py monitor-setup           after the UM policy is ACTIVE: post the 40/75/90 realization monitor, mark Part 2 met
  demo_ops.py console-fact <key> <value> [url]   bots record a console link (e.g. review_draft)
  demo_ops.py say <channel> <thread_ts|-> <text>   Post as the Slack app, only in the three demo channels
                                      (for bot turns started from a task, which have no Slack tool)
  scene 0, goals only after approval (v1.3):
  demo_ops.py goal-proposals [meeting]          CoS, after [Kickoff]: one [Goal proposal] post per goal in #demo-gd-approvals
  demo_ops.py goal-spec <G> <who> <reply_ts> [adjust text]   CoS, after approve/adjust: the exact goal_manage create args
  demo_ops.py goal-ack <G> <approve|adjust|reject> <reply_ts> [goal_id] [who]   CoS: record + thread ack
  demo_ops.py goals                              list the CoS demo goals and proposal state
  demo_ops.py goal-check                         CoS on a heartbeat wake: start a check on each live demo goal

Scope guards (hard-coded on purpose):
  Goals  only goals owned by gd-demo-chief-of-staff (Day 0 = none; they exist only after approval)
  Slack  only the three #demo-gd-* channels below
  Jira   only COCD issues labelled gd-demo, never PROTECTED_JIRA
  Tasks  only tasks in the demo projects created by a gd-* bot or the watcher ("[GD run]")
  Drive  only run-created memos in the demo folder; the seed files are never modified
Secrets are read at call time and never printed.
"""
import json, os, subprocess, sys, time, tomllib, urllib.parse, urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gd_mcp  # noqa: E402

gd_mcp.SUFFIX["drive"] = "/default/n-google-drive/mcp"

CONN = os.environ.get("CONN", "hcls_demo")
APP = "https://fhb4ovyg-sfsenorthamerica-hcls-demo.snowflakecomputing.app"
SNOWBOTS = os.environ.get("SNOWBOTS_URL", "http://localhost:8787")
STATE = os.path.join(HERE, "..", ".demo_state")

SLACK_CHANNELS = {"C0CSRM36PK9": "#demo-gd-actuary-office", "C0CSRM35MSB": "#demo-gd-approvals",
                  "C0CU1DXBHGQ": "#demo-gd-cdao-office"}
SLACK_MARKER = "[GD Day 0] Demo reset"
JIRA_CLOUD = "6020aaef-9082-4a4e-a21a-d47b98ba3ddc"
PROTECTED_JIRA = {"COCD-8", "COCD-9"}   # epic + the standing fixture the watcher comments on
JIRA_RUN_JQL = 'project = COCD AND labels = "gd-demo" AND key NOT IN (COCD-8, COCD-9)'
TASK_PROJECTS = {"Goal-Driven Actuary Demo", "Goal_Driven_Healthcare_Demo"}
GD_BOTS = ["gd-demo-chief-of-staff", "gd-data-quality-lineage", "gd-trend-analyst", "gd-reserving",
           "gd-finops", "gd-fixit-engineer"]
DRIVE_FOLDER = "1fqfKsV2enuK8Rbu95-7ABr_IOrRTtiwo"
DRIVE_SEEDS = {  # id -> name; modifiedTime at seeding (2026-12-17)
    "15h0AN1x2LDFowMp4bfigrba4EpPQteQ4-M5ahxRSZ9c": "GD Completion Factors",
    "1DweEE7Bcifv3jQ0smmS5LPN5G03l3t2SmXGq2cLoRtk": "GD 2027 MA Bid Workbook",
    "19WGJqygNUk5yMPTBkiD9pdoT2qKc2Tbfz6H2Vdu75cQ": "GD Actuarial Memo Template",
}
DRIVE_SEED_MTIME = "2026-12-17T13:16:55Z"
DAY0 = {"clock": "2027-01-05", "mlr": 86.83}
# v1.2 code-fix path. main's intake code and DCM PROD are reset to tag demo-baseline (buggy: no duplicate
# guard); the Fix-it PR branch is rebuilt each run from tag demo-fix. main only moves forward by a normal
# "Demo reset" commit, never a force-push. Those automated commits (reset, Fix-it bot) are unsigned on purpose:
# they run unattended and are not Jeevan's own commits, so they don't use his hardware signing key.
REPO_DIR = os.path.abspath(os.path.join(HERE, "..", ".."))
GH_REPO = "sfc-gh-jrag/goal-driven-actuary-demo"
FIX_BRANCH = "fix/intake-reject-duplicate-claim-lines"
BASELINE_TAG, FIX_TAG = "demo-baseline", "demo-fix"
INTAKE_SRC = "intake_dcm/sources"
DCM_PROD = "GOAL_DRIVEN_DEMO.CICD.GD_INTAKE"
GUARD_TEXT = "Rejected at intake"   # present in LOAD_INBOX_BATCH only once the fix is deployed
DUP_BATCH = "B-DUP-0917"
# v1.3 scene 0: Day 0 has NO SnowBots goals for the CoS. They are created only after the owner approves a
# [Goal proposal] in #demo-gd-approvals. The fingerprint heartbeat routine stays enabled at Day 0.
GOAL_BOT = "gd-demo-chief-of-staff"
PROPOSALS_FILE = os.path.join(HERE, "..", "zoom_pickup", "goal_proposals.json")
PROPOSAL_TAG = "[Goal proposal]"
APPROVALS_CH = "C0CSRM35MSB"
# The check routine passes only its TITLE to the woken turn ('Check "<title>" changed' + before/now), so the
# title carries the instruction. Reset restores it, keeps it enabled and runs it once so its baseline is Day 0.
HEARTBEAT = "goal-driven-demo-heartbeat-watch-cdao-chief-actu"
HEARTBEAT_TITLE = ("GD heartbeat. Scorecard breached: run the goal plan (gd-goal-steward) now for the live approved "
                   "[GD demo] goals (demo_ops.py goals, then goal-check, then plan + delegate). Recovered to on_track: "
                   "verify and close. No live goals: end silently")


# ---------- helpers ----------
def sq(sql):
    r = subprocess.run(["snow", "sql", "-c", CONN, "--format", "json", "-q", sql], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip()[-400:])
    out = json.loads(r.stdout or "[]")
    return out[-1] if out and isinstance(out[0], list) else out


def val(sql):
    rows = sq(sql)
    return list(rows[0].values())[0] if rows else None


def pat():
    return tomllib.load(open(os.path.expanduser("~/.snowflake/connections.toml"), "rb"))[CONN]["token"]


def http(method, url, headers=None, body=None, timeout=60):
    data = json.dumps(body).encode() if body is not None else None
    h = {"Content-Type": "application/json", **(headers or {})}
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode()
            return r.status, (json.loads(raw) if raw.strip().startswith(("{", "[")) else raw)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:300]


def app(method, path, body=None):
    return http(method, APP + path, {"Authorization": f'Snowflake Token="{pat()}"'}, body, timeout=90)


def slack_cfg():
    return json.load(open(os.path.expanduser("~/.snowflake/bots/channels/slack.json")))


def slack(method, token=None, **params):
    token = token or slack_cfg()["botToken"]
    req = urllib.request.Request("https://slack.com/api/" + method, data=urllib.parse.urlencode(params).encode(),
                                 headers={"Authorization": "Bearer " + token})
    for _ in range(5):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(int(e.headers.get("Retry-After", "3")))
    return {"ok": False, "error": "rate_limited"}


def slack_user_token():
    t = os.environ.get("SLACK_USER_TOKEN")
    p = os.path.expanduser("~/.config/gd-demo/slack_user_token")
    if not t and os.path.exists(p):
        t = open(p).read().strip()
    return t or None


def channel_messages(ch, oldest="0"):
    """Slack returns ok with NO messages when `oldest` has more than 6 decimals (str(time.time()) often gives 7):
    that silently hid posts from the watcher, reset and E2E (found 2026-12-20). Always send 6 decimals."""
    o = float(oldest or 0)
    return _channel_messages(ch, f"{o:.6f}" if o > 0 else "0")


def _channel_messages(ch, oldest="0"):
    out, cursor = [], None
    while True:
        p = {"channel": ch, "limit": 200, "oldest": oldest}
        if cursor:
            p["cursor"] = cursor
        r = slack("conversations.history", **p)
        if not r.get("ok"):
            raise RuntimeError(f"slack history {ch}: {r.get('error')}")
        out += r["messages"]
        cursor = (r.get("response_metadata") or {}).get("next_cursor")
        if not cursor:
            return out


def thread_replies(ch, ts):
    r = slack("conversations.replies", channel=ch, ts=ts, limit=200)
    return [m for m in r.get("messages", []) if m.get("ts") != ts]


def jira(tool, args):
    return json.loads(gd_mcp.call("atlassian", tool, {"cloudId": JIRA_CLOUD, **args}))


def jira_issues(jql):
    r = jira("searchJiraIssuesUsingJql", {"jql": jql, "fields": ["summary", "status", "labels", "issuetype"],
                                          "maxResults": 100})
    return r.get("issues", [])


def tasks():
    return http("GET", SNOWBOTS + "/tasks")[1]["tasks"]


def run_tasks():
    return [t for t in tasks() if (t.get("project") or "") in TASK_PROJECTS and t.get("status") != "archived"
            and (str(t.get("createdBy", "")).startswith("bot:gd-") or t["title"].startswith("[GD run]"))]


def clean_name(n):
    return n.replace("«untrusted-data»", "").split("«/untrusted-data»")[0].strip()


def drive_run_docs():
    q = f"'{DRIVE_FOLDER}' in parents and name contains 'GD Actuarial Memo' and trashed=false"
    files = json.loads(gd_mcp.call("drive", "search_drive_files", {"q": q, "maxResults": 100}))["files"]
    return [dict(f, name=clean_name(f["name"])) for f in files
            if f["id"] not in DRIVE_SEEDS and "Template" not in clean_name(f["name"])]


def drive_seed_state():
    out = {}
    for fid, n in DRIVE_SEEDS.items():
        f = json.loads(gd_mcp.call("drive", "get_file", {"fileId": fid}))
        f = f.get("file", f)
        out[n] = (f.get("modifiedTime", ""), f.get("trashed", False))
    return out


def save_state(name, obj):
    os.makedirs(STATE, exist_ok=True)
    json.dump(obj, open(os.path.join(STATE, name), "w"), indent=1)


def load_state(name, default=None):
    p = os.path.join(STATE, name)
    return json.load(open(p)) if os.path.exists(p) else default


def mirror_counts():
    r = sq("SELECT (SELECT COUNT(*) FROM GD_OPS_MIRROR.OPS.RECOMMENDED_ACTIONS) a, "
           "(SELECT COUNT(*) FROM GD_OPS_MIRROR.OPS.UM_POLICIES) p")[0]
    return int(r["A"]), int(r["P"])


def git(*a, cwd=None, check=True):
    r = subprocess.run(["git", *a], cwd=cwd or REPO_DIR, capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(a)}: {(r.stderr or r.stdout).strip()[-300:]}")
    return r.stdout.strip()


def gh_env():
    # gh reuses the GitHub credential git already has in the keychain; the token is never printed.
    if not os.environ.get("GH_TOKEN"):
        r = subprocess.run(["git", "credential", "fill"], input="protocol=https\nhost=github.com\n\n",
                           capture_output=True, text=True)
        tok = next((l[9:] for l in r.stdout.splitlines() if l.startswith("password=")), "")
        if not tok:
            raise RuntimeError("no GitHub credential in the git keychain helper")
        os.environ["GH_TOKEN"] = tok
    return os.environ


def gh(*a, check=True):
    exe = next((p for p in (os.path.expanduser("~/bin/gh"), "/opt/homebrew/bin/gh", "/usr/local/bin/gh")
                if os.path.exists(p)), "gh")
    r = subprocess.run([exe, *a], capture_output=True, text=True, env=gh_env())
    if check and r.returncode:
        raise RuntimeError(f"gh {' '.join(a[:3])}: {(r.stderr or r.stdout).strip()[-300:]}")
    return r.stdout.strip()


def gh_json(*a):
    out = gh(*a)
    return json.loads(out) if out else None


def open_fix_prs():
    return gh_json("pr", "list", "-R", GH_REPO, "--state", "open", "--head", FIX_BRANCH,
                   "--json", "number,url,title") or []


def fix_branch_exists():
    return bool(git("ls-remote", "--heads", "origin", FIX_BRANCH))


def main_intake_is_baseline():
    git("fetch", "-q", "--tags", "origin", "main")
    return subprocess.run(["git", "diff", "--quiet", BASELINE_TAG, "origin/main", "--", INTAKE_SRC],
                          cwd=REPO_DIR).returncode == 0


def prod_proc_ddl():
    return val("SELECT GET_DDL('PROCEDURE','GOAL_DRIVEN_DEMO.INTAKE.LOAD_INBOX_BATCH(VARCHAR)')") or ""


def prod_deployments():
    return sorted(sq(f"SHOW DEPLOYMENTS IN DCM PROJECT {DCM_PROD}"), key=lambda x: x["created_on"])


def last_deployment():
    d = prod_deployments()
    return (d[-1].get("alias") or d[-1]["name"]) if d else None


def dcm_from_tag(tag, cmd, label=None):
    """Run snow dcm plan/deploy for PROD from the intake_dcm tree of a git tag (in a temp dir)."""
    import tempfile
    tmp = tempfile.mkdtemp(prefix="gd-dcm-")
    a = subprocess.run(f"git archive {tag} intake_dcm | tar -x -C '{tmp}'", shell=True, cwd=REPO_DIR,
                       capture_output=True, text=True)
    if a.returncode:
        raise RuntimeError("git archive: " + a.stderr[-200:])
    args = ["snow", "dcm", cmd, DCM_PROD, "--target", "PROD", "-c", CONN, "--role", "GD_DCM_PROD"]
    if label:
        args += ["--" + "alias", label]
    r = subprocess.run(args, cwd=os.path.join(tmp, "intake_dcm"), capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"snow dcm {cmd}: {(r.stderr or r.stdout).strip()[-400:]}")
    return r.stdout


def step(title):
    print(f"\n== {title}", flush=True)


# ---------- goals (scene 0) ----------
def demo_goals(archived=False):
    _, r = http("GET", SNOWBOTS + f"/goals?botId={GOAL_BOT}" + ("&archived=1" if archived else ""))
    return [g for g in r.get("goals", []) if g.get("botId") == GOAL_BOT]


def proposals():
    return {g["key"]: g for g in json.load(open(PROPOSALS_FILE))["goals"]}


def goal_proposals(meeting=None):
    """Post one [Goal proposal] per goal in #demo-gd-approvals and record their ts. Idempotent per Day 0."""
    spec = json.load(open(PROPOSALS_FILE))
    st = load_state("goal_proposals.json", {"posts": {}})
    meeting = meeting or spec["source_meeting"]
    out = {}
    for g in spec["goals"]:
        if g["key"] in st["posts"]:
            out[g["key"]] = st["posts"][g["key"]]["ts"]; continue
        # Slack style guide (Jeevan 2026-12-18): business point first, traced to the notes line, one ask, signed by role.
        # The text must still start with PROPOSAL_TAG: the watcher keys on it.
        text = (f"{PROPOSAL_TAG} {g['key']}: *{g['headline']}*\n{g['slack']}\n"
                "Nothing is watching this yet; it starts the moment you approve it here.\n"
                "<@U06SVUSNE72> *Reply approve, adjust <change> or hold.* \u2014 Chief of Staff")
        r = slack("chat.postMessage", channel=APPROVALS_CH, text=text)
        if not r.get("ok"):
            raise SystemExit(f"post {g['key']}: {r.get('error')}")
        st["posts"][g["key"]] = {"ts": r["ts"], "status": "PROPOSED", "meeting": meeting,
                                 "posted_at": datetime.now(timezone.utc).isoformat()}
        out[g["key"]] = r["ts"]
    save_state("goal_proposals.json", st)
    print(json.dumps({"channel": APPROVALS_CH, "proposals": out, "goals_now": len(demo_goals())}))
    return 0


def proposal_key_for(ts):
    for k, v in load_state("goal_proposals.json", {"posts": {}})["posts"].items():
        if v["ts"] == ts:
            return k


def goal_spec(key, who, reply_ts, adjust=None):
    """Exact args for snowbots_goal_manage action=create, with the approval recorded in the goal."""
    g = proposals()[key]
    st = load_state("goal_proposals.json", {"posts": {}})["posts"].get(key, {})
    at = datetime.fromtimestamp(float(reply_ts), timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ") if reply_ts else "?"
    target = g["target"] + (f". Owner adjustment: {adjust}" if adjust else "")
    approval = (f"Approved by {who} in #demo-gd-approvals (reply ts {reply_ts}, {at}) on [Goal proposal] "
                f"{st.get('ts', '?')}; source meeting: {st.get('meeting', 'Q1 MA Pricing Review')}.")
    print(json.dumps({
        "action": "create", "type": "maintain", "title": g["title"], "cadence": g["cadence"],
        "intent": f"{g['owner']} goal from the {st.get('meeting', 'Q1 MA Pricing Review')}: {target}. {approval}",
        "criteria": f"Target: {target}. Guardrails: {g['guardrails']}. Owner: {g['owner']}. Bots: {g['bots']}. {approval}",
        "strategy": ("Read GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT (snow sql -c hcls_demo, warehouse GOAL_DRIVEN_DEMO_WH) "
                     "for this goal's metric only (ord 1 MLR; outpatient PMPM may be cited as a driver, never as a goal status) and report the outcome (baseline / unchanged / changed / attention / achieved) "
                     "with the values. Do not post in Slack and do not create tasks from a goal check: the Chief of Staff's "
                     "fingerprint heartbeat runs the plan (skill gd-goal-steward). Respect the guardrails above."),
    }, indent=1))
    return 0


def goal_ack(key, verb, reply_ts, goal_id=None, who="Jeevan"):
    st = load_state("goal_proposals.json", {"posts": {}})
    p = st["posts"].get(key)
    if not p:
        raise SystemExit(f"no [Goal proposal] {key} posted since the last reset")
    verb = verb.lower()
    if verb in ("approve", "adjust"):
        live = {g["id"]: g for g in demo_goals()}
        if not goal_id or goal_id not in live:
            raise SystemExit(f"goal {goal_id} is not live for {GOAL_BOT}; create it first (goal-spec), then ack")
        short = proposals()[key].get("short", key)
        text = (f"[CoS] Approved{' with your change' if verb == 'adjust' else ''}, so the {short} is live. "
                "We check it every weekday at 9:00 and the moment the numbers move. \u2014 Chief of Staff")
        p.update(status="LIVE", goal_id=goal_id, approved_by=who, reply_ts=reply_ts, verb=verb,
                 approved_at=datetime.now(timezone.utc).isoformat())
    elif verb == "reject":
        text = "[CoS] On hold, so we have not started this goal. \u2014 Chief of Staff"
        p.update(status="REJECTED", reply_ts=reply_ts)
    else:
        raise SystemExit("verb must be approve, adjust or reject")
    r = slack("chat.postMessage", channel=APPROVALS_CH, thread_ts=p["ts"], text=text)
    save_state("goal_proposals.json", st)
    print(json.dumps({"ok": r.get("ok"), "ack_ts": r.get("ts"), "key": key, "status": p["status"], "goal_id": goal_id}))
    return 0 if r.get("ok") else 1


def goals_cmd():
    print(json.dumps({"goals": [{"id": g["id"], "title": g["title"], "status": g["status"]} for g in demo_goals()],
                      "proposals": load_state("goal_proposals.json", {"posts": {}})["posts"]}, indent=1))
    return 0


def heartbeat():
    _, r = http("GET", SNOWBOTS + f"/bots/{GOAL_BOT}/routines")
    return next((x for x in r.get("routines", []) if x["name"] == HEARTBEAT), None)


def heartbeat_day0(execute):
    """Restore the heartbeat title + enabled, then run it once so its baseline is the Day-0 fingerprint."""
    hb = heartbeat()
    if not hb:
        raise SystemExit(f"heartbeat routine {HEARTBEAT} missing: recreate it (RUNBOOK 'Goal precheck')")
    fp = val("SELECT fingerprint FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_FINGERPRINT")
    base = (hb.get("checkState") or {}).get("summary", "")
    print(f"   {HEARTBEAT}: {'enabled' if hb.get('enabled') else 'DISABLED'}, title {'ok' if hb['title'] == HEARTBEAT_TITLE else 'OUTDATED'}, "
          f"baseline {'= Day 0' if fp in base else 'stale'} ({fp})")
    if not execute:
        return
    if hb["title"] != HEARTBEAT_TITLE or not hb.get("enabled"):
        http("PATCH", SNOWBOTS + f"/bots/{GOAL_BOT}/routines/{HEARTBEAT}", body={"title": HEARTBEAT_TITLE, "enabled": True})
    if fp not in base:  # a run on the Day-0 fingerprint; with no goals the CoS ends silently
        c, r = http("POST", SNOWBOTS + f"/bots/{GOAL_BOT}/routines/{HEARTBEAT}/run", body={})
        t0 = time.time()
        while time.time() - t0 < 300 and fp not in ((heartbeat() or {}).get("checkState") or {}).get("summary", ""):
            time.sleep(5)
        print(f"   heartbeat baseline run: HTTP {c}, baseline now {'Day 0' if fp in ((heartbeat() or {}).get('checkState') or {}).get('summary', '') else 'NOT updated'}")


def goal_check():
    """Heartbeat wake: start a check on each live demo goal, so every goal records the change itself."""
    live = [g for g in demo_goals() if g["status"] == "active"]
    res = []
    for g in live:
        c, r = http("POST", SNOWBOTS + f"/goals/{g['id']}/check")
        res.append({"id": g["id"], "title": g["title"][:60], "http": c})
    print(json.dumps({"live_goals": len(live), "checks": res}))
    return 0


# ---------- reset ----------
# Same definition as sql/07_scorecard.sql: MLR status only, so no other metric can wake the bot (MLR-only demo).
FINGERPRINT_VIEW_SQL = (
    "CREATE OR REPLACE VIEW GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_FINGERPRINT AS "
    "SELECT (SELECT LISTAGG(status, '|') WITHIN GROUP (ORDER BY ord) FROM GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT WHERE ord = 1) "
    "|| '#' || COALESCE((SELECT MAX(event_id) FROM GOAL_DRIVEN_DEMO.CORE.GD_SIM_EVENTS)::STRING, '0') fingerprint")
RUN_LOCK = os.path.join(STATE, "run.lock")


def run_lock(holder):
    """One demo-wide lock: a reset (--yes) and a live E2E test never run at the same time (Snowy 2026-12-18).
    Non-blocking: returns the open lock file (keep it referenced for the run), or exits with who holds it."""
    import fcntl
    os.makedirs(STATE, exist_ok=True)
    f = open(RUN_LOCK, "a+")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        f.seek(0)
        raise SystemExit(f"refused: the demo is busy ({f.read().strip() or 'another run'}). Wait for it to finish.")
    f.seek(0); f.truncate()
    f.write(f"{holder}, pid {os.getpid()}, since {datetime.now(timezone.utc):%Y-%m-%d %H:%M:%SZ}"); f.flush()
    return f


def reset(execute):
    mode = "EXECUTE" if execute else "DRY RUN (pass --yes to execute)"
    print(f"Goal-Driven Actuary demo reset: {mode}")
    errors = []

    def guard(name, fn):
        try:
            fn()
        except SystemExit as e:
            errors.append(f"{name}: {e}"); print(f"   ERROR {e}")
        except Exception as e:  # keep going: every other item still resets
            errors.append(f"{name}: {e}"); print(f"   ERROR {e}")

    def quiesce():
        # A bot still finishing the last run (e.g. 'UM accepted: activate + monitor') would see the fresh Day-0 numbers
        # and post into the clean channels after the marker (2026-12-20). Wait for in-flight demo tasks first.
        step("0. Wait for demo bots to finish in-flight work")
        t0 = time.time()
        while True:
            busy = [t for t in run_tasks() if t.get("working") or t.get("status") == "running"]
            if not busy or not execute:
                print(f"   {len(busy)} demo task(s) working" + ("" if busy else ", quiet") + f" after {int(time.time() - t0)}s")
                break
            if time.time() - t0 > 600:
                print(f"   still working after 600s, continuing: {[t['title'][:50] for t in busy]}")
                break
            time.sleep(15)
        # Restoring Day 0 moves MLR 88.66 -> 86.83; with last run's goal still live the heartbeat reads that as
        # "recovered" and posts 'Goal met' after the Slack clear (2026-12-20). Pause it and drop the goals first;
        # step 9 (heartbeat_day0) turns it back on and takes the Day-0 baseline.
        if execute:
            c, _ = http("PATCH", SNOWBOTS + f"/bots/{GOAL_BOT}/routines/{HEARTBEAT}", body={"enabled": False})
            print(f"   heartbeat paused: HTTP {c}")
            for g in demo_goals(archived=True):
                c, _ = http("DELETE", SNOWBOTS + "/goals/" + g["id"])
                print(f"   deleted goal {g['id']} early: HTTP {c}")

    def sim():
        step("1. Simulation (GD_SIM_RESET)")
        fp_ok = "ord = 1)" in val("SELECT GET_DDL('VIEW', 'GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_FINGERPRINT')")
        print(f"   fingerprint view: {'MLR-only (ord 1)' if fp_ok else 'not MLR-only: will be replaced with the MLR-only view'}")
        if execute and not fp_ok:  # MLR-only demo: before the Day-0 heartbeat baseline, so the new format is the baseline
            sq(FINGERPRINT_VIEW_SQL); sq(f"GRANT SELECT ON VIEW {CORE}.GD_V_GOAL_FINGERPRINT TO ROLE PUBLIC")
        print("   now:", val("SELECT fingerprint FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_FINGERPRINT"),
              "| clock", val("SELECT current_sim_date FROM GOAL_DRIVEN_DEMO.CORE.GD_V_SIM_CONTEXT"),
              "| options", val("SELECT COUNT(*) FROM GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS"))
        if execute:
            print("  ", val("CALL GOAL_DRIVEN_DEMO.CORE.GD_SIM_RESET()"))

    def ops():
        step("2. Plan Operations (POST /api/demo/reset) and mirror")
        _, acts = app("GET", "/api/actions"); _, pols = app("GET", "/api/policies")
        print(f"   now: {len(acts)} actions, {len(pols)} policies in Postgres; mirror {mirror_counts()}")
        if execute:
            c, r = app("POST", "/api/demo/reset")
            if c != 200 or not (isinstance(r, dict) and r.get("ok")):
                raise RuntimeError(f"ops reset HTTP {c}: {r}")
            t0 = time.time()
            while mirror_counts() != (0, 0):
                if time.time() - t0 > 300:
                    raise RuntimeError("mirror not empty after 300s")
                time.sleep(10)
            print(f"   ops reset ok; mirror empty after {int(time.time() - t0)}s")

    def slack_clear():
        step("3. Slack demo channels (only " + ", ".join(SLACK_CHANNELS.values()) + ")")
        cfg = slack_cfg(); bot_uid = cfg["botUserId"]; utok = slack_user_token()
        for ch, name in SLACK_CHANNELS.items():
            msgs = channel_messages(ch)
            todo = []
            for m in msgs:
                if m.get("subtype") in ("channel_join", "channel_purpose", "channel_topic"):
                    continue  # system messages cannot be deleted
                todo.append(m)
                if m.get("reply_count"):
                    todo += thread_replies(ch, m["ts"])
            own = [m for m in todo if m.get("user") == bot_uid or m.get("bot_id")]
            user = [m for m in todo if m not in own]
            print(f"   {name}: {len(todo)} messages ({len(own)} by the Slack app, {len(user)} by users)")
            if not execute:
                continue
            for m in sorted(own, key=lambda m: m["ts"], reverse=True):
                r = slack("chat.delete", channel=ch, ts=m["ts"])
                if not r.get("ok") and r.get("error") != "message_not_found":
                    print("   app delete", m["ts"], r.get("error"))
            if utok:
                bad = 0
                for m in sorted(user, key=lambda m: m["ts"], reverse=True):
                    r = slack("chat.delete", token=utok, channel=ch, ts=m["ts"])
                    bad += not r.get("ok") and r.get("error") != "message_not_found"
                if bad:
                    print(f"   {bad} user messages not deleted (user token lacks chat:write or not the author)")
            elif user:
                print(f"   {len(user)} user-authored messages kept: the Slack app token can only delete its own "
                      "messages. Fix: save a Slack *user* token (chat:write, channels:history) to "
                      "~/.config/gd-demo/slack_user_token. A Day-0 marker separates the next run.")
            r = slack("chat.postMessage", channel=ch,
                      text=f"{SLACK_MARKER} {datetime.now(timezone.utc):%Y-%m-%d %H:%M}Z. Messages above are from "
                           "earlier runs (synthetic data).")
            if not r.get("ok"):
                raise RuntimeError(f"marker post {name}: {r.get('error')}")

    def jira_clean():
        step("4. Jira COCD (label gd-demo, protected " + ", ".join(sorted(PROTECTED_JIRA)) + ")")
        for i in jira_issues(JIRA_RUN_JQL):
            k, f = i["key"], i["fields"]
            assert k not in PROTECTED_JIRA
            print(f"   {k} [{f['status']['name']}] {f['summary'][:70]} -> close + relabel gd-demo-archived")
            if not execute:
                continue
            # The Jira MCP exposes no delete: close the issue and drop the gd-demo label instead.
            tr = jira("getTransitionsForJiraIssue", {"issueIdOrKey": k}).get("transitions", [])
            done = next((t for t in tr if t["to"]["statusCategory"]["key"] == "done"), None)
            if done and f["status"]["statusCategory"]["key"] != "done":
                jira("transitionJiraIssue", {"issueIdOrKey": k, "transition": {"id": done["id"]}})
            labels = [l for l in f["labels"] if l != "gd-demo"] + ["gd-demo-archived"]
            jira("editJiraIssue", {"issueIdOrKey": k, "fields": {"labels": labels}})
        for k in sorted(PROTECTED_JIRA):
            i = jira("getJiraIssue", {"issueIdOrKey": k, "fields": ["status"]})
            st = i["fields"]["status"]
            print(f"   {k} protected, status {st['name']}")
            if execute and k == "COCD-9" and st["statusCategory"]["key"] != "new":
                tr = jira("getTransitionsForJiraIssue", {"issueIdOrKey": k}).get("transitions", [])
                todo = next((t for t in tr if t["to"]["statusCategory"]["key"] == "new"), None)
                if todo:
                    jira("transitionJiraIssue", {"issueIdOrKey": k, "transition": {"id": todo["id"]}})
                    print("   COCD-9 reopened to", todo["to"]["name"])

    def task_clean():
        step("5. SnowBots task board (" + ", ".join(sorted(TASK_PROJECTS)) + "; created by gd-* bots or the watcher)")
        for t in run_tasks():
            busy = t.get("working") or t.get("status") == "running"
            print(f"   {t['id'][:13]} [{t['status']}] {t['createdBy']}: {t['title'][:60]}" + (" (working: skipped)" if busy else ""))
            if execute and not busy:
                c, r = http("DELETE", SNOWBOTS + "/tasks/" + t["id"])
                if c != 200:
                    print("   delete failed", c, r)

    def drive_clean():
        step("6. Google Drive (run-created memos in the demo folder; seeds untouched)")
        for f in drive_run_docs():
            print(f"   trash {f['name']} ({f['id']}, created {f['createdTime']})")
            if execute:
                gd_mcp.call("drive", "trash_file", {"fileId": f["id"]})
        for n, (mt, tr) in drive_seed_state().items():
            print(f"   seed {n}: modified {mt}{' TRASHED' if tr else ''}")

    def v12():
        step("7. v1.2 duplicate-claims story (remediation log, intake inbox, GitHub PR/branch/main, DCM PROD)")
        n = int(val("SELECT COUNT(*) FROM GOAL_DRIVEN_DEMO.INTAKE.CLAIMS_INBOX"))
        nr = int(val("SELECT COUNT(*) FROM GOAL_DRIVEN_DEMO.CORE.GD_AUDIT_LOG WHERE action = 'REMEDIATE_BATCH'"))
        print(f"   INTAKE.CLAIMS_INBOX rows: {n}; REMEDIATE_BATCH audit rows: {nr}")
        if execute and n:
            sq("DELETE FROM GOAL_DRIVEN_DEMO.INTAKE.CLAIMS_INBOX")
        if execute and nr:
            sq("DELETE FROM GOAL_DRIVEN_DEMO.CORE.GD_AUDIT_LOG WHERE action = 'REMEDIATE_BATCH'")
        for p in open_fix_prs():
            print(f"   close open demo PR #{p['number']} {p['title'][:60]}")
            if execute:
                gh("pr", "close", str(p["number"]), "-R", GH_REPO, "--comment",
                   "Demo reset: closed so the next run can open it again.")
        if fix_branch_exists():
            print(f"   delete branch {FIX_BRANCH}")
            if execute:
                git("push", "-q", "origin", "--delete", FIX_BRANCH)
        if main_intake_is_baseline():
            print(f"   main {INTAKE_SRC} = {BASELINE_TAG}")
        else:
            print(f"   main {INTAKE_SRC} differs from {BASELINE_TAG}: restore it with a normal commit on main (no force-push)")
            if execute:
                import tempfile
                wt = tempfile.mkdtemp(prefix="gd-main-")
                git("worktree", "add", "-q", "--detach", wt, "origin/main")
                try:
                    git("checkout", BASELINE_TAG, "--", INTAKE_SRC, cwd=wt)
                    git("-c", "commit.gpgsign=false", "-c", "user.name=GD demo reset", "-c", "user.email=jeevan.rag@snowflake.com", "commit", "-q",
                        "-m", f"Demo reset: restore baseline claims intake ({BASELINE_TAG})",
                        "-m", "The duplicate-claim-line guard comes back through the Fix-it PR in each demo run. "
                              "Only intake_dcm/sources is reverted.", cwd=wt)
                    git("push", "-q", "origin", "HEAD:main", cwd=wt)
                finally:
                    git("worktree", "remove", "--force", wt, check=False)
                ff = subprocess.run(["git", "merge", "-q", "--ff-only", "origin/main"], cwd=REPO_DIR,
                                    capture_output=True, text=True)
                print("   pushed; local main", "fast-forwarded" if not ff.returncode else "not fast-forwarded (git pull)")
        guard = GUARD_TEXT in prod_proc_ddl()
        last = last_deployment()
        print(f"   DCM PROD latest deployment {last}; LOAD_INBOX_BATCH {'HAS the fix' if guard else 'baseline (no guard)'}")
        if execute and (guard or not str(last).startswith("v0-baseline")):
            label = f"v0-baseline-reset-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}"
            dcm_from_tag(BASELINE_TAG, "deploy", label)
            print(f"   redeployed {BASELINE_TAG} to PROD as {label}")

    def goals():
        step("9. SnowBots goals owned by " + GOAL_BOT + " (Day 0 = none) and [Goal proposal] state")
        for g in demo_goals(archived=True):
            print(f"   delete goal {g['id']} [{g['status']}] {g['title'][:70]}")
            if execute:
                c, r = http("DELETE", SNOWBOTS + "/goals/" + g["id"])
                if c != 200:
                    print("   delete failed", c, r)
        if execute:
            save_state("goal_proposals.json", {"posts": {}})
        heartbeat_day0(execute)

    def watcher():
        step("8. Approvals watcher state")
        print("   mark every existing #demo-gd-approvals message as seen")
        if execute:
            save_state("watcher.json", {"seen_after": f"{time.time():.6f}", "handled": []})

    def console():
        step("10. v2 presenter console (GD_CONSOLE_COMMANDS history, GD_CONSOLE_FACTS links; config_* kept)")
        r = sq(f"SELECT (SELECT COUNT(*) FROM {CORE}.GD_CONSOLE_COMMANDS WHERE status <> 'RUNNING') c, "
               f"(SELECT COUNT(*) FROM {CORE}.GD_CONSOLE_FACTS WHERE key NOT LIKE 'config%') f")[0]
        print(f"   {r['C']} finished commands, {r['F']} facts")
        if execute:
            sq(f"DELETE FROM {CORE}.GD_CONSOLE_COMMANDS WHERE status <> 'RUNNING'")
            sq(f"DELETE FROM {CORE}.GD_CONSOLE_FACTS WHERE key NOT LIKE 'config%' AND key <> 'agent_heartbeat'")

    for name, fn in [("quiesce", quiesce), ("sim", sim), ("ops", ops), ("slack", slack_clear), ("jira", jira_clean),
                     ("tasks", task_clean), ("drive", drive_clean), ("v1.2", v12), ("watcher", watcher), ("goals", goals),
                     ("console", console)]:
        guard(name, fn)
    if execute:
        save_state("last_reset.json", {"at": datetime.now(timezone.utc).isoformat(), "errors": errors})
        return verify(errors)
    print("\nDry run only: nothing changed.")
    return 1 if errors else 0


# ---------- verify ----------
def verify(prior_errors=()):
    step("VERIFY: Day 0")
    rows = []

    def chk(item, fn):
        try:
            ok, detail = fn()
        except SystemExit as e:
            ok, detail = False, str(e)
        except Exception as e:
            ok, detail = False, f"error: {e}"
        rows.append((item, "PASS" if ok else "FAIL", detail))

    def c_sim():
        fp = val("SELECT fingerprint FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_FINGERPRINT")
        r = sq("SELECT (SELECT current_sim_date FROM GOAL_DRIVEN_DEMO.CORE.GD_V_SIM_CONTEXT) clk, "
               "(SELECT COUNT(*) FROM GOAL_DRIVEN_DEMO.CORE.GD_OPTIONS) opts, "
               "(SELECT COUNT(*) FROM GOAL_DRIVEN_DEMO.CORE.GD_QUARANTINE) q, "
               "(SELECT value FROM GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT WHERE ord=1) mlr")[0]
        # fingerprint view is MLR-only (one goal): "on_track#<n>"; the older 5-goal form is still accepted
        ok = (fp.split("#")[0].strip("|") and set(fp.split("#")[0].split("|")) == {"on_track"} and str(r["CLK"]) == DAY0["clock"]
              and int(r["OPTS"]) == 0 and int(r["Q"]) == 0 and abs(float(r["MLR"]) - DAY0["mlr"]) < 0.01)
        return ok, f"{fp}, clock {r['CLK']}, MLR {r['MLR']}, options {r['OPTS']}, quarantined {r['Q']}"

    def c_ops():
        _, a = app("GET", "/api/actions"); _, p = app("GET", "/api/policies"); _, c = app("GET", "/api/contracts")
        return len(a) == 0 and len(p) == 0 and len(c) > 0, f"{len(a)} actions, {len(p)} policies, {len(c)} contracts kept"

    def c_mirror():
        a, p = mirror_counts()
        return (a, p) == (0, 0), f"mirror actions {a}, policies {p}"

    def c_slack(ch):
        def f():
            msgs = channel_messages(ch)
            marks = [m for m in msgs if m.get("text", "").startswith(SLACK_MARKER)]
            if not msgs:
                return True, "empty"
            if not marks:
                return False, f"{len(msgs)} messages, no Day-0 marker"
            last = max(float(m["ts"]) for m in marks)
            newer = [m for m in msgs if float(m["ts"]) > last]
            old = len(msgs) - len(newer) - len(marks)
            return not newer, f"{len(newer)} after Day-0 marker" + (f"; {old} older user messages kept (needs user token)" if old else "")
        return f

    def c_jira():
        left = jira_issues(JIRA_RUN_JQL)
        prot = {k: jira("getJiraIssue", {"issueIdOrKey": k, "fields": ["status"]})["fields"]["status"]["name"]
                for k in sorted(PROTECTED_JIRA)}
        return not left, f"{len(left)} open run issues; protected {prot}"

    def c_tasks():
        t = run_tasks()
        return not t, f"{len(t)} demo-run tasks"

    def c_drive():
        docs = drive_run_docs(); seeds = drive_seed_state()
        changed = [n for n, (mt, tr) in seeds.items() if tr or mt > DRIVE_SEED_MTIME]
        return not docs and not changed, f"{len(docs)} run memos; seeds changed: {changed or 'none'}"

    def c_inbox():
        n = int(val("SELECT COUNT(*) FROM GOAL_DRIVEN_DEMO.INTAKE.CLAIMS_INBOX"))
        return n == 0, f"{n} rows"

    def c_dcm():
        last, guard = last_deployment(), GUARD_TEXT in prod_proc_ddl()
        return (str(last).startswith("v0-baseline") and not guard,
                f"latest PROD deployment {last}; LOAD_INBOX_BATCH {'HAS the fix' if guard else 'baseline'}")

    def c_remlog():
        r = sq("SELECT (SELECT COUNT(*) FROM GOAL_DRIVEN_DEMO.CORE.GD_AUDIT_LOG WHERE action='REMEDIATE_BATCH') a, "
               "(SELECT COUNT(*) FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS WHERE batch_id='B-DUP-0917') d, "
               "(SELECT COUNT(*) FROM GOAL_DRIVEN_DEMO.INFORMATION_SCHEMA.PROCEDURES WHERE procedure_schema='CORE' "
               "AND procedure_name='GD_SP_REMEDIATE_BATCH') p")[0]
        return (int(r["A"]) == 0 and int(r["D"]) == 0 and int(r["P"]) == 1,
                f"{r['A']} REMEDIATE_BATCH audit rows, {r['D']} B-DUP-0917 rows loaded, GD_SP_REMEDIATE_BATCH installed: {int(r['P']) == 1}")

    def c_jira_fix():
        arch = jira_issues('project = COCD AND labels = "gd-demo-archived" AND statusCategory != Done')
        return not arch, f"{len(arch)} archived run issues not Done"

    def c_pr():
        prs = open_fix_prs()
        return not prs, f"{len(prs)} open PRs from {FIX_BRANCH}" + (f" (#{prs[0]['number']})" if prs else "")

    def c_branch():
        e = fix_branch_exists()
        return not e, f"{FIX_BRANCH} {'EXISTS' if e else 'absent'}"

    def c_main():
        ok = main_intake_is_baseline()
        return ok, f"origin/main {INTAKE_SRC} {'=' if ok else 'differs from'} tag {BASELINE_TAG}"

    chk("Sim at Day 0", c_sim)
    chk("Plan Ops Postgres empty", c_ops)
    chk("Mirror GD_OPS_MIRROR empty", c_mirror)
    for ch, n in SLACK_CHANNELS.items():
        chk(f"Slack {n}", c_slack(ch))
    chk("Jira gd-demo run issues", c_jira)
    chk("SnowBots demo-run tasks", c_tasks)
    chk("Drive run memos / seeds", c_drive)
    chk("v1.2 INTAKE.CLAIMS_INBOX", c_inbox)
    chk("v1.2 DCM PROD baseline", c_dcm)
    chk("v1.2 remediation log cleared", c_remlog)
    chk("v1.2 Jira data-fix issues closed", c_jira_fix)
    chk("v1.2 no open demo PR", c_pr)
    chk("v1.2 no fix branch", c_branch)
    chk("v1.2 main intake = baseline", c_main)

    def c_goals():
        g = demo_goals(archived=True)
        st = load_state("goal_proposals.json", {"posts": {}})["posts"]
        return not g and not st, f"{len(g)} goals for {GOAL_BOT} (Day 0 = 0, created only after approval); {len(st)} proposals recorded"

    def c_heartbeat():
        hb = heartbeat()
        fp = val("SELECT fingerprint FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_FINGERPRINT")
        if not hb:
            return False, f"{HEARTBEAT} missing"
        ok_t, base = hb["title"] == HEARTBEAT_TITLE, fp in ((hb.get("checkState") or {}).get("summary", ""))
        return bool(hb.get("enabled")) and ok_t and base, (f"{'enabled' if hb.get('enabled') else 'DISABLED'}; wake text "
                f"{'starts the plan' if ok_t else 'OUTDATED'}; baseline {'= Day-0 ' + fp if base else 'not Day 0 (reset runs it once)'}")

    chk("v1.3 no demo goals before approval", c_goals)
    chk("v1.3 heartbeat: enabled, plan wake text, Day-0 baseline", c_heartbeat)
    return table(rows, prior_errors)


def table(rows, notes=()):
    w = max(len(r[0]) for r in rows)
    print(f"\n{'Item'.ljust(w)}  Result  Detail\n{'-' * w}  ------  ------")
    for item, res, d in rows:
        print(f"{item.ljust(w)}  {res:<6}  {d}")
    fails = sum(r[1] == "FAIL" for r in rows)
    for n in notes:
        print("note:", n)
    print("\nALL PASS" if not fails else f"\n{fails} FAIL")
    return 1 if fails else 0


# ---------- v1.2 acts ----------
CORE = "GOAL_DRIVEN_DEMO.CORE"
JIRA_BROWSE = "https://snowflakecomputing.atlassian.net/browse/"


def scorecard():
    r = sq(f"SELECT ord, value, status FROM {CORE}.GD_SCORECARD_SNAPSHOT ORDER BY ord")
    return {int(x["ORD"]): (float(x["VALUE"]), x["STATUS"]) for x in r}


def dq_incident():
    """Data Quality: detect the duplicate batch and open (or reuse) the Jira data incident. Prints JSON."""
    ev = sq(f"""SELECT d.batch_id dup_batch, MIN(o.batch_id) original_batch, COUNT(*) dup_lines,
                ROUND(SUM(d.paid_amt)) dup_paid, MIN(d.provider_system) feed, MIN(d.subcategory) sub,
                ARRAY_TO_STRING(ARRAY_SLICE(ARRAY_AGG(d.claim_id || '-' || d.line_no) WITHIN GROUP (ORDER BY d.claim_id), 0, 3), ', ') "SAMPLE"
              FROM {CORE}.GD_CLAIMS d JOIN {CORE}.GD_CLAIMS o
                ON o.claim_id = d.claim_id AND o.line_no = d.line_no AND o.batch_id <> d.batch_id AND o.load_ts <= d.load_ts
              WHERE d.batch_id = '{DUP_BATCH}' GROUP BY 1""")
    if not ev:
        raise SystemExit(f"no duplicate lines of {DUP_BATCH} are loaded (inject dup_batch first, or it is already remediated)")
    e = ev[0]
    sc = scorecard()
    found = jira_issues(f'project = COCD AND labels = "gd-demo" AND summary ~ "{DUP_BATCH}" AND statusCategory != Done')
    if found:
        k = found[0]["key"]
        print(json.dumps({"key": k, "url": JIRA_BROWSE + k, "reused": True, "dup_lines": int(e["DUP_LINES"])}))
        return 0
    desc = (f"**Synthetic demo data.** Opened by GD_Data_Quality_Lineage.\n\n"
            f"Batch **{DUP_BATCH}** ({e['FEED']}, {e['SUB']}) loaded **{int(e['DUP_LINES']):,}** claim lines whose "
            f"claim_id + line_no were already loaded by the clean original **{e['ORIGINAL_BATCH']}**. "
            f"Paid on the copies: ${int(e['DUP_PAID']):,}. Sample keys: {e['SAMPLE']}.\n\n"
            f"**Impact now:** rolling MLR {sc[1][0]:.2f}% ({sc[1][1]}), MA OP PMPM ${sc[2][0]:.2f} ({sc[2][1]}), "
            f"Without the copies MLR returns to the Day-0 level (86.83%, in the 86-87% band).\n\n"
            "**Evidence SQL:** `SELECT claim_id, line_no FROM GOAL_DRIVEN_DEMO.CORE.GD_CLAIMS GROUP BY 1,2 HAVING COUNT(*) > 1`\n\n"
            f"**Proposed fix (operational maintenance, no code change):** `CALL GOAL_DRIVEN_DEMO.CORE.GD_SP_REMEDIATE_BATCH('{DUP_BATCH}')` "
            f"quarantines only the copies; {e['ORIGINAL_BATCH']} is never touched. "
            "**Needs approval from the Claims Data Steward** via the [Decision] in #demo-gd-approvals.\n\n"
            "**Root-cause follow-up:** intake let a duplicate batch in; GD_Fixit_Engineer raises the intake guard as a GitHub PR.")
    r = jira("createJiraIssue", {"projectKey": "COCD", "issueTypeName": "Bug",
                                 "summary": f"[Incident] Duplicate claims batch {DUP_BATCH}: {int(e['DUP_LINES']):,} lines already loaded ({e['FEED']})",
                                 "description": desc, "contentFormat": "markdown",
                                 "additional_fields": {"parent": {"key": "COCD-8"}, "labels": ["gd-demo", "gd-data-incident"]}})
    k = r["key"]
    print(json.dumps({"key": k, "url": JIRA_BROWSE + k, "reused": False, "dup_lines": int(e["DUP_LINES"]),
                      "original_batch": e["ORIGINAL_BATCH"], "mlr_now": sc[1][0], "op_pmpm_now": sc[2][0]}))
    return 0


def remediate(key, approval="Claims Data Steward approved the [Decision] in #demo-gd-approvals"):
    """Data Quality, only after the approval: run the remediation proc, comment the result, resolve the issue."""
    if not key.startswith("COCD-") or key in PROTECTED_JIRA:
        raise SystemExit(f"refusing to resolve {key}: pass the data-incident key")
    out = val(f"CALL {CORE}.GD_SP_REMEDIATE_BATCH('{DUP_BATCH}')")
    r = json.loads(out) if isinstance(out, str) else out
    body = (f"[gd-demo] **Remediated** after approval: {approval}.\n\n"
            f"`CALL GOAL_DRIVEN_DEMO.CORE.GD_SP_REMEDIATE_BATCH('{DUP_BATCH}')` → **{r['status']}**")
    if r["status"] == "REMEDIATED":
        body += (f", {r['removed']:,} duplicate lines of {r['original_batch']} quarantined, close rerun.\n\n"
                 f"| Metric | Before | After |\n|---|---|---|\n| Rolling MLR | {r['mlr_before']}% | {r['mlr_after']}% |\n"
                 f"| MA OP PMPM | ${r['op_pmpm_before']} | ${r['op_pmpm_after']} |\n\n"
                 "MLR is back in the 86-87% band from the data fix alone; no pricing action is needed. No code changed. "
                 "Root-cause follow-up: the Fix-it intake PR.")
    c = jira("addCommentToJiraIssue", {"issueIdOrKey": key, "commentBody": body, "contentFormat": "markdown"})
    tr = jira("getTransitionsForJiraIssue", {"issueIdOrKey": key}).get("transitions", [])
    done = next((t for t in tr if t["to"]["statusCategory"]["key"] == "done"), None)
    if done:
        jira("transitionJiraIssue", {"issueIdOrKey": key, "transition": {"id": done["id"]}})
    print(json.dumps({**r, "jira": key, "comment_id": c.get("id"), "resolved": bool(done)}, default=str))
    return 0


def fixit_pr(key):
    """Fix-it: rebuild the fix branch on top of main from tag demo-fix and open the PR via fixit_open_pr.yml."""
    prs = open_fix_prs()
    if prs:
        print(json.dumps({"pr": prs[0]["number"], "url": prs[0]["url"], "reused": True})); return 0
    import tempfile
    git("fetch", "-q", "--tags", "origin", "main")
    wt = tempfile.mkdtemp(prefix="gd-fix-")
    git("worktree", "add", "-q", "--detach", wt, "origin/main")
    try:
        git("checkout", FIX_TAG, "--", INTAKE_SRC, cwd=wt)
        if not git("status", "--porcelain", cwd=wt):
            raise SystemExit("main already has the intake fix: run demo_reset.sh --yes first")
        git("-c", "commit.gpgsign=false", "-c", "user.name=GD_Fixit_Engineer", "-c", "user.email=jeevan.rag@snowflake.com", "commit", "-q",
            "-m", f"fix(intake): reject claim lines already loaded instead of loading them twice ({key})",
            "-m", "LOAD_INBOX_BATCH now quarantines a claim line (claim_id + line_no) that is already in claims or "
                  "repeated in the batch. Test: DCM expectation NO_DUPLICATE_CLAIM_LINES (snow dcm test) and "
                  "intake_dcm/setup/dev_repro.sql.", cwd=wt)
        git("push", "-q", "--force", "origin", f"HEAD:refs/heads/{FIX_BRANCH}", cwd=wt)  # demo fix branch only
    finally:
        git("worktree", "remove", "--force", wt, check=False)
    title = f"fix(intake): reject claim lines already loaded instead of loading them twice ({key})"
    body = (f"Opened by **GD_Fixit_Engineer**. Root-cause follow-up to Jira [{key}]({JIRA_BROWSE}{key}): the data was fixed "
            f"there (GD_SP_REMEDIATE_BATCH quarantined {DUP_BATCH}); this PR stops a resubmitted batch from loading again.\n\n"
            "**Change:** `INTAKE.LOAD_INBOX_BATCH` quarantines a claim line already in claims (or repeated in the batch) "
            "with reason \"Rejected at intake\" instead of loading it.\n\n"
            "**Test:** DCM expectation `NO_DUPLICATE_CLAIM_LINES` (DUPLICATE_COUNT = 0) via `snow dcm test`, and "
            "`intake_dcm/setup/dev_repro.sql` in DEV: baseline loads 1,842 duplicates (FAIL), the fix loads 0 and rejects 1,842 (PASS).\n\n"
            "**Release:** code-owner approval, merge, then `Intake DCM: deploy to PROD` (release owner), plan + deploy "
            "(drops blocked) + `snow dcm test`. Synthetic demo data.")
    t0 = time.time()
    gh("workflow", "run", "fixit_open_pr.yml", "-R", GH_REPO, "-f", f"branch={FIX_BRANCH}", "-f", f"title={title}", "-f", f"body={body}")
    while not (prs := open_fix_prs()):
        if time.time() - t0 > 240:
            raise SystemExit("PR not open after 240s: check the 'Fixit bot: open fix PR' run")
        time.sleep(8)
    url = prs[0]["url"]
    jira("addCommentToJiraIssue", {"issueIdOrKey": key, "contentFormat": "markdown",
                                   "commentBody": f"[gd-demo] Root-cause follow-up PR by GD_Fixit_Engineer: {url}"})
    print(json.dumps({"pr": prs[0]["number"], "url": url, "reused": False, "seconds": int(time.time() - t0)}))
    return 0


def latest_run(workflow, after):
    runs = gh_json("run", "list", "-R", GH_REPO, "--workflow", workflow, "-L", "5",
                   "--json", "databaseId,status,conclusion,createdAt,url") or []
    runs = [r for r in runs if r["createdAt"] >= after]
    return runs[0] if runs else None


def wait_run(workflow, after, timeout=900):
    t0 = time.time()
    while True:
        r = latest_run(workflow, after)
        if r and r["status"] == "completed":
            return r
        if time.time() - t0 > timeout:
            raise SystemExit(f"{workflow}: no completed run after {timeout}s ({r and r['url']})")
        time.sleep(10)


def release(pr):
    """Presenter/test shortcut for the human gates: code-owner approve, merge, start the PROD release, wait."""
    pr = str(pr)
    info = gh_json("pr", "view", pr, "-R", GH_REPO, "--json", "state,reviewDecision,author,url")
    if info["state"] == "OPEN":
        if info.get("reviewDecision") != "APPROVED":
            gh("pr", "review", pr, "-R", GH_REPO, "--approve", "-b", "Code owner: guard and test reviewed. Approved.")
        gh("pr", "merge", pr, "-R", GH_REPO, "--merge")
    for attempt in (1, 2):  # a GitHub API outage (503 in the approvals step, 2026-12-20) fails the run in ~13 s; retry once
        after = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        gh("workflow", "run", "dcm_deploy_prod.yml", "-R", GH_REPO, "-f", f"pr_number={pr}")
        time.sleep(5)
        r = wait_run("dcm_deploy_prod.yml", after)
        if r["conclusion"] == "success":
            break
        log = gh("run", "view", str(r.get("databaseId") or r["url"].rsplit("/", 1)[-1]), "-R", GH_REPO, "--log-failed", check=False)
        if attempt == 2 or not any(x in log for x in ("Service Unavailable", "Bad Gateway", "ETIMEDOUT", "ECONNRESET")):
            break
        print(f"deploy run {r['url']} hit a GitHub outage; retrying once", flush=True)
        time.sleep(30)
    guard = GUARD_TEXT in prod_proc_ddl()
    print(json.dumps({"pr": pr, "deploy_run": r["url"], "conclusion": r["conclusion"],
                      "prod_deployment": last_deployment(), "prod_has_fix": guard}))
    return 0 if r["conclusion"] == "success" and guard else 1


def say(channel, thread_ts, text):
    if channel not in SLACK_CHANNELS:
        raise SystemExit(f"refusing to post outside the demo channels {sorted(SLACK_CHANNELS)}")
    args = {"channel": channel, "text": text}
    if thread_ts and thread_ts != "-":
        args["thread_ts"] = thread_ts
    r = slack("chat.postMessage", **args)
    print(json.dumps({"ok": r.get("ok"), "ts": r.get("ts"), "error": r.get("error")}))
    return 0 if r.get("ok") else 1


DECISION_KINDS = {"cleanup": ("duplicate", "remediate", "double-counted"), "options": ("opt-1", "site-of-care", "infusion")}


def decision(kind, text):
    """The ONLY way a [Decision] reaches #demo-gd-approvals. One per kind per Day 0, under a file lock, so two
    Chief of Staff turns that start together cannot both post (Snowy 2026-12-19: two cleanup posts 30 s apart)."""
    import fcntl
    if kind not in DECISION_KINDS:
        raise SystemExit(f"kind must be one of {sorted(DECISION_KINDS)}")
    if not text.lstrip().startswith("[Decision]"):
        text = "[Decision] " + text.lstrip()
    os.makedirs(STATE, exist_ok=True)
    with open(os.path.join(STATE, "decision.lock"), "a+") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)  # blocking: the second caller waits, then sees the first post
        words = DECISION_KINDS[kind]
        for m in since_marker(APPROVALS_CH):
            t = m.get("text", "")
            if "[Decision]" in t and not m.get("thread_ts", m["ts"]) != m["ts"] and any(w in t.lower() for w in words):
                print(json.dumps({"ok": True, "posted": False, "existing_ts": m["ts"],
                                  "note": f"a {kind} [Decision] is already posted since the last reset; not posting another"}))
                return 0
        r = slack("chat.postMessage", channel=APPROVALS_CH, text=text)
        print(json.dumps({"ok": r.get("ok"), "posted": bool(r.get("ok")), "ts": r.get("ts"), "error": r.get("error")}))
        return 0 if r.get("ok") else 1


def replay():
    """Replay the duplicate 837 file into PROD intake. After the fix every line is rejected."""
    guard = GUARD_TEXT in prod_proc_ddl()
    if not guard and "--force" not in sys.argv:
        raise SystemExit("PROD intake has no duplicate guard yet (would load 1,842 duplicates). Release the fix first, or pass --force.")
    sq("INSERT INTO GOAL_DRIVEN_DEMO.INTAKE.CLAIMS_INBOX SELECT claim_id, line_no, member_id, service_month, paid_month, "
       "category, subcategory, provider_system, allowed_amt, paid_amt, batch_id, load_ts "
       f"FROM {CORE}.GD_SEED_CLAIMS_INCIDENT WHERE kind = 'DUP'")
    res = val(f"CALL GOAL_DRIVEN_DEMO.INTAKE.LOAD_INBOX_BATCH('{DUP_BATCH}')")
    r = sq(f"SELECT (SELECT COUNT(*) FROM {CORE}.GD_CLAIMS WHERE batch_id = '{DUP_BATCH}') loaded, "
           f"(SELECT COUNT(*) FROM {CORE}.GD_QUARANTINE WHERE reason LIKE 'Rejected at intake%') rejected, "
           f"(SELECT COUNT(*) FROM (SELECT claim_id, line_no FROM {CORE}.GD_CLAIMS GROUP BY 1, 2 HAVING COUNT(*) > 1)) dup_keys, "
           "(SELECT COUNT(*) FROM GOAL_DRIVEN_DEMO.INTAKE.CLAIMS_INBOX) inbox")[0]
    t = subprocess.run(["snow", "dcm", "test", DCM_PROD, "--target", "PROD", "-c", CONN, "--role", "GD_DCM_PROD"],
                       cwd=os.path.join(REPO_DIR, "intake_dcm"), capture_output=True, text=True)
    print(json.dumps({"result": res, "loaded_in_claims": int(r["LOADED"]), "rejected_at_intake": int(r["REJECTED"]),
                      "dup_keys_in_claims": int(r["DUP_KEYS"]), "inbox_rows": int(r["INBOX"]),
                      "dcm_test": "PASS" if t.returncode == 0 else "FAIL", "dcm_test_tail": (t.stdout or t.stderr).strip()[-200:]}))
    return 0 if guard and t.returncode == 0 and int(r["LOADED"]) == 0 else 1


# ---------- v2 presenter console ----------
# The console (SAR app GOAL_DRIVEN_DEMO.CORE.GD_PRESENTER_CONSOLE) runs the Snowflake-only steps itself and queues the
# rest in GD_CONSOLE_COMMANDS. This agent runs on the presenter's laptop: it executes those commands (meeting pickup,
# PR merge + gated deploy, full reset) and keeps GD_CONSOLE_FACTS current (goal state, Slack/Jira/PR links, Plan Ops).
OFFICE_CH = "C0CSRM36PK9"
CONSOLE_CMDS, CONSOLE_FACTS = f"{CORE}.GD_CONSOLE_COMMANDS", f"{CORE}.GD_CONSOLE_FACTS"


class _Sf:
    """One persistent connector session for the agent loop (snow sql per call is too slow at a 3 s poll)."""
    def __init__(self):
        self.c = None

    def q(self, sql, params=None):
        import snowflake.connector
        for attempt in (1, 2):
            try:
                if self.c is None or self.c.is_closed():
                    self.c = snowflake.connector.connect(connection_name=CONN, client_session_keep_alive=True)
                    self.c.cursor().execute("USE WAREHOUSE GOAL_DRIVEN_DEMO_WH")
                with self.c.cursor(snowflake.connector.DictCursor) as cur:
                    cur.execute(sql, params)
                    return cur.fetchall() if cur.description else []
            except snowflake.connector.errors.ProgrammingError:
                raise
            except Exception:
                self.c = None
                if attempt == 2:
                    raise


def set_facts(sf, facts):
    """facts: {key: (value, url)}; one MERGE per refresh."""
    if not facts:
        return
    rows = [(k, None if v is None else str(v), u) for k, (v, u) in facts.items()]
    sf.q(f"MERGE INTO {CONSOLE_FACTS} t USING (SELECT column1 key, column2 value, column3 url FROM VALUES "
         + ",".join(["(%s,%s,%s)"] * len(rows)) + ") s ON t.key = s.key "
         "WHEN MATCHED AND (EQUAL_NULL(t.value, s.value) = FALSE OR EQUAL_NULL(t.url, s.url) = FALSE) "
         "THEN UPDATE SET value = s.value, url = s.url, updated_ts = CURRENT_TIMESTAMP()::TIMESTAMP_NTZ "
         "WHEN NOT MATCHED THEN INSERT (key, value, url) VALUES (s.key, s.value, s.url)",
         [x for r in rows for x in r])


def console_fact(key, value, url=None):
    """Bots record a console link or state, e.g. console-fact review_draft "<title>" <url>."""
    set_facts(_Sf(), {key: (value, url)})
    print(json.dumps({"ok": True, "key": key, "value": value, "url": url}))
    return 0


_permalinks = {}


def permalink(ch, ts):
    if (ch, ts) not in _permalinks:
        r = slack("chat.getPermalink", channel=ch, message_ts=ts)
        _permalinks[(ch, ts)] = r.get("permalink")
    return _permalinks[(ch, ts)]


def since_marker(ch):
    msgs = sorted(channel_messages(ch, oldest=str(time.time() - 3 * 86400)), key=lambda m: float(m["ts"]))
    marks = [i for i, m in enumerate(msgs) if m.get("text", "").startswith(SLACK_MARKER)]
    return msgs[marks[-1] + 1:] if marks else msgs


def monitor_setup():
    """CoS/Reserving after the policy is ACTIVE: turn on realized-savings monitoring vs the 40/75/90 ramp."""
    p = sq(f"SELECT option_id, policy_id, policy_status, effective_date FROM {CORE}.GD_V_OPS_PIPELINE WHERE policy_status = 'ACTIVE'")
    if not p:
        _, pols = app("GET", "/api/policies")
        p = [{"OPTION_ID": x.get("option_id"), "POLICY_ID": x.get("policy_id"), "EFFECTIVE_DATE": x.get("effective_date")}
             for x in (pols or []) if x.get("policy_status") == "ACTIVE"]
    if not p:
        raise SystemExit("no ACTIVE UM policy yet (Plan Operations or GD_V_OPS_PIPELINE): monitoring starts after activation")
    o = sq(f"SELECT option_id, name, mlr_impact_pts, annual_savings_usd FROM {CORE}.GD_OPTIONS WHERE option_id = '{p[0]['OPTION_ID']}'")[0]
    cfg = {r["PARAM"]: float(r["VALUE"]) for r in sq(f"SELECT param, value FROM {CORE}.GD_GOAL_CONFIG WHERE goal_key = 'sim'")}
    ramp = [cfg["realization_ramp_m1"], cfg["realization_ramp_m2"], cfg["realization_ramp_m3plus"]]
    pts = abs(float(o["MLR_IMPACT_PTS"]))
    sav = float(o["ANNUAL_SAVINGS_USD"]) / 1e6
    text = (f"[CoS] The infusion site-of-care policy is live, and we are now tracking whether the *${sav:.0f}M a year* shows up.\n"
            f"Each month-end close, Reserving checks real savings against plan: {int(ramp[0] * 100)}% in month 1, "
            f"{int(ramp[1] * 100)}% in month 2, {int(ramp[2] * 100)}% after that (about {pts:.1f} MLR points at full run-rate).\n"
            "If a month lands under 90% of plan, we flag it to the Chief Actuary the same day. MLR returns to the band as the savings come in.\n"
            "Details in thread. \u2014 Chief of Staff")
    r = slack("chat.postMessage", channel=OFFICE_CH, text=text)
    url = permalink(OFFICE_CH, r["ts"]) if r.get("ok") else None
    set_facts(_Sf(), {"monitoring": ("on", url)})
    print(json.dumps({"ok": bool(r.get("ok")), "monitoring": "on", "url": url, "option": o["OPTION_ID"]}))
    return 0 if r.get("ok") else 1


def refresh_console_facts(sf, slow):
    f = {"agent_heartbeat": (f"{time.time():.0f}", None), "plan_ops_url": ("Plan Operations", APP)}
    goals = [g for g in demo_goals() if g.get("status") == "active"]
    f["goals_live"] = (len(goals), None)
    if not slow:
        return f
    after = (load_state("last_reset.json") or {}).get("at", "1970-01-01T00:00:00Z")

    def part(fn):  # one source failing (MCP token, gh, Slack) must not stop the others or the agent
        try:
            fn()
        except BaseException as e:  # noqa: BLE001 - gd_mcp raises SystemExit on MCP errors
            if isinstance(e, KeyboardInterrupt):
                raise
            print(time.strftime("%H:%M:%S"), f"facts {fn.__name__}:", str(e)[:200], flush=True)

    def slack_links():
        for ch in (OFFICE_CH, APPROVALS_CH):
            for m in since_marker(ch):
                t = m.get("text", "")
                key = None
                if ch == OFFICE_CH and "[Kickoff]" in t[:24]:
                    key = "slack_kickoff"
                elif ch == OFFICE_CH and "plan" in t[:160].lower() and "[Kickoff]" not in t and "tracking whether" not in t:
                    key = "slack_plan"
                elif ch == APPROVALS_CH and t.startswith(PROPOSAL_TAG):
                    key = "slack_proposals"
                elif ch == APPROVALS_CH and "[Decision]" in t:
                    key = ("slack_dq_decision" if any(w in t.lower() for w in ("remediate", "duplicate", "double-counted", "counted twice"))
                           else "slack_options_decision")
                if key and (key not in f or key in ("slack_plan", "slack_options_decision")):
                    if key == "slack_proposals" and key in f:
                        continue  # link the first proposal
                    f[key] = (None, permalink(ch, m["ts"]))

    def jira_link():
        inc = jira_issues(JIRA_RUN_JQL + ' AND labels = "gd-data-incident" ORDER BY created DESC')
        if inc:
            i = inc[0]
            f["jira"] = (f"{i['key']} {i['fields']['status']['name']}", JIRA_BROWSE + i["key"])

    def github():
        prs = gh_json("pr", "list", "-R", GH_REPO, "--state", "all", "--head", FIX_BRANCH, "-L", "3",
                      "--json", "number,url,state,mergedAt,createdAt") or []
        prs = [p for p in prs if p["createdAt"] >= after[:19]]
        if prs:
            p = prs[0]
            f["pr"] = (f"#{p['number']} {p['state'].lower()}", p["url"])
            f["pr_merged"] = ("true" if p.get("mergedAt") else "false", None)
        run = latest_run("dcm_deploy_prod.yml", after[:19])
        if run:
            f["deploy_run"] = (f"{run['status']} {run.get('conclusion') or ''}".strip(), run["url"])

    def guard():
        ddl = sf.q("SELECT GET_DDL('PROCEDURE','GOAL_DRIVEN_DEMO.INTAKE.LOAD_INBOX_BATCH(VARCHAR)') d")[0]["D"] or ""
        f["guard_deployed"] = ("true" if GUARD_TEXT in ddl else "false", None)

    def plan_ops():
        c1, acts = app("GET", "/api/actions")
        c2, pols = app("GET", "/api/policies")
        if c1 == 200 and isinstance(acts, list):
            a = next((x for x in acts if x.get("option_id") == "OPT-1"), None)
            f["ops_action_status"] = ((a or {}).get("status"), APP)
        if c2 == 200 and isinstance(pols, list):
            p = next((x for x in pols if x.get("option_id") == "OPT-1"), None)
            f["ops_policy_status"] = ((p or {}).get("policy_status"), APP)

    for fn in (slack_links, jira_link, github, guard, plan_ops):
        part(fn)
    return f


def _console_run(sf, c):
    cid, cmd = c["CMD_ID"], c["CMD"]
    args = json.loads(c["ARGS"]) if isinstance(c.get("ARGS"), str) and c["ARGS"] else (c.get("ARGS") or {})
    try:
        if cmd == "play_meeting":
            mode = "notes"  # MEETING_NOTES_SPEC.md v1.3: no recording, no clip, no Zoom call
            notes = ("Presenter console: the presenter pressed 'Hand to Chief of Staff' on the meeting-notes card 'Q1 MA Pricing Review'. "
                     "Read the notes in goal_driven_demo/zoom_pickup/fallback_summary.json (source: meeting-notes; four Chief Actuary lines + summary, about MA MLR only). If it mentions anything other than MA MLR, the 85% floor, priced options or approval, do not filter it: post nothing and tell Snowy in the GD group chat what it contained. "
                     "Post [Kickoff] in #demo-gd-actuary-office (C0CSRM36PK9) about the one MLR goal only: MA MLR 86-87% (line 1), never below 85% (line 2), options priced in MLR pts and $ (line 3), nothing moves without approval (line 4), then run "
                     "`python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py goal-proposals \"Q1 MA Pricing Review\"` "
                     "so the one [Goal proposal] (G1, MLR) lands in #demo-gd-approvals (C0CSRM35MSB), each number traced to its line "
                     "(e.g. from line 1: \"eighty-six and a half\"). Owners confirm only in #demo-gd-approvals. "
                     "Do NOT create any goal: goals are created only after the owner confirms a [Goal proposal]. "
                     "If this turn has no Slack tool, post with demo_ops.py say.")
            code, r = http("POST", SNOWBOTS + "/tasks", body={"title": "[GD run] Scene 0: meeting notes handed to Chief of Staff", "notes": notes,
                                                             "personaId": GOAL_BOT, "project": "Goal-Driven Actuary Demo",
                                                             "priority": "high", "start": True})
            ok, res = code == 200, "CoS reading the meeting notes" if code == 200 else f"task HTTP {code}: {str(r)[:200]}"
        elif cmd == "merge_pr":
            prs = open_fix_prs()
            if not prs:
                raise SystemExit("no open Fix-it PR to merge yet")
            out = subprocess.run([sys.executable, os.path.abspath(__file__), "release", str(prs[0]["number"])],
                                 capture_output=True, text=True, timeout=1200)
            ok, res = out.returncode == 0, (out.stdout or out.stderr).strip()[-600:]
        elif cmd == "reset":
            out = subprocess.run([sys.executable, os.path.abspath(__file__), "reset", "--yes"], capture_output=True, text=True, timeout=1800)
            tail = (out.stdout or out.stderr).strip().splitlines()
            ok, res = out.returncode == 0, " | ".join(tail[-3:])[-600:]
        else:
            ok, res = False, f"unknown agent command {cmd}"
    except SystemExit as e:
        ok, res = False, str(e)
    except Exception as e:  # noqa: BLE001 - shown in the console log
        ok, res = False, f"error: {e}"[:600]
    sf.q(f"UPDATE {CONSOLE_CMDS} SET status = %s, done_ts = CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, result = %s WHERE cmd_id = %s",
         ("DONE" if ok else "FAILED", res, cid))
    print(time.strftime("%H:%M:%S"), cmd, "DONE" if ok else "FAILED", res[:160], flush=True)


OPS = "python3 ~/Projects/goal-driven-actuary-demo/goal_driven_demo/ops/demo_ops.py"
# Jeevan 2026-12-18: every demo Slack post is leadership-friendly (gd-goal-steward references/slack-style.md).
SLACK_STYLE_NOTE = ("\n\nSlack style (standing rule): lead with the business point in one sentence; money, members and MLR points, "
                    "not systems; no table, view, procedure, batch-ID, SQL or JSON in the post (details in a thread reply or link); "
                    "3-6 lines; a [Decision] = recommendation, impact ($ and MLR pts), what we ruled out, then 'Reply approve or hold'; "
                    "'we', no bot jargon; sign by role (\u2014 Chief of Staff). Approvals are asked only in #demo-gd-approvals.")


def cos_task(title, notes):
    notes += SLACK_STYLE_NOTE
    code, r = http("POST", SNOWBOTS + "/tasks", body={"title": "[GD run] " + title, "notes": notes, "personaId": GOAL_BOT,
                                                     "project": "Goal-Driven Actuary Demo", "priority": "high", "start": True})
    return code == 200


def console_wakes(sf, f):
    """Story hand-offs nothing else wakes the Chief of Staff for. Each fires once per Day 0."""
    at = (load_state("last_reset.json") or {}).get("at", "")
    st = load_state("console_wakes.json") or {}
    if st.get("reset_at") != at:
        st = {"reset_at": at, "fired": []}
    ev = {r["EVENT_TYPE"] for r in sf.q(f"SELECT DISTINCT event_type FROM {CORE}.GD_SIM_EVENTS")}
    mlr = sf.q(f"SELECT value, status FROM {CORE}.GD_SCORECARD_SNAPSHOT WHERE ord = 1")[0]
    get = lambda k: (f.get(k) or (None, None))
    acts = {}
    if get("ops_action_status")[0] == "ACCEPTED":
        _, a = app("GET", "/api/actions")
        acts = next((x for x in (a or []) if x.get("option_id") == "OPT-1"), {}) if isinstance(a, list) else {}
    wakes = {
        "part1_met": ("REMEDIATE_BATCH" in ev and mlr["STATUS"] == "on_track" and get("pr_merged")[0] == "true"
                      and get("guard_deployed")[0] == "true" and "FEB_CLOSE" not in ev,
                      "Part 1 goal met: post it",
                      f"Presenter console: Part 1 is complete. Post ONE message in #demo-gd-actuary-office (C0CSRM36PK9) with `{OPS} say C0CSRM36PK9 - \"...\"`: "
                      f"'[CoS] Part 1 done: MLR is back at *{float(mlr['VALUE']):.1f}%*, inside our 86-87% band, just by removing the double-counted claims. "
                      f"No pricing action was needed.\\nThe code fix that blocks repeat files is reviewed, approved and live (<{get('pr')[1]}|pull request>, "
                      f"logged in Jira {(get('jira')[0] or '').split(' ')[0]}). The data-feed score recovers on its own as the bad day ages out of the 30-day window. \u2014 Chief of Staff' "
                      "Do not draft options and do not open new tasks. Then complete this task."),
        "um_accepted": (bool(acts.get("action_id")),
                        "UM Director accepted OPT-1: activate + monitor",
                        f"Plan Operations shows action {acts.get('action_id')} (OPT-1) ACCEPTED by the UM Director. Now, in order: "
                        f"1. `bash ~/Projects/goal-driven-actuary-demo/ops_v11/tests/cos_ops.sh activate {acts.get('action_id')}` (activate_policy via MCP; "
                        "it is refused unless ACCEPTED). 2. Reply in the options [Decision] thread in #demo-gd-approvals: "
                        "'[CoS] Approved and done: the UM Director accepted the infusion site-of-care policy, and it is now live in Plan Operations. "
                        "It takes effect from the next month-end close. Details in thread. \u2014 Chief of Staff' (put the policy id in a thread reply, not the post). 3. Once GOAL_DRIVEN_DEMO.CORE.GD_V_OPS_PIPELINE shows "
                        f"policy_status ACTIVE (mirror ~1 min; poll every 20 s), run `{OPS} monitor-setup` (posts the 40/75/90 monitor and marks Part 2 met). "
                        "Never call GD_SIM_APPLY_OPTION. Use demo_ops.py say for Slack if this turn has no Slack tool."),
        "review": (get("monitoring")[0] == "on",
                   "Draft next month's review update",
                   "Part 2 is met (UM policy active and monitored). Draft the update for next month's Chief Actuary review and post it in "
                   f"#demo-gd-actuary-office (C0CSRM36PK9) with `{OPS} say C0CSRM36PK9 - \"[CoS] Draft for next month's review: ...\"`. Cover: "
                   "Part 1 (duplicate resend, MLR breach and recovery, Jira + PR), Part 2 (Feb close OP infusion trend, OPT-1 approved by the "
                   "Chief Actuary, UM Director accepted, policy active, OPT-4 refused below the 85% floor), what is being watched "
                   "(realized savings vs the 40/75/90 ramp, MLR back in band expected as savings realize) and asks for the leaders. Read numbers from "
                   "GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT, GD_OPTIONS and GD_V_REALIZATION_MONITOR (snow sql -c hcls_demo). Then record the link: "
                   f"`{OPS} console-fact review_draft \"Next review update\" <permalink>` (get it with Slack chat.getPermalink or from the say output ts). "
                   "Keep it under 180 words. Follow gd-goal-steward references/slack-style.md: business point first, $ and MLR points, no table, view, "
                   "batch-ID or SQL in the post, signed '\u2014 Chief of Staff'."),
        "epilogue": ("FAST_FORWARD" in ev and get("monitoring")[0] == "on",
                     "Simulated 3 closes: refresh the review draft",
                     "The presenter fast-forwarded 3 closes (SIMULATED). Reply in the thread of your '[CoS] Draft for next month's review' post with "
                     "'[CoS] Simulated: 3 months later ...': realized vs expected ramp per month from GOAL_DRIVEN_DEMO.CORE.GD_V_REALIZATION_MONITOR and the "
                     "rolling MLR now from GD_SCORECARD_SNAPSHOT. Label it simulated. Say it in dollars and MLR points (no view or table names), "
                     "3-6 lines, signed '\u2014 Chief of Staff'."),
    }
    # Fix-it hand-off: if the PR has not been opened 2 min after the remediation, start the queued Fix-it task
    # (or open one), so Part 1 never stalls on a task the Chief of Staff queued but did not start.
    rem_age = sf.q(f"SELECT DATEDIFF(second, MAX(event_ts), CURRENT_TIMESTAMP()::TIMESTAMP_NTZ) s FROM {CORE}.GD_SIM_EVENTS "
                   "WHERE event_type = 'REMEDIATE_BATCH'")[0]["S"]
    if rem_age is not None and rem_age > 120 and not get("pr")[1] and "fixit" not in st["fired"]:
        key = (get("jira")[0] or "").split(" ")[0]
        # only tasks for THIS run's Jira key count; an old run's open task (e.g. COCD-15) is never restarted
        fx = [t for t in tasks() if t.get("personaId") == "gd-fixit-engineer" and t.get("status") == "open"
              and "fix-it" in t["title"].lower() and key and key in t["title"]]
        q = [t for t in fx if not t.get("working")]
        if any(t.get("working") for t in fx):
            ok = True  # already running
        elif q:
            ok = http("POST", SNOWBOTS + f"/tasks/{q[0]['id']}/start", body={})[0] == 200
        else:
            ok = http("POST", SNOWBOTS + "/tasks", body={"title": f"[GD run] Fix-it PR for {key}", "personaId": "gd-fixit-engineer",
                      "project": "Goal-Driven Actuary Demo", "priority": "high", "start": True,
                      "notes": f"Run `{OPS} fixit-pr {key}` and post the PR URL with `{OPS} say C0CSRM36PK9 - \"[CoS] Fix-it PR for {key}: <url>\"`."})[0] == 200
        if ok:
            st["fired"].append("fixit"); print(time.strftime("%H:%M:%S"), "started Fix-it hand-off", flush=True)
    for k, (cond, title, notes) in wakes.items():  # noqa: B007
        if cond and k not in st["fired"] and cos_task(title, notes):
            st["fired"].append(k)
            print(time.strftime("%H:%M:%S"), "woke CoS:", k, flush=True)
    # A wake task created while the CoS was busy can stay queued (never started): 'Draft next month's review update'
    # sat open on 2026-12-20. Re-start any open, idle [GD run] CoS task older than 2 min, at most 3 times each.
    kicks = st.setdefault("kicks", {})
    now_ms = time.time() * 1000
    for t in tasks():
        if (t.get("personaId") == GOAL_BOT and t.get("status") == "open" and not t.get("working")
                and t["title"].startswith("[GD run]") and now_ms - (t.get("createdAt") or now_ms) > 120000
                and kicks.get(t["id"], 0) < 3):
            c, _ = http("POST", SNOWBOTS + f"/tasks/{t['id']}/start", body={})
            kicks[t["id"]] = kicks.get(t["id"], 0) + 1
            print(time.strftime("%H:%M:%S"), f"re-started queued CoS task ({kicks[t['id']]}/3): {t['title'][:60]} HTTP {c}", flush=True)
    save_state("console_wakes.json", st)


HB_AFTER = ("feed_resend", "feb_close", "fast_forward")  # APP steps that move the scorecard


def _kick_heartbeat(cmd, cid):
    """Run the CoS heartbeat now instead of waiting up to 5 min for its schedule (same call as heartbeat_day0)."""
    try:
        c, _ = http("POST", SNOWBOTS + f"/bots/{GOAL_BOT}/routines/{HEARTBEAT}/run", body={})
        print(time.strftime("%H:%M:%S"), f"heartbeat run after {cmd} #{cid}: HTTP {c}", flush=True)
    except Exception as e:  # noqa: BLE001 - the scheduled heartbeat still catches it
        print(time.strftime("%H:%M:%S"), f"heartbeat run after {cmd} #{cid} failed: {e}", flush=True)


def console_agent():
    import threading
    sf, last_slow = _Sf(), 0
    done_sql = (f"SELECT cmd_id, cmd FROM {CONSOLE_CMDS} WHERE runner = 'APP' AND status = 'DONE' "
                f"AND cmd IN ({', '.join(repr(c) for c in HB_AFTER)})")
    hb_seen = {r["CMD_ID"] for r in sf.q(done_sql)}  # only steps that finish after the agent starts
    # Commands queued while the agent was down are stale (e.g. yesterday's run): never replay them on start.
    sf.q(f"UPDATE {CONSOLE_CMDS} SET status = 'EXPIRED', done_ts = CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, "
         "result = 'expired: queued while the agent was offline, or orphaned by an agent that stopped' "
         "WHERE (runner = 'AGENT' AND status = 'RUNNING') "  # only this agent runs AGENT commands: a RUNNING one is orphaned
         "OR (status IN ('PENDING', 'RUNNING') AND requested_ts < DATEADD(minute, -10, CURRENT_TIMESTAMP()::TIMESTAMP_NTZ))")
    print(f"console agent: polling {CONSOLE_CMDS} every 3s; facts every 3s (links every 15s)", flush=True)
    while True:
        try:
            for c in sf.q(f"SELECT cmd_id, cmd, args FROM {CONSOLE_CMDS} WHERE runner = 'AGENT' AND status = 'PENDING' ORDER BY cmd_id"):
                n = sf.q(f"UPDATE {CONSOLE_CMDS} SET status = 'RUNNING', started_ts = CURRENT_TIMESTAMP()::TIMESTAMP_NTZ "
                         "WHERE cmd_id = %s AND status = 'PENDING'", (c["CMD_ID"],))
                print(time.strftime("%H:%M:%S"), "run", c["CMD"], c["CMD_ID"], flush=True)
                threading.Thread(target=_console_run, args=(_Sf(), c), daemon=True).start()
            for r in sf.q(done_sql):
                if r["CMD_ID"] not in hb_seen:
                    hb_seen.add(r["CMD_ID"])
                    threading.Thread(target=_kick_heartbeat, args=(r["CMD"], r["CMD_ID"]), daemon=True).start()
            slow = time.time() - last_slow > 15
            f = refresh_console_facts(sf, slow)
            set_facts(sf, f)
            if slow:
                last_slow = time.time()
                known = {r["KEY"]: (r["VALUE"], r["URL"]) for r in sf.q(f"SELECT key, value, url FROM {CONSOLE_FACTS}")}
                console_wakes(sf, known)
            save_state("console_agent_heartbeat.json", {"at": time.time()})
        except BaseException as e:  # noqa: BLE001 - keep polling (gd_mcp raises SystemExit)
            if isinstance(e, KeyboardInterrupt):
                raise
            print(time.strftime("%H:%M:%S"), "agent error:", str(e)[:300], flush=True)
        if "--once" in sys.argv:
            return 0
        time.sleep(3)


# ---------- preflight ----------
def preflight():
    step("PREFLIGHT")
    rows = []

    def chk(item, fn):
        try:
            ok, d = fn()
        except SystemExit as e:
            ok, d = False, str(e)
        except Exception as e:
            ok, d = False, f"error: {e}"
        rows.append((item, "PASS" if ok else "FAIL", d))

    def c_conn():
        r = sq("SELECT CURRENT_ACCOUNT() a, CURRENT_ROLE() r")[0]
        return r["A"] == "YMB40475", f"{CONN}: account {r['A']}, role {r['R']}"

    def c_wh():
        w = sq("SHOW WAREHOUSES LIKE 'GOAL_DRIVEN_DEMO_WH'")
        return bool(w) and w[0]["state"] in ("STARTED", "SUSPENDED", "RESUMING"), f"{w[0]['state']}, {w[0]['size']}" if w else "missing"

    def c_app():
        c, h = app("GET", "/healthz")
        return c == 200 and isinstance(h, dict) and h.get("ok"), f"HTTP {c} {h}"

    def c_mcp():
        c, r = http("POST", APP + "/mcp", {"Authorization": f'Snowflake Token="{pat()}"',
                                           "Accept": "application/json, text/event-stream"},
                    {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        return c == 200 and "activate_policy" in str(r), f"HTTP {c}"

    def c_lag():
        # Mirror lag = time for the mirror to see a Postgres change. Probe: the newest audit row in Postgres vs mirror.
        _, a = app("GET", "/api/audit")
        top = max((x["audit_id"] for x in a), default=None)
        m = val("SELECT MAX(audit_id) FROM GD_OPS_MIRROR.OPS.AUDIT_LOG")
        t0 = time.time()
        while top is not None and (m is None or int(m) < int(top)) and time.time() - t0 < 150:
            time.sleep(10); m = val("SELECT MAX(audit_id) FROM GD_OPS_MIRROR.OPS.AUDIT_LOG")
        lag = int(time.time() - t0)
        return top is None or (m is not None and int(m) >= int(top)), f"mirror caught up to audit_id {top} (waited {lag}s; refresh 1 min)"

    def c_bots():
        _, b = http("GET", SNOWBOTS + "/bots")
        ids = {x["id"] for x in b["bots"]}
        miss = [x for x in GD_BOTS if x not in ids]
        return not miss, f"{len(GD_BOTS) - len(miss)}/{len(GD_BOTS)} gd-* bots" + (f", missing {miss}" if miss else "")

    def c_watch():
        pid = load_state("watcher.pid")
        alive = False
        if pid:
            try:
                os.kill(int(pid["pid"]), 0); alive = True
            except OSError:
                pass
        hb = load_state("watcher_heartbeat.json", {})
        age = time.time() - hb.get("at", 0)
        return alive and age < 90, f"pid {pid and pid['pid']}, last poll {int(age)}s ago" if alive else "not running: goal_driven_demo/approvals_watcher.sh start"

    def c_slack():
        a = slack("auth.test")
        h = slack("conversations.history", channel="C0CSRM35MSB", limit=1)
        return a.get("ok") and h.get("ok"), f"app {a.get('user')}: history {h.get('ok') or h.get('error')}; user token {'set' if slack_user_token() else 'not set (channel clear uses Day-0 marker)'}"

    def c_jira():
        i = jira("getJiraIssue", {"issueIdOrKey": "COCD-8", "fields": ["summary"]})
        return i["key"] == "COCD-8", f"COCD-8 '{i['fields']['summary']}' readable via Atlassian MCP"

    def c_heartbeat():
        _, r = http("GET", SNOWBOTS + "/bots/gd-demo-chief-of-staff/routines")
        hb = [x for x in r.get("routines", []) if x.get("kind") == "check" and x.get("enabled")]
        return bool(hb), ", ".join(x["name"] for x in hb) or "no enabled fingerprint heartbeat"

    def c_github():
        login = gh_json("api", "user")["login"]
        tags = git("ls-remote", "--tags", "origin", BASELINE_TAG, FIX_TAG)
        wf = gh("workflow", "list", "-R", GH_REPO)
        ok = login == "sfc-gh-jrag" and BASELINE_TAG in tags and FIX_TAG in tags and "deploy to PROD" in wf and "open fix PR" in wf
        return ok, f"gh as {login}; tags {BASELINE_TAG}/{FIX_TAG} {'on origin' if BASELINE_TAG in tags and FIX_TAG in tags else 'MISSING'}; workflows present"

    def c_dcm_plan():
        out = dcm_from_tag(BASELINE_TAG, "plan")
        return "No changes" in out, f"PROD plan from {BASELINE_TAG}: " + ("no changes (PROD = baseline)" if "No changes" in out else out.strip()[-120:])

    for n, f in [("Connection hcls_demo", c_conn), ("Warehouse GOAL_DRIVEN_DEMO_WH", c_wh),
                 ("Plan Ops app /healthz", c_app), ("Plan Ops MCP tools", c_mcp), ("Mirror lag", c_lag),
                 ("SnowBots gd-* bots", c_bots), ("CoS fingerprint heartbeat", c_heartbeat),
                 ("Approvals watcher", c_watch), ("Slack auth", c_slack), ("Jira auth", c_jira),
                 ("GitHub (gh, tags, workflows)", c_github), ("DCM PROD = demo-baseline", c_dcm_plan)]:
        chk(n, f)
    def c_goal_api():
        c, r = http("GET", SNOWBOTS + f"/goals?botId={GOAL_BOT}")
        spec = proposals()
        return c == 200 and "goals" in r and len(spec) == 1, f"SnowBots /goals reachable; {len(spec)} proposal (G1 only) in zoom_pickup/goal_proposals.json"

    chk("v1.3 goal API + proposals", c_goal_api)
    rc = table(rows)
    print("\nDay-0 data:")
    return verify() or rc


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "reset"
    if cmd == "reset":
        _lock = run_lock("reset") if "--yes" in sys.argv else None  # a dry run changes nothing, so it needs no lock
        sys.exit(reset("--yes" in sys.argv))
    if cmd == "verify":
        sys.exit(verify())
    if cmd == "preflight":
        sys.exit(preflight())
    if cmd == "dq-incident":
        sys.exit(dq_incident())
    if cmd == "remediate":
        sys.exit(remediate(*sys.argv[2:4]))
    if cmd == "fixit-pr":
        sys.exit(fixit_pr(sys.argv[2]))
    if cmd == "release":
        sys.exit(release(sys.argv[2]))
    if cmd == "replay":
        sys.exit(replay())
    if cmd == "goal-proposals":
        sys.exit(goal_proposals(" ".join(sys.argv[2:]) or None))
    if cmd == "goal-spec":
        sys.exit(goal_spec(sys.argv[2], sys.argv[3], sys.argv[4], " ".join(sys.argv[5:]) or None))
    if cmd == "goal-ack":
        sys.exit(goal_ack(*sys.argv[2:7]))
    if cmd == "goals":
        sys.exit(goals_cmd())
    if cmd == "goal-check":
        sys.exit(goal_check())
    if cmd == "console-agent":
        sys.exit(console_agent())
    if cmd == "console-fact":
        sys.exit(console_fact(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None))
    if cmd == "monitor-setup":
        sys.exit(monitor_setup())
    if cmd == "decision":
        sys.exit(decision(sys.argv[2], " ".join(sys.argv[3:])))
    if cmd == "say":
        sys.exit(say(sys.argv[2], sys.argv[3], " ".join(sys.argv[4:])))
    sys.exit(__doc__)
