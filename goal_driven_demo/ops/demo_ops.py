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
  demo_ops.py mlr-definition                     CoS: the governed MLR from Enterprise Context (Business Ontology node + semantic view), live
  demo_ops.py personas                           CoS: the persona directory (role, person, approval channel, what they own) as JSON
  demo_ops.py propose-goal --channel <id> --owner "<role>" --key G1 --file <draft.json> [--dry-run]
                                      CoS: post ITS OWN goal draft {title, target, guardrails, owner_role, owner_name, source_lines[],
                                      cadence, rationale} to the owner's channel (checked against GD_PERSONA_DIRECTORY). No goal text in code.
  demo_ops.py goal-spec <G> <who> <reply_ts> [adjust text]   CoS, after approve/adjust: goal_manage create args from the stored draft
  demo_ops.py goal-ack <G> <approve|adjust|reject> <reply_ts> [goal_id] [who]   CoS: record + thread ack
  demo_ops.py goals                              list the CoS demo goals and proposal state
  demo_ops.py goal-check                         CoS on a heartbeat wake: start a check on each live demo goal
  demo_ops.py claim <scope> [--key K] [--by who] first caller wins (JSON claimed true/false + stored result); scope 'wake'
                                      keys on the live fingerprint, any other scope (brief-<bot>, handle) on the live breach
  demo_ops.py claim-done <scope> [--key K] "<result>"   store the result a later claimer of the same key gets back
  demo_ops.py brief <bot> [--purpose investigate|fix|cleanup|followup:<topic>]   CoS: one-time token to brief a specialist;
                                      exit 3 'already briefed at hh:mm:ss' = send nothing
  demo_ops.py accept-brief <me> <token> specialist: first command on any CoS message; exit 3 = do nothing, no reply
  demo_ops.py code-lock on|off|check   tracked repo files read-only during a demo; check lists any edited file

Scope guards (hard-coded on purpose):
  Goals  only goals owned by gd-demo-chief-of-staff (Day 0 = none; they exist only after approval)
  Slack  only the three #demo-gd-* channels below
  Jira   only COCD issues labelled gd-demo, never PROTECTED_JIRA
  Tasks  only tasks in the demo projects created by a gd-* bot or the watcher ("[GD run]")
  Drive  only run-created memos in the demo folder; the seed files are never modified
Secrets are read at call time and never printed.
"""
import json
import re
import threading, os, shutil, subprocess, sys, time, tomllib, urllib.parse, urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gd_mcp  # noqa: E402

gd_mcp.SUFFIX["drive"] = "/default/n-google-drive/mcp"

CONN = os.environ.get("CONN", "hcls_demo")
APP = "https://fhb4ovyg-sfsenorthamerica-hcls-demo.snowflakecomputing.app"
SNOWBOTS = os.environ.get("SNOWBOTS_URL", "http://localhost:8787")
STATE = os.path.join(HERE, "..", ".demo_state")
BOTS_HOME = os.path.expanduser("~/.snowflake/bots/bots")
GOLDEN_NOTES = os.path.expanduser("~/.snowflake/bots/gd_notes_golden")  # known-good notes per demo bot, restored at each reset

# One channel per person the Chief of Staff works with, plus its own for general updates (Jeevan 2026-12-21).
CA_CH, DS_CH, CO_CH, COS_CH = "C0CUPHCPC0H", "C0D02285QHW", "C0D02284X7A", "C0CURBWSFQC"
SLACK_CHANNELS = {CA_CH: "#demo-gd-chief-actuary", DS_CH: "#demo-gd-data-steward", CO_CH: "#demo-gd-code-owner",
                  COS_CH: "#demo-gd-chief-of-staff"}
APPROVAL_CHS = (CA_CH, DS_CH)  # the channels where a person's "approve" reply counts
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
# [Goal proposal] in #demo-gd-chief-actuary. The fingerprint heartbeat routine stays enabled at Day 0.
GOAL_BOT = "gd-demo-chief-of-staff"
PROPOSAL_TAG = "[Goal proposal]"
# Scene 0 is agentic (2026-12-23): the bot infers the goal from the transcript and its owner; the owner's channel comes from
# this directory, never from a constant. goal_proposals.json in zoom_pickup is retired.
PERSONA_DIR = "GOAL_DRIVEN_DEMO.CORE.GD_PERSONA_DIRECTORY"
TRANSCRIPT = os.path.join(HERE, "..", "zoom_pickup", "meeting_transcript.json")
DRAFT_REQUIRED = ("title", "target", "guardrails", "owner_role", "owner_name", "source_lines", "cadence")  # + rationale (optional)
GOAL_PREFIX = "[GD demo] "  # machine prefix added by goal-spec; downstream (reset, goal-check, console) scopes demo goals by it
# The check routine passes only its TITLE to the woken turn ('Check "<title>" changed' + before/now), so the
# title carries the instruction. Reset restores it, keeps it enabled and runs it once so its baseline is Day 0.
HEARTBEAT = "goal-driven-demo-heartbeat-watch-cdao-chief-actu"
WATCH_SCHEDULE = "* * * * *"  # while a demo goal is live
HEARTBEAT_TITLE = ("GD heartbeat. FIRST `demo_ops.py claim wake`: claimed false = another turn has this change, end silently. "
                   "Scorecard changed (read it first: out of band is a breach, back in band a recovery): run the goal plan (gd-goal-steward) now for the live approved "
                   "[GD demo] goals (demo_ops.py goals, then goal-check, then run-progress: trust ONLY run-progress about what this run already briefed, never earlier chat lines, which can be from a previous run; then plan + delegate). Recovered to on_track: "
                   "verify and close. No live goals: end silently")


# ---------- helpers ----------
def _json_safe(v):
    """Connector values -> what `snow sql --format json` returned (numbers stay numbers, dates become strings)."""
    import datetime as _dt, decimal
    if isinstance(v, decimal.Decimal):
        return int(v) if v == v.to_integral_value() else float(v)
    if isinstance(v, (_dt.date, _dt.datetime, _dt.time)):
        return v.isoformat(sep=" ") if isinstance(v, _dt.datetime) else v.isoformat()
    return v


_SQL_SHARED = None
_SQL_INIT = threading.Lock()


def sq(sql):
    """One shared connector session per process (a `snow sql` subprocess per statement cost ~3 s each: reset took 4+ min).
    Multi-statement text returns the last statement's rows, as `snow sql` did. GD_SNOW_CLI=1 restores the old path."""
    if os.environ.get("GD_SNOW_CLI") == "1":
        r = subprocess.run(["snow", "sql", "-c", CONN, "--format", "json", "-q", sql], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError((r.stderr or r.stdout).strip()[-400:])
        out = json.loads(r.stdout or "[]")
        return out[-1] if out and isinstance(out[0], list) else out
    import snowflake.connector
    global _SQL_SHARED
    with _SQL_INIT:  # one shared session for every thread: a login costs ~7 s, a query on an open session ~0.15 s
        if _SQL_SHARED is None or _SQL_SHARED.c is None or _SQL_SHARED.c.is_closed():
            _SQL_SHARED = _Sf(); _SQL_SHARED.q("SELECT 1")
        sf = _SQL_SHARED
    try:
        rows = None
        for cur in sf.c.execute_string(sql, cursor_class=snowflake.connector.DictCursor):
            rows = cur.fetchall() if cur.description else []
        return [{k: _json_safe(v) for k, v in r.items()} for r in (rows or [])]
    except snowflake.connector.errors.Error as e:
        raise RuntimeError(str(e)[-400:])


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


def personas():
    rows = sq(f"SELECT role, person_name, decision_rights, slack_channel_id, slack_channel_name, slack_user_id FROM {PERSONA_DIR} ORDER BY role")
    out = []
    for r in rows:
        p = {k.lower(): v for k, v in r.items()}
        if isinstance(p.get("decision_rights"), str):
            try:
                p["decision_rights"] = json.loads(p["decision_rights"])
            except ValueError:
                p["decision_rights"] = [p["decision_rights"]]
        out.append(p)
    return out


def personas_cmd():
    print(json.dumps(personas(), indent=1))
    return 0


def _norm(t):
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


def _needs_input(why, **kw):
    """The bot must not guess: nothing is posted, the caller asks in #demo-gd-chief-of-staff instead."""
    print(json.dumps({"ok": False, "posted": False, "needs_input": why, **kw}, indent=1))
    return 3


def resolve_owner(role, channel):
    """owner role + the channel the bot chose -> the directory row, or why not. The directory is the only source."""
    ps = personas()
    rows = [p for p in ps if _norm(p["role"]) == _norm(role)]
    if not rows:
        return None, f"owner role {role!r} is not in the persona directory ({', '.join(p['role'] for p in ps)})"
    p = rows[0]
    if not p["slack_channel_id"]:
        return None, f"persona {p['role']!r} has no Slack channel ({'; '.join(p['decision_rights'] or [])})"
    if p["slack_channel_id"] == COS_CH or p["slack_channel_id"] not in SLACK_CHANNELS:
        return None, f"{p['slack_channel_name'] or p['slack_channel_id']} is not an approval channel for a goal"
    if channel != p["slack_channel_id"]:
        return None, f"channel {channel} is not the {p['role']}'s channel in the directory ({p['slack_channel_id']} {p['slack_channel_name']})"
    return p, None


def _clean_title(t):
    return re.sub(r"^\s*\[GD demo\]\s*", "", t or "").strip()


def validate_draft(g):
    """Structure + grounding checks on the bot's own draft. Returns a list of problems (empty = valid)."""
    g.setdefault("owner_name", g.get("owner_person"))
    bad = [f"missing {k}" for k in DRAFT_REQUIRED if not g.get(k)]
    if bad:
        return bad
    if not _clean_title(g["title"]):
        bad.append("title is empty")
    if len(str(g["cadence"]).split()) != 5:
        bad.append("cadence must be five-field cron")
    try:
        lines = {int(x["n"]): x for x in json.load(open(g.get("transcript_path") or TRANSCRIPT))["lines"]}
    except Exception as e:  # noqa: BLE001
        return bad + [f"cannot read the transcript: {e}"]
    owner_said = False
    for c in g["source_lines"]:
        n = c.get("n") if isinstance(c, dict) else c
        try:
            n = int(n)
        except (TypeError, ValueError):
            bad.append(f"source line {c!r} has no line number n"); continue
        if n not in lines:
            bad.append(f"cited line {n} is not in the transcript"); continue
        q = c.get("quote") if isinstance(c, dict) else None
        if q and _norm(q) not in _norm(lines[n]["line"]):
            bad.append(f"line {n}: quote {q!r} is not what was said ({lines[n]['line']!r})")
        if _norm(g["owner_name"]) in _norm(lines[n]["speaker"]):
            owner_said = True
    if not owner_said:
        bad.append(f"no cited line is spoken by {g['owner_name']}: the owner must be who decided")
    return bad


def _quote(c, lines):
    n = int(c["n"] if isinstance(c, dict) else c)
    return n, (c.get("quote") if isinstance(c, dict) and c.get("quote") else lines.get(n, {}).get("line", ""))


def propose_goal(path, channel, owner, key, dry_run=False):
    """Post the Chief of Staff's OWN goal draft (inferred from the transcript) to the owner's channel, which must match
    GD_PERSONA_DIRECTORY, with the governed Enterprise Context MLR line appended. No goal content lives in code.
    Idempotent per Day 0 and key."""
    try:
        g = json.load(open(path))
    except Exception as e:  # noqa: BLE001
        raise SystemExit(f"draft {path}: {e}")
    g["owner_role"] = g.get("owner_role") or owner
    if _norm(g["owner_role"]) != _norm(owner):
        return _needs_input(f"--owner {owner!r} differs from the draft's owner_role {g['owner_role']!r}")
    if not re.fullmatch(r"G\d+", key or ""):
        return _needs_input("--key must look like G1")
    bad = validate_draft(g)
    if bad:
        return _needs_input("draft is not valid; fix it from the transcript or ask in #demo-gd-chief-of-staff", problems=bad)
    p, why = resolve_owner(owner, channel)
    if not p:
        return _needs_input(why + ". Do not guess an approver: ask in #demo-gd-chief-of-staff who owns this goal.", owner_role=owner)
    st = load_state("goal_proposals.json", {"posts": {}})
    if key in st["posts"] and not dry_run:
        x = st["posts"][key]
        print(json.dumps({"ok": True, "posted": False, "already_posted": x["ts"], "channel": x["channel"], "key": key}))
        return 0
    if not dry_run:  # the console shows this read as its own live step
        set_facts(_Sf(), {"mlr_reading": (json.dumps({"started_at": datetime.now(timezone.utc).isoformat()}), None)})
    mlr = mlr_definition_logged("goal proposal") if not dry_run else mlr_definition()
    if not dry_run:
        time.sleep(6)
    try:
        tl = {int(x["n"]): x for x in json.load(open(g.get("transcript_path") or TRANSCRIPT))["lines"]}
    except Exception:  # noqa: BLE001
        tl = {}
    cites = "; ".join(f"line {n}: \u201c{q}\u201d" for n, q in (_quote(c, tl) for c in g["source_lines"]))
    title = _clean_title(g["title"])
    # Slack style guide: business point first, traced to the transcript, one ask, signed by role. Wording is the bot's.
    text = (f"{PROPOSAL_TAG} {key}: *{title}*\n"
            f"*Target:* {g['target']}\n*Guardrails:* {g['guardrails']}\n"
            + (f"{g['rationale']}\n" if g.get("rationale") else "")
            + f"_From the meeting ({g['owner_name']}, {p['role']}): {cites}_\n{mlr_definition_slack(mlr)}\n"
            "Nothing is watching this yet; it starts the moment you approve it here.\n"
            f"<@{p.get('slack_user_id') or 'U06SVUSNE72'}> *Reply approve, adjust <change> or hold.* \u2014 Chief of Staff")
    if dry_run:
        print(json.dumps({"ok": True, "dry_run": True, "posted": False, "key": key, "channel": channel,
                          "channel_name": p["slack_channel_name"], "owner": f"{g['owner_name']}, {p['role']}",
                          "would_post": text}, indent=1))
        return 0
    r = slack("chat.postMessage", channel=channel, text=text)
    if not r.get("ok"):
        raise SystemExit(f"post {key}: {r.get('error')}")
    g["title"] = title
    st["posts"][key] = {"ts": r["ts"], "status": "PROPOSED", "meeting": g.get("source_meeting") or "Q1 MA Pricing Review",
                        "channel": channel, "channel_name": p["slack_channel_name"], "owner_role": p["role"],
                        "owner_person": g["owner_name"], "persona_source": PERSONA_DIR, "draft": g, "mlr_definition": mlr,
                        "posted_at": datetime.now(timezone.utc).isoformat()}
    save_state("goal_proposals.json", st)
    set_facts(_Sf(), {"goal_proposal": (json.dumps({"key": key, "title": title, "target": g["target"], "guardrails": g["guardrails"],
                                                     "owner_role": p["role"], "owner_person": g["owner_name"], "channel": channel,
                                                     "channel_name": p["slack_channel_name"], "persona_source": PERSONA_DIR,
                                                     "mlr_term": MLR_TERM, "mlr_pct": mlr.get("mlr_pct")}), permalink(channel, r["ts"]))})
    print(json.dumps({"ok": True, "posted": True, "channel": channel, "channel_name": p["slack_channel_name"], "proposal_ts": r["ts"],
                      "key": key, "goals_now": len(demo_goals()), "mlr_definition_from": f"{MLR_TERM} -> {MLR_SV}",
                      "mlr_pct": mlr["mlr_pct"]}))
    return 0


def proposal_channels():
    """Channels holding a [Goal proposal] since the last reset (the watcher reads replies there)."""
    return sorted({p["channel"] for p in load_state("goal_proposals.json", {"posts": {}})["posts"].values() if p.get("channel")})


MLR_TERM = "Finance and Actuarial.Rolling 3-Month MLR"   # Business Ontology node (termId 116324238661)
MLR_SV = "GOAL_DRIVEN_DEMO.CORE.GD_SV_MLR"                # semantic view bound to it (metric MLR.ROLLING_3M_MLR_PCT)


def mlr_definition():
    """The MLR definition read live from Enterprise Context: the governed Business Ontology node, the semantic view metric
    it is bound to, and the latest close computed through that semantic view. Raises if either is unreachable: the goal
    must never be defined from a hard-coded formula."""
    t = json.loads(val(f"SELECT SYSTEM$GET_ONTOLOGY_TERM('{MLR_TERM}')"))
    if t.get("error") or t.get("status") != "ACTIVE":
        raise SystemExit(f"Business Ontology node {MLR_TERM!r} not ACTIVE: {str(t)[:200]}")
    rows = sq(f"SELECT * FROM SEMANTIC_VIEW({MLR_SV} DIMENSIONS mlr.service_month "
              "METRICS mlr.rolling_3m_mlr_pct, mlr.incurred_claims, mlr.earned_premium, mlr.ibnr_reserve) ORDER BY 1 DESC LIMIT 3")
    if not rows:
        raise SystemExit(f"semantic view {MLR_SV} returned no rows")
    cur = rows[0]
    months = sorted(r["SERVICE_MONTH"][:7] for r in rows)
    inc, prem, ibnr = (sum(float(r[k]) for r in rows) for k in ("INCURRED_CLAIMS", "EARNED_PREMIUM", "IBNR_RESERVE"))
    return {"term": t["name"], "domain": "Finance and Actuarial", "termId": t.get("termId"),
            "description": t.get("description"), "formula": t.get("formula"), "semantic_view": MLR_SV,
            "metric": "MLR.ROLLING_3M_MLR_PCT", "close_month": cur["SERVICE_MONTH"][:7],
            "mlr_pct": round(float(cur["ROLLING_3M_MLR_PCT"]), 2), "window": f"{months[0]} to {months[-1]}",
            "incurred_m": round(inc / 1e6, 2), "ibnr_m": round(ibnr / 1e6, 2), "premium_m": round(prem / 1e6, 2)}


def mlr_definition_logged(used_for):
    """mlr_definition() plus a console fact proving the read happened (key mlr_definition, cleared at each reset)."""
    d = mlr_definition()
    d["used_for"], d["read_at"] = used_for, datetime.now(timezone.utc).isoformat()
    set_facts(_Sf(), {"mlr_definition": (json.dumps(d), None)})
    return d


def mlr_definition_slack(d):
    """Plain-language calculation line for the Chief Actuary (Slack style: no SQL, IDs or object names)."""
    return (f"_How MLR is measured:_ the governed *{d['term']}* from Enterprise Context (Business Ontology, backed by a "
            f"semantic view): claims paid to date plus IBNR, over earned premium, for the 3 months ending at the close. "
            f"Latest close {d['close_month']}: *{d['mlr_pct']:.2f}%* (${d['incurred_m']:.2f}M incurred, of which "
            f"${d['ibnr_m']:.2f}M IBNR, on ${d['premium_m']:.2f}M premium, {d['window']}).")


def mlr_definition_cmd():
    print(json.dumps(mlr_definition_logged("chief of staff read"), indent=1))
    return 0


def proposal_key_for(ts):
    for k, v in load_state("goal_proposals.json", {"posts": {}})["posts"].items():
        if v["ts"] == ts:
            return k


def goal_spec(key, who, reply_ts, adjust=None):
    """Exact args for snowbots_goal_manage action=create, with the approval recorded in the goal."""
    st = load_state("goal_proposals.json", {"posts": {}})["posts"].get(key)
    if not st or not st.get("draft"):
        raise SystemExit(f"no [Goal proposal] {key} posted since the last reset (propose-goal records the draft)")
    g = st["draft"]
    at = datetime.fromtimestamp(float(reply_ts), timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ") if reply_ts else "?"
    target = g["target"] + (f". Owner adjustment: {adjust}" if adjust else "")
    d = mlr_definition_logged("goal definition")
    mdef = (f"MLR definition (Enterprise Context): Business Ontology metric '{MLR_TERM}' (termId {d['termId']}), "
            f"bound to semantic view {MLR_SV} metric {d['metric']}. Formula: {d['formula']}. At definition the "
            f"{d['close_month']} close read {d['mlr_pct']:.2f}%.")
    approval = (f"Approved by {who} in {st['channel_name']} (reply ts {reply_ts}, {at}) on [Goal proposal] "
                f"{st.get('ts', '?')}; source meeting: {st.get('meeting', 'Q1 MA Pricing Review')}.")
    print(json.dumps({
        "action": "create", "type": "maintain", "title": GOAL_PREFIX + _clean_title(g["title"]), "cadence": g["cadence"],
        "intent": f"{st['owner_role']} ({g['owner_name']}) goal from the {st.get('meeting', 'Q1 MA Pricing Review')}: {target}. {approval}",
        "criteria": f"Target: {target}. {mdef} Guardrails: {g['guardrails']}. Owner: {g['owner_name']}, {st['owner_role']}. "
                    f"From the transcript: " + "; ".join(f"line {c['n'] if isinstance(c, dict) else c}" + (f" {c['quote']!r}" if isinstance(c, dict) and c.get('quote') else "") for c in g['source_lines'])
                    + (f". Why: {g['rationale']}" if g.get("rationale") else "") + f". {approval}",
        "strategy": ("Read GOAL_DRIVEN_DEMO.CORE.GD_SCORECARD_SNAPSHOT (snow sql -c hcls_demo, warehouse GOAL_DRIVEN_DEMO_WH) "
                     "for this goal's metric only (ord 1 MLR, which must equal the governed metric in " + MLR_SV + "; outpatient PMPM may be cited as a driver, never as a goal status) and report the outcome (baseline / unchanged / changed / attention / achieved) "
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
        short = p.get("draft", {}).get("short") or "goal"
        text = (f"[CoS] Approved{' with your change' if verb == 'adjust' else ''}, so the {short} is live. "
                "We check it every weekday at 9:00 and the moment the numbers move. \u2014 Chief of Staff")
        p.update(status="LIVE", goal_id=goal_id, approved_by=who, reply_ts=reply_ts, verb=verb,
                 approved_at=datetime.now(timezone.utc).isoformat())
    elif verb == "reject":
        text = "[CoS] On hold, so we have not started this goal. \u2014 Chief of Staff"
        p.update(status="REJECTED", reply_ts=reply_ts)
    else:
        raise SystemExit("verb must be approve, adjust or reject")
    r = slack("chat.postMessage", channel=p["channel"], thread_ts=p["ts"], text=text)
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


def heartbeat_capped(hb=None):
    """The check routine allows at most 48 AI runs a UTC day (SnowBots limit, cannot be raised). Once used up, a scorecard
    change wakes nobody and its baseline stops moving (2026-12-21: reset waited 8 min for a Day-0 baseline that never came)."""
    hb = hb if hb is not None else (heartbeat() or {})
    cs = hb.get("checkState") or {}
    return cs.get("aiRunsDay") == datetime.now(timezone.utc).strftime("%Y-%m-%d") and int(cs.get("aiRuns") or 0) >= int(hb.get("maxAiRunsPerDay") or 48)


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
    save_state("watch_fallback.json", {"fp": fp})  # the console agent's own baseline, used when the routine is capped
    if heartbeat_capped(hb):
        print("   heartbeat capped for today (48 AI runs, resets 00:00 UTC): the console agent wakes the Chief of Staff on changes instead")
    elif fp not in base:  # a run on the Day-0 fingerprint; with no goals the CoS ends silently
        # The run can queue behind the CoS finishing the last run's wrap-up (2026-12-20: 'baseline not Day 0' after a
        # single 300 s wait), so ask again every 90 s, for up to 8 min.
        c, t0, last = None, time.time(), 0
        while time.time() - t0 < 480 and fp not in ((heartbeat() or {}).get("checkState") or {}).get("summary", ""):
            if time.time() - last > 90:
                c, r = http("POST", SNOWBOTS + f"/bots/{GOAL_BOT}/routines/{HEARTBEAT}/run", body={}); last = time.time()
            time.sleep(2)
        print(f"   heartbeat baseline run: HTTP {c}, baseline now {'Day 0' if fp in ((heartbeat() or {}).get('checkState') or {}).get('summary', '') else 'NOT updated'}")
    # The watch belongs to the goal: off between demos (no idle AI runs), on every minute once the Chief Actuary approves
    # the goal (console agent, watch_sync), off again when the goal closes. The Day-0 baseline above is what it compares to.
    c, _ = http("PATCH", SNOWBOTS + f"/bots/{GOAL_BOT}/routines/{HEARTBEAT}", body={"enabled": False, "schedule": WATCH_SCHEDULE})
    print(f"   goal watch off until the goal is approved (then every minute): HTTP {c}")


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
    started = datetime.now(timezone.utc).isoformat()
    if execute:  # keep the finished run's per-step timings before the facts are cleared (2026-12-21)
        try:
            tv = val(f"SELECT value FROM {CORE}.GD_CONSOLE_FACTS WHERE key = 'step_timings'")
            if tv:
                with open(os.path.join(STATE, "step_timings_history.jsonl"), "a") as fh:
                    fh.write(json.dumps({"saved_at": started, **json.loads(tv)}) + "\n")
        except Exception as e:  # timings are diagnostic: never block the reset
            print("   timings archive:", str(e)[:120])
    if execute:  # first thing: every fact refresh from now on counts only this run (2026-12-20: #17 leaked into run 11)
        save_state("last_reset.json", {"at": started, "running": True})

    timings = {}

    progress = {"_at": started}  # the console shows only the report of the reset it started

    def report(name, st):
        """Live reset progress for the app's panel (fact reset_progress; the console stage keeps it)."""
        progress[name] = st
        if execute:
            try:
                sq(f"MERGE INTO {CORE}.GD_CONSOLE_FACTS t USING (SELECT 'reset_progress' k, '{json.dumps(progress)}' v) s "
                   "ON t.key = s.k WHEN MATCHED THEN UPDATE SET value = s.v, updated_ts = CURRENT_TIMESTAMP()::TIMESTAMP_NTZ "
                   "WHEN NOT MATCHED THEN INSERT (key, value) VALUES (s.k, s.v)")
            except Exception as e:  # progress is cosmetic: never fail the reset over it
                print("   progress:", str(e)[:120])

    def guard(name, fn):
        t0 = time.time()
        report(name, "running")
        try:
            fn()
        except SystemExit as e:
            errors.append(f"{name}: {e}"); print(f"   ERROR {e}")
        except Exception as e:  # keep going: every other item still resets
            errors.append(f"{name}: {e}"); print(f"   ERROR {e}")
        finally:
            timings[name] = round(time.time() - t0, 1); print(f"   [{name}: {timings[name]}s]", flush=True)
            report(name, "error" if any(e.startswith(name + ":") for e in errors) else "done")

    def online():
        """Fail in seconds, not minutes, when the laptop is offline: every later stage calls Slack, Jira, GitHub or the UM app."""
        import socket
        down = []
        for h in ("slack.com", "api.github.com", "snowflake.atlassian.net", urllib.parse.urlparse(APP).hostname):
            try:
                socket.create_connection((h, 443), timeout=5).close()
            except OSError as e:
                down.append(f"{h} ({e.__class__.__name__})")
        if down:
            raise SystemExit("laptop is offline, cannot reach " + ", ".join(down) + ": check Wi-Fi/VPN, then press Reset again")

    def quiesce():
        # A bot still finishing the last run (e.g. 'UM accepted: activate + monitor') would see the fresh Day-0 numbers
        # and post into the clean channels after the marker (2026-12-20).
        # 2026-12-21 (Jeevan): don't wait for them, stop them. Cancel every in-flight GD_ bot turn (the UI Stop button,
        # via ops/cancel_bot_turns.mjs), re-checking for up to 60 s because a cancelled delegation can queue a follow-up.
        step("0. Stop the demo bots' in-flight work")
        # Restoring Day 0 moves MLR 88.66 -> 86.83; with last run's goal still live the heartbeat reads that as
        # "recovered" and posts 'Goal met' after the Slack clear (2026-12-20). Pause it and drop the goals first, before stopping the bots so nothing new starts;
        # step 9 (heartbeat_day0) turns it back on and takes the Day-0 baseline.
        if execute:
            c, _ = http("PATCH", SNOWBOTS + f"/bots/{GOAL_BOT}/routines/{HEARTBEAT}", body={"enabled": False})
            print(f"   heartbeat paused: HTTP {c}")
            for g in demo_goals(archived=True):
                c, _ = http("DELETE", SNOWBOTS + "/goals/" + g["id"])
                print(f"   deleted goal {g['id']} early: HTTP {c}")
        t0 = time.time()
        while True:
            try:
                r = subprocess.run(["node", os.path.join(HERE, "cancel_bot_turns.mjs")] + ([] if execute else ["--dry-run"]),
                                   capture_output=True, text=True, timeout=120)
                res = json.loads(r.stdout.strip().splitlines()[-1])
            except Exception as e:
                print(f"   cancel helper failed: {str(e)[:120]}"); break
            for x in res["busy"]:
                print(f"   {'cancelled' if execute else 'would cancel'} {x['bot']}: {x['title']}")
            for e in res["errors"]:
                print(f"   cancel error: {e[:120]}")
            if not res["busy"] or not execute:
                print(f"   {len(res['busy'])} bot turn(s) busy" + ("" if res["busy"] else ", quiet") + f" after {int(time.time() - t0)}s")
                break
            if time.time() - t0 > 60:
                print(f"   still busy after 60s, continuing"); break
            time.sleep(5)

    def brains():
        # Fresh start for every GD_ bot chat that carries context (the UI's "Fresh start" = /chats/reset-brain-session):
        # peer chats are reused run after run and grew past 150K tokens, which slows every turn (Jeevan 2026-12-21).
        step("11. Fresh start for the demo bots' conversations")
        # Notes outlive a fresh start: a bot's note from one run ("wrote GD_OPTIONS by hand", 2026-12-22) steered the next.
        # Put every demo bot's notes back to the known-good copy, and drop notes a run added. Update the copy with any
        # deliberate rule change: GOLDEN_NOTES/<bot>/<note>.md.
        if execute and os.path.isdir(GOLDEN_NOTES):
            n_put = n_drop = 0
            for b in GD_BOTS:
                src, dst = os.path.join(GOLDEN_NOTES, b), os.path.join(BOTS_HOME, b, "notes")
                if not os.path.isdir(src) or not os.path.isdir(dst):
                    continue
                keep = set(os.listdir(src))
                for fn in os.listdir(dst):
                    if fn.endswith(".md") and fn not in keep:
                        os.remove(os.path.join(dst, fn)); n_drop += 1
                for fn in keep:
                    shutil.copy2(os.path.join(src, fn), os.path.join(dst, fn)); n_put += 1
            print(f"   notes: {n_put} restored from the known-good copy, {n_drop} run notes removed")
        with urllib.request.urlopen(SNOWBOTS + "/sessions", timeout=30) as r:
            ss = [x for x in json.load(r)["sessions"] if x.get("personaId") in GD_BOTS and x.get("chatUri") and (x.get("projectionTokens") or 0) > 0]
        chats = sorted({x["chatUri"] for x in ss})
        print(f"   {len(chats)} conversations with context ({sum(x.get('projectionTokens') or 0 for x in ss) // 1000}K tokens)")
        if not execute or not chats:
            return
        from concurrent.futures import ThreadPoolExecutor
        def one(c):
            return http("POST", SNOWBOTS + "/chats/reset-brain-session", body={"chatUri": c})[0] == 200
        with ThreadPoolExecutor(8) as ex:
            ok = sum(ex.map(one, chats))
        print(f"   fresh start: {ok}/{len(chats)}")
        if ok < len(chats):
            raise SystemExit(f"{len(chats) - ok} conversations could not be reset")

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
                time.sleep(2)
            print(f"   ops reset ok; mirror empty after {int(time.time() - t0)}s")

    def slack_clear():
        step("3. Slack demo channels (only " + ", ".join(SLACK_CHANNELS.values()) + ")")
        cfg = slack_cfg(); bot_uid = cfg["botUserId"]; utok = slack_user_token()
        for ch, name in SLACK_CHANNELS.items():
            msgs = channel_messages(ch)
            todo = []
            for m in msgs:
                if m.get("subtype") in ("channel_join", "channel_purpose", "channel_topic", "tombstone"):
                    continue  # system messages cannot be deleted
                todo.append(m)
                if m.get("reply_count"):
                    todo += thread_replies(ch, m["ts"])
            own = [m for m in todo if m.get("user") == bot_uid or m.get("bot_id")]
            user = [m for m in todo if m not in own]
            print(f"   {name}: {len(todo)} messages ({len(own)} by the Slack app, {len(user)} by users)")
            if not execute:
                continue
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=4) as ex:  # 4 at a time stays inside Slack's chat.delete rate limit
                for m, r in zip(own, ex.map(lambda m: slack("chat.delete", channel=ch, ts=m["ts"]), own)):
                    if not r.get("ok") and r.get("error") != "message_not_found":
                        print("   app delete", m["ts"], r.get("error"))
            if utok:
                with ThreadPoolExecutor(max_workers=4) as ex:
                    res = list(ex.map(lambda m: slack("chat.delete", token=utok, channel=ch, ts=m["ts"]), user))
                bad = sum(not r.get("ok") and r.get("error") != "message_not_found" for r in res)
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
        from concurrent.futures import ThreadPoolExecutor

        def close_one(i):
            k, f = i["key"], i["fields"]
            assert k not in PROTECTED_JIRA
            print(f"   {k} [{f['status']['name']}] {f['summary'][:70]} -> close + relabel gd-demo-archived")
            if not execute:
                return
            # The Jira MCP exposes no delete: close the issue and drop the gd-demo label instead.
            if f["status"]["statusCategory"]["key"] != "done":
                tr = jira("getTransitionsForJiraIssue", {"issueIdOrKey": k}).get("transitions", [])
                done = next((t for t in tr if t["to"]["statusCategory"]["key"] == "done"), None)
                if done:
                    jira("transitionJiraIssue", {"issueIdOrKey": k, "transition": {"id": done["id"]}})
            labels = [l for l in f["labels"] if l != "gd-demo"] + ["gd-demo-archived"]
            jira("editJiraIssue", {"issueIdOrKey": k, "fields": {"labels": labels}})

        def protected_one(k):
            i = jira("getJiraIssue", {"issueIdOrKey": k, "fields": ["status"]})
            st = i["fields"]["status"]
            print(f"   {k} protected, status {st['name']}")
            if execute and k == "COCD-9" and st["statusCategory"]["key"] != "new":
                tr = jira("getTransitionsForJiraIssue", {"issueIdOrKey": k}).get("transitions", [])
                todo = next((t for t in tr if t["to"]["statusCategory"]["key"] == "new"), None)
                if todo:
                    jira("transitionJiraIssue", {"issueIdOrKey": k, "transition": {"id": todo["id"]}})
                    print("   COCD-9 reopened to", todo["to"]["name"])

        with ThreadPoolExecutor(max_workers=6) as ex:  # each ticket is ~3 calls of ~2 s: side by side, not in turn
            work = [ex.submit(close_one, i) for i in jira_issues(JIRA_RUN_JQL)] + [ex.submit(protected_one, k) for k in sorted(PROTECTED_JIRA)]
            for w in work:
                w.result()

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
        # seeds are checked once, in verify (was printed here too: +4.7 s)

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
        print("   mark every existing message in the approval channels as seen")
        if execute:
            save_state("watcher.json", {"seen_after": f"{time.time():.6f}", "handled": []})

    def console():
        step("10. v2 presenter console (GD_CONSOLE_COMMANDS history, GD_CONSOLE_FACTS links; config_* kept)")
        r = sq(f"SELECT (SELECT COUNT(*) FROM {CORE}.GD_CONSOLE_COMMANDS WHERE status <> 'RUNNING') c, "
               f"(SELECT COUNT(*) FROM {CORE}.GD_CONSOLE_FACTS WHERE key NOT LIKE 'config%') f")[0]
        print(f"   {r['C']} finished commands, {r['F']} facts")
        if execute:
            sq(f"DELETE FROM {CORE}.GD_CONSOLE_COMMANDS WHERE status <> 'RUNNING'")
            sq(f"DELETE FROM {CORE}.GD_CONSOLE_FACTS WHERE key NOT LIKE 'config%' AND key NOT IN ('agent_heartbeat', 'reset_progress')")

    # Stages run side by side where nothing depends on order (2026-12-20: one after another took ~80 s of the reset).
    # quiesce first (bots quiet); the code baseline (v1.2) after the data reset, since both touch intake; the Day-0
    # goal-watch baseline (goals) after the data reset, since it records the Day-0 numbers; verify last.
    groups = [[("quiesce", quiesce)],
              [("sim", sim), ("ops", ops), ("slack", slack_clear), ("jira", jira_clean), ("tasks", task_clean),
               ("drive", drive_clean), ("watcher", watcher), ("brains", brains)],
              [("v1.2", v12), ("goals", goals), ("console", console)]]
    if execute:  # nothing is touched if a service is unreachable: a half reset is worse than none
        report("quiesce", "running")  # first progress write at once, so the console shows the real stage from the start
        try:
            online()
        except SystemExit as e:
            print(f"   ERROR {e}", flush=True); report("quiesce", "error")
            save_state("last_reset.json", {"at": started, "errors": [str(e)], "timings": {}})
            raise
    for g in groups:
        ts = [threading.Thread(target=guard, args=(n, f), daemon=True) for n, f in g]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
    if execute:
        try:  # Round C2: the demo repo is read-only for the run (bots change code only through the Fix-it PR)
            code_lock("on")
        except Exception as e:
            errors.append(f"code-lock: {e}")
        t0 = time.time(); report("verify", "running"); rc = verify(errors); timings["verify"] = round(time.time() - t0, 1)
        report("verify", "done" if rc == 0 else "error")
        print("   reset stage timings (s):", json.dumps(timings), flush=True)
        save_state("last_reset.json", {"at": started, "errors": errors, "timings": timings})
        return rc
    print("\nDry run only: nothing changed.")
    return 1 if errors else 0


# ---------- verify ----------
def verify(prior_errors=()):
    step("VERIFY: Day 0")
    rows = []

    pending = []

    def run_chk(item, fn):
        try:
            ok, detail = fn()
        except SystemExit as e:
            ok, detail = False, str(e)
        except Exception as e:
            ok, detail = False, f"error: {e}"
        return (item, "PASS" if ok else "FAIL", detail)

    def chk(item, fn):  # queued, then run side by side (each check is a separate read)
        pending.append((item, fn))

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
            # join notices and "This message was deleted" tombstones cannot be deleted and are not leftovers
            old = sum(1 for m in msgs if float(m["ts"]) < last and m.get("subtype") not in ("channel_join", "tombstone"))
            return not newer, f"{len(newer)} after Day-0 marker" + (f"; {old} older user messages kept (posted outside demo_ops say)" if old else "")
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
        if not base and heartbeat_capped(hb) and (load_state("watch_fallback.json") or {}).get("fp") == fp:
            base = True  # capped for today: the console agent's own Day-0 baseline stands in (see watch_sync)
        return not hb.get("enabled") and ok_t and base, (f"{'ON (should be off until the goal is approved)' if hb.get('enabled') else 'off until the goal is approved'}; wake text "
                f"{'starts the plan' if ok_t else 'OUTDATED'}; baseline {'= Day-0 ' + fp if base else 'not Day 0 (reset runs it once)'}")

    chk("v1.3 no demo goals before approval", c_goals)
    chk("v1.3 goal watch: off at Day 0, plan wake text, Day-0 baseline", c_heartbeat)
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=8) as ex:
        rows.extend(ex.map(lambda a: run_chk(*a), pending))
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
    # Round B (2026-12-25): print the governed after-removal MLR (the remediation reruns the close, so it is the Day-0 level),
    # so no bot hand-estimates it (rb1: Data Quality estimated 87.47% 'on paid alone' and the plan read 'still above band').
    after = {"mlr_now": sc[1][0], "dup_paid_usd": int(e["DUP_PAID"]), "mlr_after_removal": DAY0["mlr"],
             "in_band_after_removal": 86 <= DAY0["mlr"] <= 87,
             "note": "mlr_after_removal is the MLR once the cleanup reruns the close (IBNR included); quote it, never a paid-only estimate"}
    push_dq_finding(e)
    found = jira_issues(f'project = COCD AND labels = "gd-demo" AND summary ~ "{DUP_BATCH}" AND statusCategory != Done')
    if found:
        k = found[0]["key"]
        push_jira_fact(k, found[0]["fields"]["status"]["name"])
        print(json.dumps({"key": k, "url": JIRA_BROWSE + k, "reused": True, "dup_lines": int(e["DUP_LINES"]), **after}))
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
            "**Needs approval from the Claims Data Steward** via the [Decision] in #demo-gd-data-steward.\n\n"
            "**Root-cause follow-up:** intake let a duplicate batch in; GD_Fixit_Engineer raises the intake guard as a GitHub PR.")
    r = jira("createJiraIssue", {"projectKey": "COCD", "issueTypeName": "Bug",
                                 "summary": f"[Incident] Duplicate claims batch {DUP_BATCH}: {int(e['DUP_LINES']):,} lines already loaded ({e['FEED']})",
                                 "description": desc, "contentFormat": "markdown",
                                 "additional_fields": {"parent": {"key": "COCD-8"}, "labels": ["gd-demo", "gd-data-incident"]}})
    k = r["key"]
    push_jira_fact(k, "To Do")
    print(json.dumps({"key": k, "url": JIRA_BROWSE + k, "reused": False, "dup_lines": int(e["DUP_LINES"]),
                      "original_batch": e["ORIGINAL_BATCH"], "op_pmpm_now": sc[2][0], **after}))
    return 0


def push_dq_finding(e):
    """The console shows what the Data Quality Bot actually found, the moment its check finds it (2026-12-27: the DQ step
    read 'No answer yet' long after DQ had reported). Best effort: the check itself never fails on the console write."""
    try:
        set_facts(_Sf(), {"dq_finding": (json.dumps({"lines": int(e["DUP_LINES"]), "batch": e["DUP_BATCH"], "original": e["ORIGINAL_BATCH"],
                                                     "paid": int(e["DUP_PAID"]), "at": int(time.time())}), None)})
    except Exception as x:  # noqa: BLE001
        print(time.strftime("%H:%M:%S"), "push fact dq_finding:", str(x)[:200], file=sys.stderr, flush=True)


def push_jira_fact(key, status):
    """The console shows the data incident the moment Data Quality files, reuses or resolves it (2026-12-28: COCD-136 was raised but
    the console's jira_link search kept failing on the Atlassian MCP, 'not permitted' / 'could not verify access', so the jira fact
    stayed empty). jira_link stays as the backup. Best effort: filing never fails on the console write."""
    try:
        set_facts(_Sf(), {"jira": (f"{key} {status}", JIRA_BROWSE + key)})
    except Exception as x:  # noqa: BLE001
        print(time.strftime("%H:%M:%S"), "push fact jira:", str(x)[:200], file=sys.stderr, flush=True)


def remediate(key, approval="Claims Data Steward approved the [Decision] in #demo-gd-data-steward"):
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
        push_jira_fact(key, done["to"]["name"])
    print(json.dumps({**r, "jira": key, "comment_id": c.get("id"), "resolved": bool(done)}, default=str))
    return 0


def fixit_pr(key):
    """Fix-it: rebuild the fix branch on top of main from tag demo-fix and open the PR via fixit_open_pr.yml.
    One at a time: the Fix-it Bot and the agent's stall hand-off both called this 25 s apart (2026-12-20) and the
    second workflow run failed with 'a pull request already exists' (a red X in GitHub). The lock makes the second
    caller wait, then reuse the PR the first one opened."""
    import fcntl
    os.makedirs(STATE, exist_ok=True)
    with open(os.path.join(STATE, "fixit_pr.lock"), "a+") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        return _fixit_pr(key)


def _fixit_pr(key):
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
    # every opened PR pings the code owner in their channel; the approval itself is the GitHub review (2026-12-21)
    if not any("Code review needed" in m.get("text", "") for m in since_marker(CO_CH)):
        say(CO_CH, "-", f"[CoS] Code review needed for {key}: <{url}|PR #{prs[0]['number']}>. It stops the same claims file "
                        "from loading twice. Please review and approve it in GitHub. \u2014 Chief of Staff")
    print(json.dumps({"pr": prs[0]["number"], "url": url, "reused": False, "seconds": int(time.time() - t0)}))
    return 0


def latest_run(workflow, after, sha=None):
    runs = gh_json("run", "list", "-R", GH_REPO, "--workflow", workflow, "-L", "8",
                   "--json", "databaseId,status,conclusion,createdAt,url,headSha") or []
    runs = [r for r in runs if r["createdAt"] >= after and (sha is None or r.get("headSha") == sha)]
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


def _approval_guard(channel, thread_ts, text):
    """Approval threads get exactly one 'Done' / 'Approved' reply, and every $ figure in them must be a real option's
    (run 12, 2026-12-21: two 'Done' replies, and 'prior authorization ... $1.5M a year' for the approved $118.5M OPT-1)."""
    if channel not in APPROVAL_CHS or not thread_ts or thread_ts == "-":
        return None
    def kind(t):  # the one acknowledgement ("Approved: ...") and the one closing reply ("Done ..." / "Approved and done ...")
        t = re.sub(r"^\[CoS\]\s*", "", (t or "").strip()).lower()
        return "done" if t.startswith(("done", "approved and done")) else "ack" if t.startswith("approved") else None
    head = kind(text)
    if head:
        bot_uid = slack_cfg()["botUserId"]
        for m in thread_replies(channel, thread_ts):
            if m.get("ts") != thread_ts and (m.get("user") == bot_uid or m.get("bot_id")) and kind(m.get("text")) == head:
                return f"skipped: this thread already has its '{head}' reply ({m['ts']}); one per approval"
    amounts = [float(x) for x in re.findall(r"\$\s?(\d+(?:\.\d+)?)\s?M\b", text.split("_How MLR is measured:_")[0])]
    if amounts:
        real = [float(r["M"]) for r in sq(f"SELECT ROUND(annual_savings_usd / 1e6, 1) m FROM {CORE}.GD_OPTIONS")]
        if real:
            bad = [a for a in amounts if not any(abs(a - r) <= max(0.6, 0.05 * r) for r in real)]
            if bad:
                raise SystemExit(f"refusing: ${bad}M matches no option. Real annual savings: "
                                 + ", ".join(f"${r}M" for r in real) + ". Use `demo_ops.py ack-option <thread_ts> OPT-n` for the approval reply.")
    return None


def ack_option(thread_ts, opt):
    """The Chief Actuary's options approval, acknowledged from the data (name, MLR points, $, landing MLR), never from memory."""
    r = sq(f"SELECT option_id, name, mlr_impact_pts, annual_savings_usd, landing_mlr_forward FROM {CORE}.GD_OPTIONS WHERE option_id = '{opt}'")
    if not r or not re.fullmatch(r"OPT-\d+", opt):
        raise SystemExit(f"usage: demo_ops.py ack-option <thread_ts> OPT-n   (no option {opt!r})")
    o = r[0]
    text = (f"Approved: {o['NAME'].lower()} ({o['OPTION_ID']}). It takes {abs(float(o['MLR_IMPACT_PTS'])):.2f} MLR points off, about "
            f"${float(o['ANNUAL_SAVINGS_USD']) / 1e6:.1f}M a year, and MLR lands at {float(o['LANDING_MLR_FORWARD']):.2f}%, back in the "
            "86-87% band. We are handing it to the UM team now; nothing changes until the UM Director accepts it.\n"
            + mlr_definition_slack(mlr_definition_logged("options approval")) + " \u2014 Chief of Staff")
    return say(CA_CH, thread_ts, text)  # the options decision is the Chief Actuary's


def say(channel, thread_ts, text):
    if channel not in SLACK_CHANNELS:
        raise SystemExit(f"refusing to post outside the demo channels {sorted(SLACK_CHANNELS)}")
    if text.lstrip().startswith(PROPOSAL_TAG):
        raise SystemExit(f"refusing: a {PROPOSAL_TAG} is posted only by `demo_ops.py propose-goal` (owner channel from the persona directory)")
    bad = _review_guard(text)
    if bad:
        print(json.dumps({"ok": False, "posted": False, "error": bad}))
        return 1
    skip = _approval_guard(channel, thread_ts, text)
    if skip:
        print(json.dumps({"ok": True, "skipped": skip}))
        return 0
    args = {"channel": channel, "text": text}
    if thread_ts and thread_ts != "-":
        args["thread_ts"] = thread_ts
    r = slack("chat.postMessage", **args)
    print(json.dumps({"ok": r.get("ok"), "ts": r.get("ts"), "error": r.get("error")}))
    return 0 if r.get("ok") else 1


REVIEW_TAGS = ("[CoS] Draft for next month's review", "[CoS] Simulated")
_NOW_MLR = re.compile(r"MLR (?:is |now |is now |sits at |stands at |ended at |ends at |closed at |at |of |today )?(?:at )?(?:~|about )?(\d{2}\.\d{1,2})\s?%", re.I)


def _review_guard(text, wait_s=110):
    """Round C2 (review-draft race): the review / epilogue update is posted only once the scorecard reflects the last
    simulated close, and only if its MLR is the live one. Waits up to wait_s for the epilogue to land, re-reads live MLR
    from the view (not the snapshot alone), refuses a figure more than 0.05 pt off."""
    if not text.lstrip().startswith(REVIEW_TAGS):
        return None
    sf = _Sf()
    t0 = time.time()
    while True:
        ff = sf.q(f"SELECT 1 FROM {CORE}.GD_SIM_EVENTS WHERE event_type = 'FAST_FORWARD' LIMIT 1")
        rows = sf.q(f"SELECT s.value snap, v.value live FROM {CORE}.GD_SCORECARD_SNAPSHOT s JOIN {CORE}.GD_V_GOAL_SCORECARD v "
                    "ON v.ord = s.ord WHERE s.ord = 1")
        settled = bool(ff and rows and abs(float(rows[0]["SNAP"]) - float(rows[0]["LIVE"])) < 0.005)
        if settled or time.time() - t0 > wait_s:
            break
        time.sleep(10)
    if not settled:
        return ("not posted: the simulated closes are still landing (the scorecard does not show the final close yet). "
                "Run this same say again in about a minute; re-read GD_SCORECARD_SNAPSHOT first.")
    live = round(float(rows[0]["LIVE"]), 2)
    figs = [float(x) for x in _NOW_MLR.findall(text)]
    cur = figs[-1] if figs else None  # the post's headline 'MLR is/now X%' is its last current-state figure
    if cur is None:
        return f"not posted: state the live rolling 3-month MLR ({live:.2f}%) as 'MLR is {live:.1f}%' in the post."
    if abs(cur - live) > 0.05:
        return f"not posted: the post says MLR {cur}% but live MLR is {live:.2f}% (must match within 0.05 pt). Fix the figure and post again."
    return None


def code_lock(mode):
    """Round C2: during a demo no bot edits this repo (rc1 try3: a bot patched ops_v11/tests/cos_ops.sh in place).
    Code changes reach main only through the Fix-it PR (temp worktree + code-owner review), which this does not touch.
    on = tracked files read-only; off = writable again (for the developer); check = tracked files edited since HEAD."""
    files = git("ls-files", cwd=REPO_DIR).split("\n")
    skip = ("goal_driven_demo/console/tests/evidence/", "demo_recording/")
    files = [f for f in files if f and not f.startswith(skip)]
    if mode in ("on", "off"):
        import stat
        n = 0
        for f in files:
            p = os.path.join(REPO_DIR, f)
            if os.path.isfile(p) and not os.path.islink(p):
                m = os.stat(p).st_mode
                os.chmod(p, (m & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH)) if mode == "on" else (m | stat.S_IWUSR)); n += 1
        print(json.dumps({"code_lock": mode, "files": n}))
        return 0
    out = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=REPO_DIR, capture_output=True, text=True).stdout
    dirty = [l[3:] for l in out.split("\n") if l.strip() and not l[3:].startswith(skip)]
    print(json.dumps({"code_lock": "check", "edited": dirty, "clean": not dirty}))
    return 0 if not dirty else 1


DECISION_KINDS = {"cleanup": ("duplicate", "remediate", "double-counted"), "options": ("opt-1", "site-of-care", "infusion")}
DECISION_CH = {"cleanup": DS_CH, "options": CA_CH}  # the Data Steward approves the cleanup, the Chief Actuary the options


def decision_ask(kind, ch, text):
    """The one ask every [Decision] ends with, like a [Goal proposal]: the approver from the persona directory (whoever owns this
    channel), what 'approve' means, and the replies the approvals watcher understands (2026-12-24: the options post buried
    'Reply approve or hold' mid-paragraph, with no mention and no way to pick an alternative)."""
    p = next((x for x in personas() if x.get("slack_channel_id") == ch), {})
    who = f"<@{p.get('slack_user_id') or 'U06SVUSNE72'}>"
    if kind == "options":
        rec = re.search(r"[Rr]ecommend(?:ed|s)?\s*:?\s*(OPT-\d+)", text) or re.search(r"\b(OPT-\d+)\b", text)
        rec = rec.group(1) if rec else "the recommended option"
        ask = f"*Reply in this thread: approve (goes with {rec}), adjust <another option or change>, or hold.*"
    else:
        ask = "*Reply in this thread: approve (runs the cleanup), adjust <change>, or hold.*"
    return f"{who} {ask} \u2014 Chief of Staff"


def options_block():
    """One line per drafted option, straight from GD_OPTIONS: MLR points, landing MLR, dollars a year, and the 85% floor check."""
    rows = sq(f"SELECT option_id, name, mlr_impact_pts, landing_mlr_forward, annual_savings_usd, below_floor_flag FROM {CORE}.GD_OPTIONS ORDER BY option_id")
    out = ["*Every option, priced (from Snowflake):*"]
    for r in rows:
        nm = re.sub(r"\bOPT-\d+\b", "", str(r.get("NAME") or "")).strip()
        imp, land, usd = r.get("MLR_IMPACT_PTS"), r.get("LANDING_MLR_FORWARD"), r.get("ANNUAL_SAVINGS_USD")
        bits = [f"{float(imp):+.2f} MLR pts" if imp is not None else "MLR impact n/a",
                f"lands at {float(land):.2f}%" if land is not None else "", f"${float(usd) / 1e6:,.1f}M/yr" if usd is not None else ""]
        flag = " \u2014 refused: breaks the 85% floor" if str(r.get("BELOW_FLOOR_FLAG")).lower() in ("true", "1") else ""
        out.append(f"\u2022 {r['OPTION_ID']} {nm}: " + ", ".join(b for b in bits if b) + flag)
    return "\n".join(out)


def decision(kind, text):
    """The ONLY way a [Decision] is posted (cleanup to #demo-gd-data-steward, options to #demo-gd-chief-actuary). One per kind per Day 0, under a file lock, so two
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
        ch = DECISION_CH[kind]
        for m in since_marker(ch):
            t = m.get("text", "")
            if "[Decision]" in t and not m.get("thread_ts", m["ts"]) != m["ts"] and any(w in t.lower() for w in words):
                print(json.dumps({"ok": True, "posted": False, "existing_ts": m["ts"],
                                  "note": f"a {kind} [Decision] is already posted since the last reset; not posting another"}))
                return 0
        if kind == "options":  # options only once Reserving has drafted them, and the post must recommend one (2026-12-23 run1: a reserve-rerun 'option' stalled the flow)
            ids = [r["OPTION_ID"] for r in sq(f"SELECT option_id FROM {CORE}.GD_OPTIONS")]
            if not ids:
                print(json.dumps({"ok": False, "posted": False, "error": "no priced options yet: ask gd-reserving to build options from the drivers and commit them with demo_ops.py price-options, then post"}))
                return 1
            if not any(re.search(rf"\b{i}\b", text) for i in ids):
                print(json.dumps({"ok": False, "posted": False, "error": f"the options [Decision] must recommend one of the drafted options {sorted(ids)} by id (e.g. 'Recommend OPT-1')"}))
                return 1
        if kind == "cleanup":  # the code fix runs in parallel with the data fix: no cleanup [Decision] until Fix-it has its brief
            m = re.search(r"\b(COCD-\d+)\b", text)   # (Jeevan 2026-12-24: make sure Fix-it is reached in parallel, every run)
            jk = m.group(1) if m else ((sq(f"SELECT value FROM {CONSOLE_FACTS} WHERE key = 'jira'") or [{}])[0].get("VALUE") or "").split(" ")[0]
            m = re.match(r"COCD-\d+$", jk or "")
            if not m:
                print(json.dumps({"ok": False, "posted": False, "error": "name this run's Jira key (COCD-n) in the cleanup [Decision]"}))
                return 1
            if not claim_peek(*_brief_scope_key("gd-fixit-engineer", "fix")):
                print(json.dumps({"ok": False, "posted": False, "error": (
                    "brief Fix-it first, in this same turn: run `demo_ops.py brief gd-fixit-engineer --purpose fix`, "
                    f"send gd-fixit-engineer ONE message starting with the [brief <token>] line it prints ({m.group(0)} + root cause), "
                    "then post this [Decision] again. The data fix and the code fix start together.")}))
                return 1
        if kind == "options":  # every option, priced, from the table itself: never only the bot's pick (uilive_r1d 2026-12-28: only OPT-1 listed)
            text = text.rstrip() + "\n" + options_block()
        if kind == "options" and "How MLR is measured" not in text:  # the Chief Actuary always sees the governed calculation
            text = text.rstrip() + "\n" + mlr_definition_slack(mlr_definition_logged("options decision"))
        # one ask, at the end: drop the bot's own inline 'Reply approve or hold.' so the approver is asked once
        text = re.sub(r"\s*Reply (?:in this thread:?\s*)?approve\b[^.\n]*\.", "", text)
        text = re.sub(r"\s*[-\u2014]\s*Chief of Staff\s*(?=\n|$)", "", text)   # signed once, on the ask line
        text = text.rstrip() + "\n" + decision_ask(kind, ch, text)
        r = slack("chat.postMessage", channel=ch, text=text)
        if r.get("ok"):  # the app shows 'Waiting on the <approver>' now, not after the next Slack read
            push_slack_fact("slack_dq_decision" if ch == DS_CH else "slack_options_decision", ch, r["ts"])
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
OFFICE_CH = COS_CH  # the Chief of Staff's own channel: kickoff, plan, progress and summaries
CONSOLE_CMDS, CONSOLE_FACTS = f"{CORE}.GD_CONSOLE_COMMANDS", f"{CORE}.GD_CONSOLE_FACTS"


SESSION_GONE_ERRNOS = {390110, 390111, 390112, 390113, 390114, 390115, 390116}   # connector's token/session expired or invalid codes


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
                    _OWN_SESSIONS.add(str(self.c.session_id))
                    self.c.cursor().execute("USE WAREHOUSE GOAL_DRIVEN_DEMO_WH")
                with self.c.cursor(snowflake.connector.DictCursor) as cur:
                    cur.execute(sql, params)
                    return cur.fetchall() if cur.description else []
            except snowflake.connector.errors.ProgrammingError as e:
                # an expired or dropped session also arrives as a ProgrammingError (390114 'Authentication token has
                # expired', 2026-12-24: the agent reused the dead session every 3 s for 5+ hours): reconnect and retry once
                if attempt == 1 and (getattr(e, "errno", None) in SESSION_GONE_ERRNOS
                                     or any(m in str(e) for m in ("token has expired", "session no longer exists",
                                                                  "Session no longer exists", "must authenticate again"))):
                    print(time.strftime("%H:%M:%S"), f"snowflake session gone ({getattr(e, 'errno', '')}): reconnecting", flush=True)
                    try:
                        self.c.close()
                    except Exception:  # noqa: BLE001
                        pass
                    self.c = None
                    continue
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


def push_slack_fact(key, ch, ts, value=None):
    """Write one Slack-backed console fact the moment we know it (our own post, or the watcher seeing an approval), so the app
    does not wait for slack_links' next pass, which stalls 10-40 s when Slack throttles the shared token (2026-12-25 xmas1-4)."""
    try:
        set_facts(_Sf(), {key: (value, permalink(ch, ts))})
    except Exception as e:  # noqa: BLE001 - slack_links still writes it on its next pass
        print(time.strftime("%H:%M:%S"), f"push fact {key}:", str(e)[:200], flush=True)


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
    text = (f"[CoS] The {o['NAME'].lower()} policy is live, and we are now tracking whether the *${sav:.0f}M a year* shows up.\n"
            f"Each month-end close, Reserving checks real savings against plan: {int(ramp[0] * 100)}% in month 1, "
            f"{int(ramp[1] * 100)}% in month 2, {int(ramp[2] * 100)}% after that (about {pts:.1f} MLR points at full run-rate).\n"
            "If a month lands under 90% of plan, we flag it to the Chief Actuary the same day. MLR returns to the band as the savings come in.\n"
            "Details in thread. \u2014 Chief of Staff")
    r = slack("chat.postMessage", channel=OFFICE_CH, text=text)
    url = permalink(OFFICE_CH, r["ts"]) if r.get("ok") else None
    set_facts(_Sf(), {"monitoring": ("on", url)})
    print(json.dumps({"ok": bool(r.get("ok")), "monitoring": "on", "url": url, "option": o["OPTION_ID"]}))
    return 0 if r.get("ok") else 1


FEED_ROLES = (("Chief of Staff", "Chief of Staff Bot"), ("Data Quality", "Data Quality Bot"), ("Trend", "Trend Analyst Bot"),
              ("Reserving", "Reserving Bot"), ("FinOps", "FinOps Bot"), ("Engineering", "Fix-it Bot"), ("Fix-it", "Fix-it Bot"))


def _plain(t):
    """Slack mrkdwn -> plain business English for the exec story feed."""
    t = re.sub(r"<@[A-Z0-9]+>", "", t)
    t = re.sub(r"<(https?://[^|>]+)\|([^>]+)>", r"\2", t)
    t = re.sub(r"<https?://[^>]+>", "", t)
    t = re.sub(r"^\[(CoS|Decision|Kickoff|Goal proposal)\]\s*", "", t.strip())
    t = re.sub(r"[*_`~]", "", t)
    t = re.sub(r"\s*(\(line \d+\)|[\u2014-]\s*line \d+( [A-Z])?)", "", t)  # transcript line refs mean nothing on screen
    t = re.sub(r"\s*\u2014\s*[A-Z][A-Za-z ]+$", "", t.strip())  # drop the role signature
    import html
    return html.unescape(re.sub(r"\s+", " ", t).strip())  # Slack sends &lt; &gt; &amp;: the app escapes once itself


def live_feed():
    """The bots' and leaders' latest posts and approval replies since Day 0, newest last, for the app's activity feed."""
    items = []
    for ch in SLACK_CHANNELS:
        for m in since_marker(ch):
            t = m.get("text", "")
            if t.startswith(SLACK_MARKER):
                continue
            who = next((n for k, n in FEED_ROLES if f"\u2014 {k}" in t or f"- {k}" in t[-40:]), None)
            kind = "ask" if ("[Decision]" in t or t.startswith(PROPOSAL_TAG)) else "bot"
            items.append({"ts": m["ts"], "who": who or "Chief of Staff Bot", "kind": kind, "text": _plain(t)[:600]})
            if ch in APPROVAL_CHS and kind == "ask" and m.get("reply_count"):
                for r in thread_replies(ch, m["ts"]):
                    rt = r.get("text", "")
                    if re.match(r"^\s*(approve|confirm|reject|hold|adjust)\b", rt, re.I):
                        role = "Data Steward" if ch == DS_CH else "Chief Actuary"
                        items.append({"ts": r["ts"], "who": role, "kind": "human", "text": rt.strip()[:120]})
    items.sort(key=lambda x: float(x["ts"]))
    return items[-30:]


_FEED_AT = 0


SNOWSIGHT = "https://app.snowflake.com/sfsenorthamerica/hcls_demo"
# The bots' own SQL, for the console's "see it in Snowflake" links. Our plumbing (the console tables, the fingerprint
# poll, session setup) is left out, so what shows is the work: duplicate checks, the cleanup, the option model, MLR reads.
_SF_SKIP = ("GD_CONSOLE_", "QUERY_HISTORY", "INFORMATION_SCHEMA", "CURRENT_SESSION", "SYSTEM$", "GD_SIM_RESET", "GET_DDL")


def snowflake_queries(sf, f, after, before=None):
    sf.q("SELECT 1")  # connects this worker's session first, so it is in _OWN_SESSIONS
    own = sorted(_OWN_SESSIONS)
    # A bot's SQL comes from a short CLI session with a few statements; our pollers run hundreds in a few long sessions.
    rows = sf.q("SELECT * FROM (SELECT query_id, query_text, query_type, rows_produced, total_elapsed_time ms, execution_status st, "
                "start_time, DATE_PART(epoch_second, start_time) ts, COUNT(*) OVER (PARTITION BY session_id) per_session, user_name "
                "FROM TABLE(GOAL_DRIVEN_DEMO.INFORMATION_SCHEMA.QUERY_HISTORY_BY_WAREHOUSE("
                "WAREHOUSE_NAME => 'GOAL_DRIVEN_DEMO_WH', END_TIME_RANGE_START => %s::TIMESTAMP_LTZ, "
                "END_TIME_RANGE_END => COALESCE(%s::TIMESTAMP_LTZ, CURRENT_TIMESTAMP()), RESULT_LIMIT => 10000)) "
                "WHERE (user_name = CURRENT_USER() OR (user_name LIKE 'SNOWFLAKE$APPLICATION_SERVICE%%' AND query_text ILIKE 'CALL %%GD_SIM_%%')) "
                f"AND session_id::STRING NOT IN ({','.join(['%s'] * len(own))}) AND query_text NOT ILIKE 'SELECT 1%%' "
                "AND query_type IN ('SELECT','CALL','INSERT','UPDATE','MERGE','DELETE','CREATE_TABLE_AS_SELECT')) "
                "WHERE per_session <= 12 OR query_type = 'CALL' ORDER BY start_time DESC", (after, before, *own))
    rows = [r for r in rows if not any(k in (r["QUERY_TEXT"] or "").upper() for k in _SF_SKIP)][:15]
    url = lambda r: f"{SNOWSIGHT}/#/compute/history/queries/{r['QUERY_ID']}/detail"
    n = lambda r: int(r["ROWS_PRODUCED"] or 0)
    f["sf_queries"] = (json.dumps([{"id": r["QUERY_ID"], "sql": " ".join((r["QUERY_TEXT"] or "").split())[:160], "type": r["QUERY_TYPE"],
                                    "rows": n(r), "ms": int(r["MS"] or 0), "status": r["ST"], "at": str(r["START_TIME"]), "ts": int(r["TS"] or 0), "url": url(r)}
                                   for r in rows]), None)
    last = rows[0] if rows else None
    f["sf_last"] = ((" ".join(last["QUERY_TEXT"].split())[:80] if last else ""), url(last) if last else None)
    mlr = next((r for r in rows if any(k in (r["QUERY_TEXT"] or "").upper() for k in ("MLR", "GD_SCORECARD"))), None)
    f["sf_mlr"] = (("MLR" if mlr else ""), url(mlr) if mlr else None)


# Fact sources (2026-12-24: the refresh used to join every source before one write, so the console waited on the slowest,
# Jira 2-5 s and up to 30 s, and its data was 10-15 s old). Now each source is its own long-lived worker on its own cadence
# and its result goes to one writer the moment it has it; a slow source never holds the others back. Each worker has its own
# Snowflake session (one connector session must not be shared across threads). A result read for an earlier reset, or one
# that lands while a reset is clearing the facts, is dropped: writing it would put the last run's facts back.
_SRC_Q, _SRC_STARTED, _SRC_ACTIVE_UNTIL, _SRC_AT, _NET_ERRS = None, False, 0, {}, []
_OWN_SESSIONS = set()   # the agent's own Snowflake sessions, left out of the console's "the bots' queries" list
BOTS_NAMES = {"gd-demo-chief-of-staff": "Chief of Staff Bot", "gd-data-quality-lineage": "Data Quality Bot", "gd-trend-analyst": "Trend Analyst Bot",
              "gd-reserving": "Reserving Bot", "gd-finops": "FinOps Bot", "gd-fixit-engineer": "Fix-it Bot"}


def _src_epoch():
    lr = load_state("last_reset.json") or {}
    return None if lr.get("running") else lr.get("at", "1970-01-01T00:00:00Z")


def _src_writer():
    import queue
    sf = _Sf()
    while True:
        name, epoch, facts = _SRC_Q.get()
        batch = [(name, epoch, facts)]
        try:  # coalesce whatever else arrived meanwhile: one MERGE, not one per source
            while True:
                batch.append(_SRC_Q.get_nowait())
        except queue.Empty:
            pass
        out, now, fresh = {}, _src_epoch(), False
        for n, ep, fs in batch:
            if ep != now:
                continue  # read for another reset, or a reset is running
            out.update(fs); _SRC_AT[n] = int(time.time()); fresh = True
        if not fresh:
            continue
        out["src_at"] = (json.dumps(_SRC_AT), None)
        try:
            set_facts(sf, out)
        except Exception as e:  # noqa: BLE001 - the source writes again on its next pass
            print(time.strftime("%H:%M:%S"), "facts write:", str(e)[:200], flush=True)


def _src_worker(name, every, fn):
    sf = _Sf()
    while True:
        t0 = time.time()
        epoch = _src_epoch()
        if epoch is not None and time.time() < _SRC_ACTIVE_UNTIL:
            f, ok = {}, False
            try:
                fn(f, sf, epoch)
                ok = True
            except BaseException as e:  # noqa: BLE001 - gd_mcp raises SystemExit on MCP errors; one source failing never stops the others
                if isinstance(e, KeyboardInterrupt):
                    raise
                print(time.strftime("%H:%M:%S"), f"facts {name}:", str(e)[:200], flush=True)
                if any(k in str(e) for k in ("nodename nor servname", "Name or service not known", "i/o timeout", "error connecting",
                                             "Network is unreachable", "timed out")):
                    _NET_ERRS.append((time.time(), name))
            if f or ok:  # a clean read that found nothing new is still fresh (2026-12-24: at Day 0 Slack had no demo posts, so
                _SRC_Q.put((name, epoch, f))   # slack_links never reported and the console said 'Stale' while it was checking)
        time.sleep(max(0.5, every - (time.time() - t0)))


def slack_links(f, sf, after):
    for ch in SLACK_CHANNELS:
        for m in since_marker(ch):
            t = m.get("text", "")
            key = None
            if t.startswith(PROPOSAL_TAG):  # in whichever channel the persona directory gave the owner
                key = "slack_proposals"
            elif ch == OFFICE_CH and "[Kickoff]" in t[:24]:
                key = "slack_kickoff"
            elif ch == OFFICE_CH and "plan" in t[:160].lower() and "[Kickoff]" not in t and "tracking whether" not in t:
                key = "slack_plan"
            elif ch in APPROVAL_CHS and "[Decision]" in t:
                key = "slack_dq_decision" if ch == DS_CH else "slack_options_decision"
            if key and (key not in f or key in ("slack_plan", "slack_options_decision")):
                if key == "slack_proposals" and key in f:
                    continue  # link the first proposal
                f[key] = (None, permalink(ch, m["ts"]))
            # The person's own approval, the moment it lands (the app shows it before the bots act on it)
            ak = {"slack_proposals": "approved_goal", "slack_dq_decision": "approved_cleanup",
                  "slack_options_decision": "approved_options"}.get(key)
            if ak and ak not in f and m.get("reply_count"):
                for r in thread_replies(ch, m["ts"]):
                    rt = (r.get("text") or "").strip()
                    if not rt.startswith("[CoS]") and re.match(r"^(approve|confirm|yes)\b", rt, re.I):
                        f[ak] = (r["ts"], permalink(ch, r["ts"]))
                        break

def bots_busy(f, sf, after):
    """Which demo bots are mid-task (the app warns before a Reset, which would wait for them)."""
    names = {"gd-demo-chief-of-staff": "Chief of Staff Bot", "gd-data-quality-lineage": "Data Quality Bot", "gd-trend-analyst": "Trend Analyst Bot",
             "gd-reserving": "Reserving Bot", "gd-finops": "FinOps Bot", "gd-fixit-engineer": "Fix-it Bot"}
    busy = sorted({names.get(t.get("personaId"), "A demo bot") for t in run_tasks() if t.get("working") or t.get("status") == "running"})
    f["bots_busy"] = (json.dumps(busy), None)

def handoffs(f, sf, after):
    """The bots' real hand-offs since the reset, from their conversations: 'GD_<sender> says: ...' lands in the
    receiver's conversation. The app draws only these, so every line on screen is one that happened."""
    bot = {"gd-demo-chief-of-staff": "cos", "gd-data-quality-lineage": "dq", "gd-trend-analyst": "trend",
           "gd-reserving": "res", "gd-finops": "fin", "gd-fixit-engineer": "fix"}
    since = datetime.fromisoformat(after.replace("Z", "+00:00")).timestamp() * 1000
    with urllib.request.urlopen(SNOWBOTS + "/sessions", timeout=10) as r:
        ss = [x for x in json.load(r)["sessions"] if x.get("personaId") in bot and (x.get("createdAt") or 0) > since]
    out, now = [], time.time() * 1000
    for x in sorted(ss, key=lambda x: x["createdAt"]):
        t = x.get("title") or ""
        # the address names the sender exactly (ahp-session:/peer/<from>/<to>/...); the title is renamed by topic
        u = (x.get("uri") or "").split("/")
        frm = bot.get(u[2]) if len(u) > 3 and u[1] == "peer" else None
        out.append({"from": frm or "agent", "to": bot[x["personaId"]],
                    "at": int(x["createdAt"] / 1000), "last": int((x.get("lastAt") or x["createdAt"]) / 1000),
                    "live": now - (x.get("lastAt") or 0) < 60000, "t": t.split(" says:", 1)[-1].strip()[:80]})
    # story events in real time, so the app can window hand-offs (event_ts is account-zone NTZ)
    marks = {r["T"]: int(time.time()) - int(r["AGE"]) for r in sf.q(
        f"SELECT event_type t, DATEDIFF(second, MAX(event_ts), CURRENT_TIMESTAMP()::TIMESTAMP_NTZ) age FROM {CORE}.GD_SIM_EVENTS "
        "WHERE event_type IN ('FEED_RESEND','REMEDIATE_BATCH','FEB_CLOSE','DRAFT_OPTIONS','FAST_FORWARD') GROUP BY 1")}
    f["handoffs"] = (json.dumps({"h": out[-60:], "marks": marks}), None)

def part1_wrap(f, sf, after):
    """Part 1 is over once the Chief of Staff Bot has posted its Part 1 wrap-up (Scenario 2 waits for it)."""
    # only this run's posts: reading the whole channel every 5 s (all pages) was most of our Slack calls and got the
    # shared token throttled, which delayed the approvals watcher (2026-12-25)
    msgs = channel_messages(OFFICE_CH, oldest=str(datetime.fromisoformat(after.replace("Z", "+00:00")).timestamp()))
    f["p1_wrap"] = ("true" if any("part 1 done" in (m.get("text") or "").lower() for m in msgs) else "false", None)

_JIRA_OFF_UNTIL = 0.0


def jira_link(f, sf, after):
    global _JIRA_OFF_UNTIL
    if time.time() < _JIRA_OFF_UNTIL:
        return
    try:
        _jira_link(f)
    except BaseException as e:  # noqa: BLE001 - access errors repeat every 5 s (113 a night): back off 5 min, keep the last link
        if any(k in str(e) for k in ("not permitted", "Could not verify access")):
            _JIRA_OFF_UNTIL = time.time() + 300
        raise


def _jira_link(f):
    inc = jira_issues(JIRA_RUN_JQL + ' AND labels = "gd-data-incident" ORDER BY created DESC')
    if inc:
        i = inc[0]
        f["jira"] = (f"{i['key']} {i['fields']['status']['name']}", JIRA_BROWSE + i["key"])

def github(f, sf, after):
    prs = gh_json("pr", "list", "-R", GH_REPO, "--state", "all", "--head", FIX_BRANCH, "-L", "3",
                  "--json", "number,url,state,mergedAt,createdAt,mergeCommit") or []
    prs = [p for p in prs if p["createdAt"] >= after[:19]]
    if prs:
        p = prs[0]
        f["pr"] = (f"#{p['number']} {p['state'].lower()}", p["url"])
        f["pr_merged"] = ("true" if p.get("mergedAt") else "false", None)
        sha = (p.get("mergeCommit") or {}).get("oid")
        run = latest_run("dcm_deploy_prod.yml", after[:19], sha) if sha else None
        if run:  # only the release of this run's merged fix, never the reset's own restore commit
            f["deploy_run"] = (f"{run['status']} {run.get('conclusion') or ''}".strip(), run["url"])

def guard(f, sf, after):
    ddl = sf.q("SELECT GET_DDL('PROCEDURE','GOAL_DRIVEN_DEMO.INTAKE.LOAD_INBOX_BATCH(VARCHAR)') d")[0]["D"] or ""
    f["guard_deployed"] = ("true" if GUARD_TEXT in ddl else "false", None)

def plan_ops(f, sf, after):
    c1, acts = app("GET", "/api/actions")
    c2, pols = app("GET", "/api/policies")
    if c1 == 200 and isinstance(acts, list):
        a = next((x for x in acts if x.get("option_id") == "OPT-1"), None)
        f["ops_action_status"] = ((a or {}).get("status"), APP)
    if c2 == 200 and isinstance(pols, list):
        p = next((x for x in pols if x.get("option_id") == "OPT-1"), None)
        f["ops_policy_status"] = ((p or {}).get("policy_status"), APP)


def bots_now(f, sf, after):
    """Which demo bot is mid-turn right now, on what and since when, from each bot's own turn log (a turn with no end yet).
    Read-only; the console's status bar shows it, so the presenter sees the work itself, not only the step."""
    import sqlite3
    since = datetime.fromisoformat(after.replace("Z", "+00:00")).timestamp() * 1000
    out = []
    for bot, name in BOTS_NAMES.items():
        db = os.path.expanduser(f"~/.snowflake/bots/bots/{bot}/sessions.db")
        if not os.path.exists(db):
            continue
        c = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=2)
        try:
            # an unended turn older than 30 min is an orphan (a crashed turn), not work in progress
            for st, title in c.execute("SELECT t.started_at, s.title FROM turns t JOIN sessions s ON s.uri = t.session_uri "
                                       "WHERE t.ended_at IS NULL AND t.started_at > ? AND t.started_at > ? ORDER BY 1",
                                       (since, time.time() * 1000 - 30 * 60000)).fetchall():
                t = re.sub(r"^(\[GD run\]|Goal \u00b7)\s*", "", (title or "").split(" says:", 1)[-1].strip())
                out.append({"bot": bot, "name": name, "topic": t[:90], "since": int(st / 1000)})
        finally:
            c.close()
    f["bots_now"] = (json.dumps(out), None)


def _feed(f, sf, after):
    f["feed"] = (json.dumps(live_feed()), None)


def _sf_queries(f, sf, after):
    snowflake_queries(sf, f, after)


# (name, seconds between reads, fn). The Slack readers keep the old 5-6 s pace (Slack rate limits, 2026-12-23).
FACT_SOURCES = (("slack_links", 8, slack_links), ("part1_wrap", 10, part1_wrap),  # Slack: approvals/decisions are pushed directly now ("feed", 6, _feed), ("jira_link", 5, jira_link),
                ("github", 5, github), ("plan_ops", 4, plan_ops), ("bots_busy", 3, bots_busy), ("bots_now", 2, bots_now),
                ("handoffs", 3, handoffs), ("guard", 5, guard), ("sf_queries", 5, _sf_queries))


def refresh_console_facts(sf, slow):
    """The fast facts for the agent loop's own write; the slow sources run on their own workers (above) and never block it."""
    global _SRC_Q, _SRC_STARTED, _SRC_ACTIVE_UNTIL
    import queue
    f = {"agent_heartbeat": (f"{time.time():.0f}", None), "plan_ops_url": ("Plan Operations", APP)}
    goals = [g for g in demo_goals() if g.get("status") == "active"]
    f["goals_live"] = (len(goals), None)
    _SRC_ACTIVE_UNTIL = time.time() + 30   # the workers read only while this loop is active (idle between demos: no reads)
    if not _SRC_STARTED:
        _SRC_STARTED, _SRC_Q = True, queue.Queue()
        threading.Thread(target=_src_writer, daemon=True, name="facts-writer").start()
        for n, every, fn in FACT_SOURCES:
            threading.Thread(target=_src_worker, args=(n, every, fn), daemon=True, name="facts-" + n).start()
    lr = load_state("last_reset.json") or {}
    if not slow or lr.get("running"):  # a reset is clearing the facts: writing any now would put the last run's back
        return f
    # outage handling (2026-12-20: home DNS dropped for 1-2 min at a time and a bot's turn stalled 25 min):
    # tell the app, and once the connection is back, nudge each demo bot that went quiet mid-step, once per outage
    _NET_ERRS[:] = [e for e in _NET_ERRS if time.time() - e[0] < 20]
    net = load_state("net.json") or {}
    if len({n for _, n in _NET_ERRS}) >= 2:
        if not net.get("down_since"):
            net = {"down_since": time.time()}; print(time.strftime("%H:%M:%S"), "network: lost (", ", ".join(sorted({n for _, n in _NET_ERRS})), ")", flush=True)
        f["net_down"] = (str(int(net["down_since"])), None)
    elif net.get("down_since"):
        f["net_down"] = ("", None)
        threading.Thread(target=resume_after_outage, args=(net["down_since"],), daemon=True).start()
        print(time.strftime("%H:%M:%S"), f"network: back after {int(time.time() - net['down_since'])}s", flush=True)
        net = {}
    else:
        f["net_down"] = ("", None)
    save_state("net.json", net)
    return f


def resume_after_outage(down_since):
    """After a network drop, a bot whose turn was in flight can hang or lose the thread. Any demo task still open that
    has not moved since the drop gets one short 'resume' task for its bot."""
    time.sleep(20)  # give in-flight turns a moment to retry on their own
    for t in run_tasks():
        if t.get("status") in ("open", "running") and (t.get("updatedAt") or t.get("createdAt") or 0) / 1000 < down_since + 30:
            bot = t.get("personaId")
            c, _ = http("POST", SNOWBOTS + "/tasks", body={
                "title": f"[GD run] Resume after a network drop: {t['title'][:60]}", "personaId": bot, "project": "Goal-Driven Actuary Demo",
                "priority": "high", "start": True,
                "notes": ("The laptop lost its internet connection for a minute or two, so a step of yours may not have finished. "
                          f"Check where you are on '{t['title'][:80]}' (Slack, Jira, GitHub, the UM app) and finish it. Do not repeat a post "
                          "or an action that already went through.")})
            print(time.strftime("%H:%M:%S"), f"network: resume nudge for {bot} ({t['title'][:50]}): HTTP {c}", flush=True)


def _console_run(sf, c):
    cid, cmd = c["CMD_ID"], c["CMD"]
    args = json.loads(c["ARGS"]) if isinstance(c.get("ARGS"), str) and c["ARGS"] else (c.get("ARGS") or {})
    try:
        if cmd == "play_meeting":
            mode = "transcript"  # the meeting's own 11-line transcript (zoom_pickup/meeting_transcript.json); no live Zoom call
            notes = ("The presenter handed you a meeting. Its transcript is goal_driven_demo/zoom_pickup/meeting_transcript.json. "
                     "Read the meeting transcript; identify the goals leaders set, who set each, and cite the lines. Read the governed "
                     "definition of any metric via `demo_ops.py mlr-definition`. Find each goal's owner in `demo_ops.py personas` by "
                     "decision rights, and post your proposal with `demo_ops.py propose-goal` in the owner's channel (skill "
                     "gd-scene0-meeting-kickoff). If the owner or the goal is ambiguous, ask in #demo-gd-chief-of-staff instead of "
                     "guessing. Never create the goal before its owner approves. If this turn has no Slack tool, post with demo_ops.py say.")
            code, r = http("POST", SNOWBOTS + "/tasks", body={"title": "[GD run] Scene 0: meeting transcript handed to Chief of Staff", "notes": notes,
                                                             "personaId": GOAL_BOT, "project": "Goal-Driven Actuary Demo",
                                                             "priority": "high", "start": True})
            ok, res = code == 200, "CoS reading the meeting transcript" if code == 200 else f"task HTTP {code}: {str(r)[:200]}"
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
                    "'we', no bot jargon; sign by role (\u2014 Chief of Staff). Approvals are asked only of the person who owns them: the Chief Actuary in #demo-gd-chief-actuary, the Data Steward in #demo-gd-data-steward, the code owner in GitHub (notice in #demo-gd-code-owner); everything else goes to #demo-gd-chief-of-staff.")


def run_progress():
    """What THIS run has really done for the live breach. The Chief of Staff reads it before deciding a plan is
    'already running': its main-chat history keeps lines from earlier runs (2026-12-23 run6: it read a pre-reset
    'I already sent the Trend, Reserving and FinOps briefs' and briefed no one in Part 2). Counts are since the
    breach's own event (Part 2: the Feb close), so Part 1's Data Quality work does not count for Part 2 (run7)."""
    at = (load_state("last_reset.json") or {}).get("at", "")
    reset_ms = datetime.fromisoformat(at.replace("Z", "+00:00")).timestamp() * 1000 if at else 0
    sf = _Sf()
    ev = {r["EVENT_TYPE"]: r["AGE"] for r in sf.q(f"SELECT event_type, DATEDIFF(second, MAX(event_ts), CURRENT_TIMESTAMP()::TIMESTAMP_NTZ) age "
                                                  f"FROM {CORE}.GD_SIM_EVENTS GROUP BY 1")}
    part = "part2" if "FEB_CLOSE" in ev else ("part1" if "FEED_RESEND" in ev else "none")
    age = ev.get("FEB_CLOSE") if part == "part2" else ev.get("FEED_RESEND")
    since = max(reset_ms, (time.time() - age) * 1000) if age is not None else reset_ms
    with urllib.request.urlopen(SNOWBOTS + "/sessions", timeout=15) as r:
        ss = [x for x in json.load(r)["sessions"] if (x.get("createdAt") or 0) > since]
    names = {"gd-data-quality-lineage": "Data Quality", "gd-trend-analyst": "Trend", "gd-reserving": "Reserving", "gd-finops": "FinOps"}
    conv = {v: len([x for x in ss if x.get("personaId") == k]) for k, v in names.items()}
    opts = sf.q(f"SELECT COUNT(*) n FROM {CORE}.GD_OPTIONS WHERE status IS NOT NULL")[0]["N"] if part == "part2" else 0
    if part == "none":
        nxt = "No breach yet in this run."
    elif not any(conv.values()):
        nxt = (f"{part}: no specialist has been asked about this breach yet in this run. Read note capability-catalog, decide whom to "
               "involve and in what order, post the Plan + Why lines and send those briefs now (gd-goal-steward). Ignore earlier chat lines about briefs sent: they can be from a previous run.")
    elif part == "part2" and not (conv["Trend"] and conv["Reserving"]):
        nxt = ("part2: only Data Quality has been asked so far. Once the data is confirmed clean, brief the specialists the capability-catalog "
               "says explain and price a real cost breach (gd-goal-steward 3b).")
    else:
        nxt = "Specialists are briefed for this breach: wait for their replies, then the options [Decision]." if part == "part2" else "Part 1 is in progress."
    # later stages, from the same recorded facts the console shows (2026-12-24: this stopped at 'briefed', so a finished
    # run looked stalled to the status routine for 30+ minutes)
    fx = {r["KEY"]: r["V"] for r in sf.q(f"SELECT key, COALESCE(value, url) v FROM {CONSOLE_FACTS}")}
    done_ev = {"DRAFT_OPTIONS", "FAST_FORWARD"} & set(ev)
    stage = None
    if part == "part2":
        if "FAST_FORWARD" in done_ev or fx.get("epilogue"):
            stage = "finished: the three closes after the policy are in (story complete)"
        elif fx.get("monitoring"):
            stage = "policy active and monitoring on; the closes after it are next"
        elif (fx.get("ops_action_status") or "").upper() in ("ACCEPTED", "ENABLED"):
            stage = "UM Director accepted; the Chief of Staff activates the policy and monitoring next"
        elif fx.get("approved_options"):
            stage = "Chief Actuary approved; handed to the UM team, waiting on the UM Director in the UM application"
        elif fx.get("slack_options_decision"):
            stage = "options [Decision] posted; waiting on the Chief Actuary's reply in Slack"
    elif part == "part1":
        if fx.get("pr_merged") == "true" and fx.get("guard_deployed") == "true" and fx.get("approved_cleanup"):
            stage = "Part 1 done: cleanup approved and the code fix released"
        elif fx.get("slack_dq_decision"):
            stage = "cleanup [Decision] posted and Fix-it on the code fix; waiting on the Data Steward and the code owner"
    if stage:
        nxt = stage
    # Round B (2026-12-25): the live numbers and the briefs already out, so the CoS never states an MLR from memory
    # (ra2: 'stays above band after the cleanup' when the cleanup brought it to 86.83) and never re-briefs a specialist
    # from a reply conversation (ra2: Reserving twice, 29 s apart; only the first went through `claim`).
    sc = sf.q(f"SELECT value, status FROM {CORE}.GD_SCORECARD_SNAPSHOT WHERE ord = 1")
    live = {"mlr_pct": round(float(sc[0]["VALUE"]), 2), "status": sc[0]["STATUS"], "band": "86-87", "floor": 85} if sc else None
    rem = sf.q(f"SELECT detail FROM {CORE}.GD_AUDIT_LOG WHERE action = 'REMEDIATE_BATCH' AND ts >= (SELECT MAX(event_ts) FROM "
               f"{CORE}.GD_SIM_EVENTS WHERE event_type = 'FEED_RESEND') ORDER BY ts DESC LIMIT 1") if part == "part1" else []
    m = re.search(r"MLR ([\d.]+) -> ([\d.]+)", rem[0]["DETAIL"]) if rem else None
    cleanup = {"mlr_before": float(m.group(1)), "mlr_after": float(m.group(2))} if m else None
    if part == "part1" and not cleanup and fx.get("jira"):  # incident open, cleanup not run yet: the governed after-figure
        cleanup = {"pending": True, "mlr_after_removal": DAY0["mlr"], "in_band_after_removal": 86 <= DAY0["mlr"] <= 87}
    sent = {}
    import sqlite3
    for b, label in list(names.items()) + [("gd-fixit-engineer", "Fix-it")]:
        try:
            db = sqlite3.connect(f"file:{os.path.join(BOTS_HOME, b, 'sessions.db')}?mode=ro", uri=True)
            rows_ = db.execute("SELECT created_at, title FROM sessions WHERE created_at > ? AND peer_source_bot_id = ? ORDER BY 1",
                               (int(since), GOAL_BOT)).fetchall()
            db.close()
        except sqlite3.Error:
            continue
        if rows_:
            sent[label] = [time.strftime("%H:%M:%S", time.localtime(a / 1000)) + " " + (t or "")[:60] for a, t in rows_]
    print(json.dumps({"run_started": at, "story_part": part, "conversations_since_this_breach": conv,
                      "live_scorecard": live, "cleanup_result": cleanup, "briefs_already_sent": sent,
                      "brief_ledger": briefs_ledger(),
                      "rule": ("Quote MLR and band status only from live_scorecard / cleanup_result above (re-run this before every post "
                               "that states an MLR). A specialist listed in briefs_already_sent / brief_ledger already has this breach: do not brief it "
                               "again. Every brief needs a token from `demo_ops.py brief <bot> --purpose P` (refused = already briefed: send nothing); "
                               "a new question it was not asked is --purpose followup:<topic>."),
                      "options_drafted": opts, "stage": stage, "next": nxt}, indent=1))
    return 0


# ---------- Round C (2026-12-26): specialists analyse, the code only computes from live data ----------
DRIVER_DIMS = ("category", "subcategory", "provider_system")


def driver_mix(dims, category=None, top=12):
    """Trend's decomposition helper: the dimensions are Trend's choice. For each slice of GD_CLAIMS (live, post-cleanup) it
    compares the latest 3 data months with the prior 3 trended at 5%/yr, grossed up to incurred with the category-month
    (paid+IBNR)/paid factor, and splits the excess into utilization (visits per 1,000) and unit cost. Contributions are in
    rolling-3m MLR points and $; the slices sum to the total excess. No driver is named here: it reads what the data says."""
    dims = [x.strip().lower() for x in dims.split(",") if x.strip()]
    if not dims or any(x not in DRIVER_DIMS for x in dims):
        raise SystemExit(f"--dims: comma list from {DRIVER_DIMS}")
    if category and not re.fullmatch(r"[A-Za-z_]+", category):
        raise SystemExit("--category: a category name like OUTPATIENT")
    g = ", ".join(f"c.{x}" for x in dims)
    cat_f = f"AND c.category = '{category.upper()}'" if category else ""
    rows = sq(f"""
WITH x AS (SELECT data_month dm FROM {CORE}.GD_V_SIM_CONTEXT),
f AS (SELECT p.category, p.month, (p.paid + p.ibnr) / NULLIF(p.paid, 0) gu FROM {CORE}.GD_V_PMPM_BY_CATEGORY p),
mm AS (SELECT SUM(IFF(p.month > DATEADD(month,-3,x.dm), p.member_months, 0)) mm1, SUM(IFF(p.month <= DATEADD(month,-3,x.dm), p.member_months, 0)) mm0,
              SUM(IFF(p.month > DATEADD(month,-3,x.dm), p.premium, 0)) prem1
       FROM {CORE}.GD_SEED_PREMIUM p, x WHERE p.month BETWEEN DATEADD(month,-5,x.dm) AND x.dm),
s AS (SELECT {g}, c.service_month > DATEADD(month,-3,x.dm) cur, COUNT(DISTINCT c.claim_id) visits, SUM(c.paid_amt * COALESCE(f.gu,1)) inc
      FROM {CORE}.GD_CLAIMS c JOIN x ON c.service_month BETWEEN DATEADD(month,-5,x.dm) AND x.dm
      LEFT JOIN f ON f.category = c.category AND f.month = c.service_month
      WHERE 1=1 {cat_f} GROUP BY ALL),
p AS (SELECT {", ".join(dims)}, SUM(IFF(cur, visits, 0)) v1, SUM(IFF(cur, 0, visits)) v0, SUM(IFF(cur, inc, 0)) i1, SUM(IFF(cur, 0, inc)) i0
      FROM s GROUP BY ALL),
d AS (SELECT p.*, mm.*, POWER(1.05, 0.25) tf,
        DIV0(p.v1, mm.mm1) * 1000 u1, DIV0(p.v0, mm.mm0) * 1000 u0, DIV0(p.i1, p.v1) c1, DIV0(p.i0, p.v0) c0 FROM p, mm)
SELECT {", ".join(dims)}, ROUND(u0, 1) visits_per_1000_prior, ROUND(u1, 1) visits_per_1000_now, ROUND(c0) unit_cost_prior, ROUND(c1) unit_cost_now,
  ROUND(i1) incurred_now_3m, ROUND(i1 - IFF(v0 = 0, 0, u0 / 1000 * mm1 * c0 * tf)) excess_usd,
  ROUND(IFF(v0 = 0, i1, (u1 - u0) / 1000 * mm1 * c0 * tf)) utilization_usd, ROUND(IFF(v0 = 0, 0, u1 / 1000 * mm1 * (c1 - c0 * tf))) unit_cost_usd,
  ROUND((i1 - IFF(v0 = 0, 0, u0 / 1000 * mm1 * c0 * tf)) / prem1 * 100, 2) mlr_pts,
  IFF(v0 = 0, 'new slice: no prior-period baseline', '') note
FROM d ORDER BY ABS(excess_usd) DESC""")
    tot = sum(float(r["EXCESS_USD"] or 0) for r in rows)
    pos = sum(float(r["EXCESS_USD"] or 0) for r in rows if float(r["EXCESS_USD"] or 0) > 0)
    for r in rows:
        r["SHARE_OF_POSITIVE_EXCESS"] = round(float(r["EXCESS_USD"] or 0) / pos, 3) if pos else None
    print(json.dumps({"method": "latest 3 data months vs prior 3 trended at 5%/yr, incurred (paid grossed up by category-month IBNR factor); "
                      "excess = utilization + unit cost; mlr_pts on the rolling-3m premium",
                      "dims": dims, "category": category, "total_excess_usd": round(tot), "total_mlr_pts": round(sum(float(r["MLR_PTS"] or 0) for r in rows), 2),
                      "slices": len(rows), "top": rows[:top]}, indent=1, default=str))
    return 0


def price_options(path, commit):
    """Reserving's options, built from the drivers, priced by GD_SIM_PRICE_OPTIONS on the live data. With --commit the
    procedure enforces the guardrails in code: nothing below the 85% floor is ever written, and one option must land
    low-to-mid band (it becomes OPT-1, the recommendation)."""
    opts = json.load(open(path))
    if not isinstance(opts, list) or not 1 <= len(opts) <= 5:
        raise SystemExit("the file must hold a JSON list of 1-5 options: {name, description, lever, category, subcategory?, provider?, reduction_pct}")
    lit = json.dumps(opts).replace("\\", "\\\\").replace("'", "''")
    r = sq(f"CALL {CORE}.GD_SIM_PRICE_OPTIONS(PARSE_JSON('{lit}'), {'TRUE' if commit else 'FALSE'})")
    out = json.loads(list(r[0].values())[0])
    def rnd(o):
        return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in o.items()}
    out = rnd(out); out["options"] = [rnd(o) for o in out.get("options") or []]
    print(json.dumps(out, indent=1))
    return 0 if (not commit or out.get("committed")) else 3


# ---------- one wake per change, one brief per breach (2026-12-24) ----------
# Several paths wake the Chief of Staff for the same scorecard change (the heartbeat routine, the goal checks it starts,
# the capped-mode task, console nets) and they run in parallel, so each briefed the specialists again (night_a2: Trend
# twice 6 s apart, Reserving 3x, Fix-it two PRs). A claim is a file created with O_EXCL: the first caller for a
# (run, scope, key) wins, every later one is told it is taken and gets the stored result. Keys are never typed by
# hand: 'wake' defaults to the live fingerprint, every other scope to the live breach (story part of this run).
CLAIMS = os.path.join(STATE, "claims")
CLAIM_LEASE_S = int(os.environ.get("GD_CLAIM_LEASE_S", 15 * 60))  # a claim with no result frees up after this (crashed turn)


def breach_key(sf=None):
    """The breach a brief is about: the latest scorecard-moving event of this run (Part 1 resend, Part 2 close, epilogue)."""
    sf = sf or _Sf()
    ev = {r["EVENT_TYPE"]: r["ID"] for r in sf.q(f"SELECT event_type, MAX(event_id) id FROM {CORE}.GD_SIM_EVENTS "
                                                 "WHERE event_type IN ('FEED_RESEND', 'FEB_CLOSE', 'FAST_FORWARD') GROUP BY 1")}
    part = next((n for e, n in (("FAST_FORWARD", "epilogue"), ("FEB_CLOSE", "part2"), ("FEED_RESEND", "part1")) if e in ev), "none")
    return f"{part}#{ev.get({'epilogue': 'FAST_FORWARD', 'part2': 'FEB_CLOSE', 'part1': 'FEED_RESEND'}.get(part), 0)}"


_SPEC_IDS = ("gd-data-quality-lineage", "gd-trend-analyst", "gd-reserving", "gd-finops", "gd-fixit-engineer")
_SPEC_ALIAS = {"dq": "gd-data-quality-lineage", "data-quality": "gd-data-quality-lineage", "trend": "gd-trend-analyst",
               "fixit": "gd-fixit-engineer", "fix-it": "gd-fixit-engineer"}


def canon_scope(scope):
    """brief-/handle- scopes name one specialist however the bot spelled it (rb2 2026-12-25: 'brief-gd-trend' and
    'brief-gd-trend-analyst' both won, so Trend got two briefs 2 s apart)."""
    m = re.fullmatch(r"(brief|handle)-(.+)", scope or "")
    if not m:
        return scope
    who = m.group(2).lower()
    who = _SPEC_ALIAS.get(who.removeprefix("gd-"), who)
    hit = [b for b in _SPEC_IDS if b == who or b.startswith(who) or b == "gd-" + who or b.startswith("gd-" + who)]
    return f"{m.group(1)}-{hit[0]}" if len(hit) == 1 else scope


def _claim_path(scope, key):
    scope = canon_scope(scope)
    run = re.sub(r"\W", "", (load_state("last_reset.json") or {}).get("at", ""))[:20] or "norun"
    return os.path.join(CLAIMS, run, re.sub(r"[^\w.#-]", "_", f"{scope}~{key}") + ".json")


def _default_key(scope, sf=None):
    sf = sf or _Sf()
    return sf.q("SELECT fingerprint FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_FINGERPRINT")[0]["FINGERPRINT"] if scope == "wake" else breach_key(sf)


def claim_peek(scope, key):
    p = _claim_path(scope, key)
    for _ in range(20):  # the winner writes right after O_EXCL creates the file: an empty read means 'just claimed'
        if not os.path.exists(p):
            return None
        try:
            return json.load(open(p))
        except ValueError:
            time.sleep(0.05)
    return {"scope": scope, "key": key, "at": time.time(), "by": "", "result": None}


def claim(scope, key=None, by=""):
    """First caller wins: {claimed: true}; later callers get {claimed: false, at, by, result}. Atomic across processes.
    Every attempt is logged (log.jsonl next to the claims): a refused one is a duplicate prevented (console/tests/dup_briefs.py)."""
    if canon_scope(scope).startswith("brief-") and not _BRIEF_KEY.match(key or ""):  # Round C2: one key per specialist + breach +
        scope, key = _brief_scope_key(scope, None)  # purpose, whatever key a bot typed (try5: Fix-it under COCD-118 and part1#n)
    key = key or _default_key(scope)
    r = _claim(scope, key, by)
    with open(os.path.join(os.path.dirname(_claim_path(scope, key)), "log.jsonl"), "a") as fh:
        fh.write(json.dumps({"t": time.time(), "scope": scope, "key": key, "by": by, "claimed": r["claimed"]}) + "\n")
    return r


def _claim(scope, key, by):
    p = _claim_path(scope, key)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    rec = {"scope": scope, "key": key, "at": time.time(), "by": by, "result": None}
    for _ in range(2):
        try:
            fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, "w") as fh:
                json.dump(rec, fh)
            return dict(rec, claimed=True)
        except FileExistsError:
            old = claim_peek(scope, key) or {}
            if old.get("result") is None and time.time() - float(old.get("at") or 0) > CLAIM_LEASE_S:
                try:
                    os.remove(p)  # lease ran out with no result: the holder died, let this caller redo it
                except FileNotFoundError:
                    pass
                continue
            return dict(old, claimed=False)
    return dict(claim_peek(scope, key) or rec, claimed=False)


def claim_done(scope, key, result):
    if canon_scope(scope).startswith("brief-") and not _BRIEF_KEY.match(key or ""):
        scope, key = _brief_scope_key(scope, None)
    key = key or _default_key(scope)
    p = _claim_path(scope, key)
    rec = claim_peek(scope, key) or {"scope": scope, "key": key, "at": time.time(), "by": ""}
    rec["result"], rec["done_at"] = result, time.time()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    json.dump(rec, open(tmp, "w")); os.replace(tmp, p)
    return rec


def findings(who, wait_s=0):
    """Round C: one specialist's stored result for this breach (what it passed to `claim-done handle-<who>`), so Reserving
    builds its options from Trend's drivers without a second brief. --wait N polls up to N s (max 600) and then returns
    whatever is there; null result = not ready (Reserving then runs driver-mix itself)."""
    scope = canon_scope(f"handle-{who}")
    key = _default_key(scope)
    t0 = time.time()
    while True:
        r = claim_peek(scope, key) or {}
        if r.get("result") or time.time() - t0 >= min(int(wait_s), 600):
            break
        time.sleep(10)
    print(json.dumps({"who": scope.removeprefix("handle-"), "breach": key, "ready": bool(r.get("result")),
                      "result": r.get("result"), "waited_s": int(time.time() - t0)}, default=str))
    return 0


# ---------- Round C2 (2026-12-26): briefs are blocked in code, not by convention ----------
# rc1 try5: the Data Quality-reply conversation briefed Reserving 1 s after the heartbeat conversation did (it never
# claimed), and Fix-it was claimed under two keys (COCD-118 from the cleanup gate, part1#n from the breach). Now:
#  * the Chief of Staff sends a brief only with a token from `demo_ops.py brief <bot> --purpose P`: ONE canonical key
#    per specialist, run, breach and purpose; a second call is refused 'already briefed at hh:mm:ss' (exit 3);
#  * every specialist's first command on a CoS message is `demo_ops.py accept-brief <self> <token>`: no token, an
#    unknown token or a token already used is refused the same way and the specialist ends the conversation silently.
#  * legacy `claim brief-<bot> [--key ...]` maps to the same ledger key, so the cleanup gate and run-progress read one record.
_BRIEF_KEY = re.compile(r"(part1|part2|epilogue|none)#\d+~(investigate|fix|cleanup|followup:[a-z0-9-]+)$")
BRIEF_PURPOSES = {"investigate": "investigate", "check": "investigate", "data-check": "investigate", "drivers": "investigate",
                  "price": "investigate", "pricing": "investigate", "options": "investigate", "breach": "investigate",
                  "fix": "fix", "pr": "fix", "code-fix": "fix", "fix-pr": "fix",
                  "cleanup": "cleanup", "remediate": "cleanup", "clean-up": "cleanup"}


def _brief_purpose(spec, purpose):
    p = (purpose or "investigate").strip().lower()
    if p.startswith("followup:") and re.fullmatch(r"followup:[a-z0-9-]{2,40}", p):
        return p  # a new question it was not asked: allowed once per topic
    p = BRIEF_PURPOSES.get(p)
    if p is None:
        raise SystemExit(f"unknown brief purpose {purpose!r}: use investigate | fix | cleanup | followup:<topic>")
    return "fix" if spec == "gd-fixit-engineer" and p == "investigate" else p  # Fix-it has one brief: the code fix


def _brief_scope_key(bot, purpose):
    scope = canon_scope(bot if bot.startswith("brief-") else f"brief-{bot}")
    spec = scope.removeprefix("brief-")
    if spec not in _SPEC_IDS:
        raise SystemExit(f"not a demo specialist: {bot!r} (one of {', '.join(_SPEC_IDS)})")
    bk = breach_key()
    if spec == "gd-fixit-engineer" and not bk.startswith("part1"):
        ev = _Sf().q(f"SELECT MAX(event_id) id FROM {CORE}.GD_SIM_EVENTS WHERE event_type = 'FEED_RESEND'")
        bk = f"part1#{(ev[0]['ID'] if ev else 0) or 0}"  # the code fix belongs to Part 1's breach, whenever it is asked
    return scope, f"{bk}~{_brief_purpose(spec, purpose)}"


def _hms(t):
    return time.strftime("%H:%M:%S", time.localtime(float(t or time.time())))


def _tokens_path():
    run = re.sub(r"\W", "", (load_state("last_reset.json") or {}).get("at", ""))[:20] or "norun"
    return os.path.join(CLAIMS, run, "brief_tokens.json")


def brief(bot, purpose, by=""):
    scope, key = _brief_scope_key(bot, purpose)
    r = claim(scope, key, by or "brief")
    if not r.get("claimed"):
        msg = f"already briefed at {_hms(r.get('at'))}"
        print(json.dumps({"briefed": False, "specialist": scope[6:], "purpose": key.split("~")[1], "error": msg,
                          "result": r.get("result"),
                          "meaning": f"REFUSED: {scope[6:]} was {msg} for this. Send it nothing; end this conversation (no reply)."}))
        return 3
    import secrets, fcntl
    tok = secrets.token_hex(4)
    tp = _tokens_path()
    os.makedirs(os.path.dirname(tp), exist_ok=True)
    with open(tp + ".lock", "a+") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        d = json.load(open(tp)) if os.path.exists(tp) else {}
        d[tok] = {"spec": scope[6:], "scope": scope, "key": key, "at": time.time(), "accepted_at": None}
        json.dump(d, open(tp, "w"))
    claim_done(scope, key, f"briefed {_hms(time.time())}")
    print(json.dumps({"briefed": True, "specialist": scope[6:], "purpose": key.split("~")[1], "token": tok,
                      "send": f"Put the line `[brief {tok}]` first in the one message you now send to {scope[6:]}. "
                              "This token works once; never send this specialist a second message about it."}))
    return 0


def accept_brief(me, tok):
    """Specialist side: refuse anything that is not a fresh, unused token issued for me."""
    me = canon_scope(f"brief-{me}").removeprefix("brief-")
    import fcntl
    tp = _tokens_path()
    os.makedirs(os.path.dirname(tp), exist_ok=True)
    with open(tp + ".lock", "a+") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        d = json.load(open(tp)) if os.path.exists(tp) else {}
        t = d.get((tok or "").strip("[] ").removeprefix("brief ").strip())
        mine = sorted((v for v in d.values() if v["spec"] == me), key=lambda v: v["at"])
        last = f"already briefed at {_hms(mine[-1]['at'])}" if mine else "no brief was issued for you in this run"
        if not t or t["spec"] != me:
            why = last
        elif t["accepted_at"]:
            why = f"already briefed at {_hms(t['at'])} (this brief was taken at {_hms(t['accepted_at'])})"
        else:
            t["accepted_at"] = time.time()
            json.dump(d, open(tp, "w"))
            print(json.dumps({"accepted": True, "purpose": t["key"].split("~")[1], "briefed_at": _hms(t["at"])}))
            return 0
    with open(os.path.join(os.path.dirname(tp), "log.jsonl"), "a") as fh:
        fh.write(json.dumps({"t": time.time(), "scope": f"accept-{me}", "key": tok, "by": me, "claimed": False}) + "\n")
    print(json.dumps({"accepted": False, "error": why,
                      "meaning": f"REFUSED: {why}. Do no work and send no reply; end this conversation now."}))
    return 3


def briefs_ledger():
    tp = _tokens_path()
    d = json.load(open(tp)) if os.path.exists(tp) else {}
    out = {}
    for v in sorted(d.values(), key=lambda v: v["at"]):
        out.setdefault(v["spec"], []).append(f"{_hms(v['at'])} {v['key'].split('~')[1]} ({v['key'].split('~')[0]})"
                                             + ("" if v["accepted_at"] else " not yet taken"))
    return out


def claim_cmd(argv, done=False):
    """claim <scope> [--key K] [--by who]  |  claim-done <scope> [--key K] "<result>" """
    a, o = list(argv), {}
    for n in ("--key", "--by"):
        if n in a and a.index(n) + 1 < len(a):
            i = a.index(n); o[n] = a[i + 1]; del a[i:i + 2]
    key, by = o.get("--key"), o.get("--by", "")
    if not a or not re.fullmatch(r"[a-z][\w-]{1,40}", a[0]):
        print('usage: demo_ops.py claim <scope> [--key K] [--by who] | claim-done <scope> [--key K] "<result>"'); return 2
    scope = a.pop(0)
    r = claim_done(scope, key, " ".join(a)) if done else claim(scope, key, by)
    if not done and not r.get("claimed"):
        # plain meaning for the bot, so it never reports a prevented duplicate as 'could not send' (2026-12-24, COCD-88)
        at = time.strftime("%H:%M", time.localtime(float(r.get("at") or time.time())))
        what = scope.replace("brief-gd-", "").replace("-", " ")
        r["meaning"] = (f"Already done: {what} was handled at {at} in another conversation"
                        + (f" ({r['result']})" if r.get("result") else "")
                        + ". Do not repeat it. Report it as done in plain words; never say 'claimed' or 'another turn'.")
    print(json.dumps({k: v for k, v in r.items()}, default=str))
    return 0


def story_closed(sf):
    """The story is over once the goal is met (policy active and monitored) and the simulated closes after it are in.
    Nothing is left for the goal watch to do then (2026-12-24: it kept waking the CoS every ~2 min after the end)."""
    ff = sf.q(f"SELECT 1 FROM {CORE}.GD_SIM_EVENTS WHERE event_type = 'FAST_FORWARD' LIMIT 1")
    mon = sf.q(f"SELECT 1 FROM {CONSOLE_FACTS} WHERE key = 'monitoring' AND COALESCE(value, '') = 'on' LIMIT 1")
    return bool(ff and mon)


def cos_task(title, notes):
    notes += SLACK_STYLE_NOTE
    code, r = http("POST", SNOWBOTS + "/tasks", body={"title": "[GD run] " + title, "notes": notes, "personaId": GOAL_BOT,
                                                     "project": "Goal-Driven Actuary Demo", "priority": "high", "start": True})
    return code == 200


_WATCH_AT = 0


def bot_last_active(bot):
    """Seconds since the bot's latest activity in any of its conversations (None if it has none)."""
    try:
        with urllib.request.urlopen(SNOWBOTS + "/sessions?botId=" + bot, timeout=10) as r:
            # ?botId= does not filter: keep only this bot's own conversations
            last = max([(x.get("lastAt") or 0) for x in json.load(r)["sessions"] if x.get("personaId") == bot] or [0])
        return time.time() - last / 1000 if last else None
    except Exception:  # noqa: BLE001 - unknown means treat as idle
        return None


def watch_sync(sf):
    """The goal watch runs only while a demo goal is live: on (every minute) after the Chief Actuary approves, off when it closes.
    Hands off during a reset: the reset runs the watch for the Day-0 baseline and switches it off itself."""
    global _WATCH_AT
    if time.time() - _WATCH_AT < 10:
        return
    _WATCH_AT = time.time()
    if sf.q(f"SELECT 1 FROM {CORE}.GD_CONSOLE_COMMANDS WHERE cmd = 'reset' AND status IN ('PENDING', 'RUNNING') LIMIT 1"):
        return
    live = any(g["status"] == "active" for g in demo_goals())
    # Goal met and the closes after it are in: the story is over, so the watch stays off (2026-12-24: it woke the CoS
    # every ~2 min after the end). The epilogue post comes from console_wakes, not from the watch.
    if live and story_closed(sf):
        live = False
    # Hold the watch while the Chief of Staff Bot is mid-turn: a second wake-up during the first (run 10, 22:14:51)
    # only duplicates work. The change is still there when the watch resumes, so the next check wakes it once.
    busy = bot_last_active(GOAL_BOT)
    if live and busy is not None and busy < 45:
        live = False
    hb = heartbeat() or {}
    if live and heartbeat_capped(hb):  # the routine can no longer wake anyone today: wake the Chief of Staff with a task
        fp = sf.q("SELECT fingerprint FROM GOAL_DRIVEN_DEMO.CORE.GD_V_GOAL_FINGERPRINT")[0]["FINGERPRINT"]
        wf = load_state("watch_fallback.json") or {}
        if fp != wf.get("fp") and claim_peek("wake", fp):  # a CoS turn already took this change: nothing to wake
            save_state("watch_fallback.json", {"fp": fp})
        elif fp != wf.get("fp"):
            c, _ = http("POST", SNOWBOTS + "/tasks", body={"title": f"[GD run] Scorecard changed: {wf.get('fp')} -> {fp}",
                        "notes": HEARTBEAT_TITLE + f"\n\nBefore: {wf.get('fp')}\nNow: {fp}\n(Woken by the console agent: the heartbeat routine hit its 48 AI runs for today.)",
                        "personaId": GOAL_BOT, "project": "Goal-Driven Actuary Demo", "priority": "high", "start": True})
            print(time.strftime("%H:%M:%S"), f"heartbeat capped: woke the Chief of Staff with a task ({wf.get('fp')} -> {fp}): HTTP {c}", flush=True)
            if c == 200:
                save_state("watch_fallback.json", {"fp": fp})
    if live != bool(hb.get("enabled")) or (live and hb.get("schedule") != WATCH_SCHEDULE):
        c, _ = http("PATCH", SNOWBOTS + f"/bots/{GOAL_BOT}/routines/{HEARTBEAT}", body={"enabled": live, "schedule": WATCH_SCHEDULE})
        print(time.strftime("%H:%M:%S"), f"goal watch {'on (every minute)' if live else 'held (Chief of Staff Bot mid-turn or no live goal)'}: HTTP {c}", flush=True)


def console_wakes(sf, f):
    """Story hand-offs nothing else wakes the Chief of Staff for. Each fires once per Day 0."""
    lr = load_state("last_reset.json") or {}
    # Nothing fires during a reset: the facts still show the last run, so every trigger would fire again
    # (2026-12-20 run 12: two CoS wakes and the 3-close epilogue started mid-reset, moving the clock past Day 0)
    if lr.get("running") or sf.q(f"SELECT 1 FROM {CORE}.GD_CONSOLE_COMMANDS WHERE cmd = 'reset' AND status IN ('PENDING', 'RUNNING') LIMIT 1"):
        return
    at = lr.get("at", "")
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
    p2_age = sf.q(f"SELECT DATEDIFF(second, MAX(event_ts), CURRENT_TIMESTAMP()::TIMESTAMP_NTZ) a FROM {CORE}.GD_SIM_EVENTS WHERE event_type = 'FEB_CLOSE'")[0]["A"]
    # Part 2 starts with the Data Quality Bot (the app's step order): count only its work after the Feb close. The Feb close
    # must also be newer than the last reset, or a restarted agent wakes the CoS on the previous run's state (run7, 18:19).
    since_reset = time.time() - datetime.fromisoformat(at.replace("Z", "+00:00")).timestamp() if at else 0
    # Briefed = Trend or Reserving has worked since the Feb close. Counting the Data Quality Bot was wrong: its clean answer
    # lands in a peer chat that wakes no one, so the net never fired and Part 2 stalled (xr1 2026-12-25, 20 min idle).
    sp_age = [a for a in (bot_last_active("gd-trend-analyst"), bot_last_active("gd-reserving")) if a is not None]
    p2_briefed = p2_age is not None and bool(sp_age) and min(sp_age) < p2_age
    if p2_age is not None and p2_age > since_reset:
        p2_age = None
    # Part 1: Data Quality reported 'not clean' 3+ min ago and no cleanup [Decision] is posted (soak1 2026-12-25: the CoS briefed
    # Fix-it, then its turn hung before the post and nothing woke it for 25 min)
    dqh = claim_peek("handle-gd-data-quality-lineage", breach_key(sf)) if "FEED_RESEND" in ev and "FEB_CLOSE" not in ev else None
    p1_stuck = bool(dqh and str(dqh.get("result") or "").lower().startswith("not clean") and dqh.get("done_at")
                    and time.time() - dqh["done_at"] > 180 and not get("slack_dq_decision")[1] and "REMEDIATE_BATCH" not in ev)
    wakes = {
        "part1_decision": (p1_stuck,
                           "Part 1: post the cleanup [Decision] now",
                           f"Presenter console safety net: the Data Quality Bot reported '{str((dqh or {}).get('result') or '')[:200]}' 3+ minutes ago "
                           f"and no cleanup [Decision] is in #demo-gd-data-steward yet. Brief Fix-it first if `{OPS} brief gd-fixit-engineer --purpose fix` "
                           f"gives a token (send its [brief <token>] line first; refused = already briefed), then post the cleanup [Decision] with `{OPS} decision cleanup \"...\"` (name the Jira key). Then complete this task."),
        "part2_plan": (p2_age is not None and p2_age > 180 and mlr["STATUS"] != "on_track" and not p2_briefed
                       and not get("ops_action_status")[0],
                       "Part 2 breach: run the goal plan now",
                       f"Presenter console safety net: MLR is out of band after the Feb close ({float(mlr['VALUE']):.2f}%) and no specialist "
                       f"has been briefed in this run for 3+ minutes. Run `{OPS} run-progress` and do its `next` line now: plan the team from note "
                       "capability-catalog and send the briefs (gd-goal-steward). Earlier chat lines about briefs already sent are from a previous run. Then complete this task."),
        "part1_met": ("REMEDIATE_BATCH" in ev and mlr["STATUS"] == "on_track" and get("pr_merged")[0] == "true"
                      and get("guard_deployed")[0] == "true" and "FEB_CLOSE" not in ev,
                      "Part 1 goal met: post it",
                      f"Presenter console: Part 1 is complete. Post ONE message in #demo-gd-chief-of-staff (C0CURBWSFQC) with `{OPS} say C0CURBWSFQC - \"...\"`: "
                      f"'[CoS] Part 1 done: MLR is back at *{float(mlr['VALUE']):.1f}%*, inside our 86-87% band, just by removing the double-counted claims. "
                      f"No pricing action was needed.\\nThe code fix that blocks repeat files is reviewed, approved and live (<{get('pr')[1]}|pull request>, "
                      f"logged in Jira {(get('jira')[0] or '').split(' ')[0]}). The data-feed score recovers on its own as the bad day ages out of the 30-day window. \u2014 Chief of Staff' "
                      "Do not draft options and do not open new tasks. Then complete this task."),
        "um_accepted": (bool(acts.get("action_id")),
                        "UM Director accepted OPT-1: activate + monitor",
                        f"Plan Operations shows action {acts.get('action_id')} (OPT-1) ACCEPTED by the UM Director. Now, in order: "
                        f"1. `bash ~/Projects/goal-driven-actuary-demo/ops_v11/tests/cos_ops.sh activate {acts.get('action_id')}` (activate_policy via MCP; "
                        "it is refused unless ACCEPTED). 2. Reply in the options [Decision] thread in #demo-gd-chief-actuary: "
                        "'[CoS] Approved and done: the UM Director accepted the <approved option name, from GD_OPTIONS> policy, and it is now live in Plan Operations. "
                        "It takes effect from the next month-end close. Details in thread. \u2014 Chief of Staff' (put the policy id in a thread reply, not the post). "
                        "Then end your turn: do NOT wait for the mirror and do NOT run monitor-setup; savings monitoring starts automatically once the policy shows ACTIVE. "
                        "Never call GD_SIM_APPLY_OPTION. Use demo_ops.py say for Slack if this turn has no Slack tool."),
        "review": (get("monitoring")[0] == "on",
                   "Draft next month's review update",
                   "Part 2 is met (UM policy active and monitored). Draft the update for next month's Chief Actuary review and post it in "
                   f"#demo-gd-chief-of-staff (C0CURBWSFQC) with `{OPS} say C0CURBWSFQC - \"[CoS] Draft for next month's review: ...\"`. Cover: "
                   "Part 1 (duplicate resend, MLR breach and recovery, Jira + PR), Part 2 (Feb close OP infusion trend, OPT-1 approved by the "
                   "Chief Actuary, UM Director accepted, policy active, any lever ruled out below the 85% floor), what is being watched "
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
    # Fix-it safety net: the Chief of Staff Bot briefs the Fix-it Bot itself after the cleanup. Only if it has not done so
    # 4 min after the remediation (no Fix-it conversation since then) does the agent start one, so Part 1 never stalls.
    # (2026-12-20: at 20 s this fired before the Chief of Staff Bot's own brief, so the PR came from automation.)
    # 4-15 min after this run's cleanup only: later it is a finished run's leftover, and starting Fix-it then raced the next
    # reset (2026-12-22 05:31: a PR built on the old main, which the reset then rewrote, so it could not merge).
    # Parallel tracks (Jeevan 2026-12-23): the code fix starts with the cleanup [Decision], not after the cleanup. The clock
    # runs from that post (cached once seen); the remediation event stays the fallback for a run without a Decision post.
    # No extra Slack call (2026-12-23: one more history read per loop tipped the agent into Slack rate limits and an
    # approval showed 96 s late): the cleanup [Decision] link is already a fact; its permalink carries the post's ts.
    # Parallel tracks start at the diagnosis (Jeevan 2026-12-23, run3): the moment Data Quality logs this run's data incident (Jira key
    # fact), open a separate Chief of Staff task to brief Fix-it now, so the code fix does not wait for the DQ report to reach the CoS
    # or for the cleanup [Decision]. The CoS still does the briefing (it coordinates); the skill makes a second brief a no-op.
    jkey = (get("jira")[0] or "").split(" ")[0]
    if jkey and not get("pr")[1] and f"fixit_wake_{jkey}" not in st["fired"]:
        st["fired"].add(f"fixit_wake_{jkey}") if isinstance(st["fired"], set) else st["fired"].append(f"fixit_wake_{jkey}")
        http("POST", SNOWBOTS + "/tasks", body={"title": f"[GD run] Data issue {jkey}: start both tracks now (cleanup ask + code fix)",
             "personaId": "gd-demo-chief-of-staff", "project": "Goal-Driven Actuary Demo", "priority": "urgent", "start": True,
             "notes": (f"Data Quality just logged data incident {jkey} (duplicate claim lines). Do BOTH now, in this one turn, without asking anyone: "
                       f"(1) post the cleanup [Decision] to the Data Steward with `{OPS} decision cleanup \"<text>\"` per gd-goal-steward step 3a.2 "
                       f"(line count, paid $ and MLR before/after from Data Quality's report in run-findings or the Jira ticket; never run dq-incident again, it would open a second ticket); "
                       "posted:false means it is already up, which is fine. "
                       f"(2) run `{OPS} brief gd-fixit-engineer --purpose fix`; only if it prints briefed: true, send gd-fixit-engineer ONE message, its [brief <token>] line first: {jkey}, root cause (the vendor resend "
                       f"of the Lakeside file got past intake: add a duplicate guard to intake), run `{OPS} fixit-pr {jkey}` to open the PR now; then append "
                       f"'Fix-it briefed {jkey}' to note run-findings. These need no approval: never end with 'say go' or a question. Then end the task.")})
        save_state("console_wakes.json", st)  # once per incident, even if a later trigger in this pass fails
    if "dq_decision_ts" not in st:
        mm = re.search(r"/p(\d{10})(\d{6})", get("slack_dq_decision")[1] or "")
        if mm:
            st["dq_decision_ts"] = float(mm.group(1) + "." + mm.group(2))
    rem_age = (time.time() - st["dq_decision_ts"]) if st.get("dq_decision_ts") else sf.q(
        f"SELECT DATEDIFF(second, MAX(event_ts), CURRENT_TIMESTAMP()::TIMESTAMP_NTZ) s FROM {CORE}.GD_SIM_EVENTS "
        "WHERE event_type = 'REMEDIATE_BATCH'")[0]["S"]
    briefed = False
    if rem_age is not None and 150 < rem_age < 900 and not get("pr")[1] and "fixit" not in st["fired"]:
        try:
            with urllib.request.urlopen(SNOWBOTS + "/sessions?botId=gd-fixit-engineer", timeout=10) as r:
                # briefed AND still at it: a Fix-it conversation since the remediation, active in the last 90 s. A brief that
                # ended without a PR (2026-12-22: it wrote a proposal instead) counts as not briefed, so the net still fires.
                briefed = any(x.get("personaId") == "gd-fixit-engineer" and x["createdAt"] / 1000 > time.time() - rem_age
                              and time.time() - (x.get("lastAt") or x["createdAt"]) / 1000 < 90
                              for x in json.load(r)["sessions"])
        except Exception:
            pass
    if rem_age is not None and 150 < rem_age < 900 and not briefed and not get("pr")[1] and "fixit" not in st["fired"]:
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
                      "notes": f"Run `{OPS} fixit-pr {key}`. That is all: the agent posts the PR link in Slack itself."})[0] == 200
        if ok:
            st["fired"].append("fixit"); print(time.strftime("%H:%M:%S"), "Fix-it safety net: started (no brief from the Chief of Staff Bot 2.5 min after the cleanup decision)", flush=True)
    # The safety net's PR link is posted by the agent, with the real URL (run 12: the bot posted "Fix-it PR for COCD-32:" and no link)
    if "fixit" in st["fired"] and get("pr")[1] and "fixit_link" not in st["fired"]:
        st["fired"].append("fixit_link")
        key = (get("jira")[0] or "").split(" ")[0]
        if not any("Code review needed" in m.get("text", "") for m in since_marker(CO_CH)):  # fixit-pr already pinged
          say(CO_CH, "-", f"[CoS] Code review needed for {key}: <{get('pr')[1]}|{get('pr')[0]}>. It goes to the code owner for review.")
    # Exec story (2026-12-20): the app starts only reset, the hand-off and the two scenarios; the rest follows reality.
    # 1) The code owner merges the fix PR in GitHub -> start the gated PROD deploy (what the old 'merge PR' button did).
    pr_url = get("pr")[1]
    if (pr_url and get("pr_merged")[0] == "true" and get("guard_deployed")[0] != "true"
            and "auto_release" not in st["fired"] and not (get("deploy_run")[0] or "").startswith(("in_progress", "queued"))):
        st["fired"].append("auto_release")
        n = pr_url.rstrip("/").rsplit("/", 1)[-1]
        threading.Thread(target=lambda: subprocess.run([sys.executable, os.path.abspath(__file__), "release", n],
                                                       capture_output=True, text=True, timeout=1500), daemon=True).start()
        print(time.strftime("%H:%M:%S"), f"PR #{n} merged by the code owner: started the gated PROD deploy", flush=True)
    # 1b) Policy ACTIVE in the mirror -> turn on savings monitoring (mechanical, like a scheduled job). The Chief of
    # Staff Bot activates the policy and posts the update; it no longer waits inside its turn for the mirror.
    if get("ops_policy_status")[0] == "ACTIVE" and get("monitoring")[0] != "on" and "auto_monitor" not in st["fired"]:
        st["fired"].append("auto_monitor")
        threading.Thread(target=lambda: subprocess.run([sys.executable, os.path.abspath(__file__), "monitor-setup"],
                                                       capture_output=True, text=True, timeout=600), daemon=True).start()
        print(time.strftime("%H:%M:%S"), "policy active: started savings monitoring", flush=True)
    # 2) Policy active and monitored -> run the simulated epilogue (3 closes) once, labelled simulated in the app.
    watch_sync(sf)
    # The closes apply a policy only once it is in the Snowflake mirror (GD_SYNC_OPS_POLICIES), which lags the UM app:
    # wait for the mirror itself, or the epilogue runs without the policy and MLR climbs (2026-12-20: 89.02%).
    mirrored = get("monitoring")[0] == "on" and bool(sf.q(f"SELECT 1 FROM {CORE}.GD_V_OPS_PIPELINE WHERE policy_status = 'ACTIVE' LIMIT 1"))
    if mirrored and "FAST_FORWARD" not in ev and "auto_epilogue" not in st["fired"]:
        st["fired"].append("auto_epilogue")
        threading.Thread(target=lambda: _Sf().q(f"CALL {CORE}.GD_SIM_FAST_FORWARD(3)"), daemon=True).start()
        print(time.strftime("%H:%M:%S"), "monitoring on: started the simulated epilogue (3 closes)", flush=True)
    # Re-arm the Part 1 wrap-up if it never landed (rcf2 2026-12-26: the CoS harness hung on session/new for 20 min, all
    # 3 re-starts of the one wake task timed out, nothing asked again, and Scenario 2 stayed locked). Only while the post
    # is missing, the CoS is idle and no such task is running; a fresh task, at most 3 times, 6+ min apart.
    fired_at = st.setdefault("fired_at", {})
    rearm = st.setdefault("rearm", {})
    if ("part1_met" in st["fired"] and get("p1_wrap")[0] != "true" and "FEB_CLOSE" not in ev
            and time.time() - fired_at.get("part1_met", time.time()) > 360 and rearm.get("part1_met", 0) < 3
            and (bot_last_active(GOAL_BOT) or 1e9) > 120):
        old = [t for t in tasks() if t.get("personaId") == GOAL_BOT and t.get("status") == "open"
               and t["title"] == "[GD run] " + wakes["part1_met"][1]]
        if not any(t.get("working") for t in old):
            for t in old:
                http("DELETE", SNOWBOTS + "/tasks/" + t["id"])
            st["fired"].remove("part1_met")
            rearm["part1_met"] = rearm.get("part1_met", 0) + 1
            print(time.strftime("%H:%M:%S"), f"Part 1 wrap-up still missing: re-arming the wake ({rearm['part1_met']}/3)", flush=True)
    for k, (cond, title, notes) in wakes.items():  # noqa: B007
        if cond and k not in st["fired"] and cos_task(title, notes):
            st["fired"].append(k)
            fired_at[k] = time.time()
            print(time.strftime("%H:%M:%S"), "woke CoS:", k, flush=True)
    # A wake task created while the CoS was busy can stay queued (never started): 'Draft next month's review update'
    # sat open on 2026-12-20. Re-start any open, idle [GD run] CoS task older than 2 min, at most 3 times each.
    kicks = st.setdefault("kicks", {})
    now_ms = time.time() * 1000
    idle = bot_last_active(GOAL_BOT)
    if idle is not None and idle < 120:  # it is working: the queued task starts when it is free (runs 10-11 doubled work)
        save_state("console_wakes.json", st)
        return
    for t in tasks():
        if (t.get("personaId") == GOAL_BOT and t.get("status") == "open" and not t.get("working")
                and t["title"].startswith("[GD run]") and now_ms - (t.get("createdAt") or now_ms) > 120000
                and kicks.get(t["id"], 0) < 3):
            # never re-start work whose result is already recorded (2026-12-23/24: Scene 0 was re-started after its
            # proposal was posted, and a goal approval after the goal went live: duplicate-post risk)
            done_why = None
            if "Scene 0" in t["title"] and load_state("goal_proposals.json", {"posts": {}})["posts"]:
                done_why = "goal proposal already posted"
            elif "Goal approval" in t["title"] and int((f.get("goals_live") or (None,))[0] or 0) >= 1:
                done_why = "goal already live"
            if done_why:
                kicks[t["id"]] = 3   # never kick it again
                print(time.strftime("%H:%M:%S"), f"not re-starting CoS task ({done_why}): {t['title'][:60]}", flush=True)
                continue
            c, _ = http("POST", SNOWBOTS + f"/tasks/{t['id']}/start", body={})
            kicks[t["id"]] = kicks.get(t["id"], 0) + 1
            print(time.strftime("%H:%M:%S"), f"re-started queued CoS task ({kicks[t['id']]}/3): {t['title'][:60]} HTTP {c}", flush=True)
    save_state("console_wakes.json", st)


HB_AFTER = ("feed_resend", "feb_close", "fast_forward")  # APP steps that move the scorecard


def _kick_heartbeat(cmd, cid):
    """Run the CoS heartbeat now instead of waiting up to 5 min for its schedule (same call as heartbeat_day0)."""
    try:
        if story_closed(_Sf()):  # (2026-12-24) the story is over: no wake for the last closes, the epilogue task reports them
            return
        c, _ = http("POST", SNOWBOTS + f"/bots/{GOAL_BOT}/routines/{HEARTBEAT}/run", body={})
        print(time.strftime("%H:%M:%S"), f"heartbeat run after {cmd} #{cid}: HTTP {c}", flush=True)
    except Exception as e:  # noqa: BLE001 - the scheduled heartbeat still catches it
        print(time.strftime("%H:%M:%S"), f"heartbeat run after {cmd} #{cid} failed: {e}", flush=True)


ACTIVE_WINDOW_S = int(os.environ.get("GD_ACTIVE_WINDOW_S", 45 * 60))  # stay active this long after the last command or bot activity
IDLE_POLL_S = 5
IDLE_HEARTBEAT_S = 20 * 60  # the app treats an idle agent as live for up to 25 min


_WATCHER = None


def watcher_session(on):
    """The Slack approvals watcher runs only during a demo session: started when the agent goes active, stopped when idle.
    It inherits this process's environment (GD_APPROVER, GD_TEST_NOTE, POLL) and logs to .demo_state/watcher.log."""
    global _WATCHER
    alive = _WATCHER is not None and _WATCHER.poll() is None
    if on and not alive:
        log = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".demo_state", "watcher.log"), "a")
        _WATCHER = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "approvals_watcher.py")],
                                    stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
        print(time.strftime("%H:%M:%S"), f"approvals watcher started (pid {_WATCHER.pid})", flush=True)
    elif not on and alive:
        _WATCHER.terminate(); _WATCHER.wait(timeout=20)
        print(time.strftime("%H:%M:%S"), "approvals watcher stopped: no demo session", flush=True)


def _demo_busy():
    """A live demo goal or a working demo bot task (SnowBots API: no warehouse)."""
    try:
        return any(g["status"] == "active" for g in demo_goals()) or any(
            t.get("working") or t.get("status") == "running" for t in run_tasks())
    except Exception:
        return False


def console_agent():
    import threading, atexit, signal
    atexit.register(lambda: watcher_session(False))  # never leave the watcher running without the agent
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    sf, last_slow = _Sf(), 0
    done_sql = (f"SELECT cmd_id, cmd FROM {CONSOLE_CMDS} WHERE runner = 'APP' AND status = 'DONE' "
                f"AND cmd IN ({', '.join(repr(c) for c in HB_AFTER)})")
    hb_seen = {r["CMD_ID"] for r in sf.q(done_sql)}  # only steps that finish after the agent starts
    # Commands queued while the agent was down are stale (e.g. yesterday's run): never replay them on start.
    sf.q(f"UPDATE {CONSOLE_CMDS} SET status = 'EXPIRED', done_ts = CURRENT_TIMESTAMP()::TIMESTAMP_NTZ, "
         "result = 'expired: queued while the agent was offline, or orphaned by an agent that stopped' "
         "WHERE (runner = 'AGENT' AND status = 'RUNNING') "  # only this agent runs AGENT commands: a RUNNING one is orphaned
         "OR (status IN ('PENDING', 'RUNNING') AND requested_ts < DATEADD(minute, -10, CURRENT_TIMESTAMP()::TIMESTAMP_NTZ))")
    print(f"console agent: polling {CONSOLE_CMDS} every 3s while a demo is active; idle between demos "
          f"(warehouse-free check every {IDLE_POLL_S}s)", flush=True)
    active_until, rows_seen, idle_hb = time.time() + ACTIVE_WINDOW_S, None, 0
    while True:
        try:
            # Idle between demos: SHOW TABLES runs in cloud services, so the warehouse can suspend. A button press adds a
            # command row, which wakes the agent within IDLE_POLL_S. A live demo goal or a working bot task keeps it active.
            if time.time() > active_until:
                rows = sf.q(f"SHOW TABLES LIKE 'GD_CONSOLE_COMMANDS' IN SCHEMA {CORE}")[0]["rows"]
                if rows_seen is not None and rows != rows_seen or _demo_busy():
                    active_until = time.time() + ACTIVE_WINDOW_S
                    print(time.strftime("%H:%M:%S"), "active: demo activity", flush=True)
                rows_seen = rows
                if time.time() <= active_until:
                    continue
                watcher_session(False)
                if time.time() - idle_hb > IDLE_HEARTBEAT_S:  # keeps the app's Live light on (one short warehouse wake)
                    set_facts(sf, {"agent_heartbeat": (f"{time.time():.0f}", None), "agent_mode": ("idle", None)})
                    idle_hb = time.time()
                    print(time.strftime("%H:%M:%S"), "idle: no demo activity", flush=True)
                save_state("console_agent_heartbeat.json", {"at": time.time(), "mode": "idle"})
                time.sleep(IDLE_POLL_S)
                continue
            rows_seen = None
            watcher_session(True)
            for c in sf.q(f"SELECT cmd_id, cmd, args FROM {CONSOLE_CMDS} WHERE runner = 'AGENT' AND status = 'PENDING' ORDER BY cmd_id"):
                active_until = time.time() + ACTIVE_WINDOW_S
                n = sf.q(f"UPDATE {CONSOLE_CMDS} SET status = 'RUNNING', started_ts = CURRENT_TIMESTAMP()::TIMESTAMP_NTZ "
                         "WHERE cmd_id = %s AND status = 'PENDING'", (c["CMD_ID"],))
                print(time.strftime("%H:%M:%S"), "run", c["CMD"], c["CMD_ID"], flush=True)
                threading.Thread(target=_console_run, args=(_Sf(), c), daemon=True).start()
            for r in sf.q(done_sql):
                if r["CMD_ID"] not in hb_seen:
                    hb_seen.add(r["CMD_ID"])
                    threading.Thread(target=_kick_heartbeat, args=(r["CMD"], r["CMD_ID"]), daemon=True).start()
            slow = time.time() - last_slow > 5  # links + hand-offs every 5 s (was 15): each approval shows sooner
            if slow and _demo_busy():
                active_until = max(active_until, time.time() + ACTIVE_WINDOW_S)
            f = refresh_console_facts(sf, slow)
            f["agent_mode"] = ("active", None)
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
        if not alive:  # console_agent.sh starts the watcher itself and does not refresh watcher.pid
            out = subprocess.run(["pgrep", "-f", "ops/approvals_watcher.py"], capture_output=True, text=True).stdout.split()
            if out:
                pid, alive = {"pid": int(out[0])}, True
        hb = load_state("watcher_heartbeat.json", {})
        age = time.time() - hb.get("at", 0)
        return alive and age < 90, f"pid {pid and pid['pid']}, last poll {int(age)}s ago" if alive else "not running: goal_driven_demo/approvals_watcher.sh start"

    def c_slack():
        a = slack("auth.test")
        h = slack("conversations.history", channel=CA_CH, limit=1)
        return a.get("ok") and h.get("ok"), f"app {a.get('user')}: history {h.get('ok') or h.get('error')}; user token {'set' if slack_user_token() else 'not set (channel clear uses Day-0 marker)'}"

    def c_jira():
        i = jira("getJiraIssue", {"issueIdOrKey": "COCD-8", "fields": ["summary"]})
        return i["key"] == "COCD-8", f"COCD-8 '{i['fields']['summary']}' readable via Atlassian MCP"

    def c_heartbeat():
        _, r = http("GET", SNOWBOTS + "/bots/gd-demo-chief-of-staff/routines")
        hb = [x for x in r.get("routines", []) if x.get("kind") == "check" and (x.get("enabled") or (x["name"] == HEARTBEAT and not demo_goals()))]
        return bool(hb), ", ".join(x["name"] + ("" if x.get("enabled") else " (off until the goal is approved)") for x in hb) or "no fingerprint heartbeat"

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
        ps = personas()
        ok = sum(1 for p in ps if p["slack_channel_id"] in SLACK_CHANNELS) >= 3
        return c == 200 and "goals" in r and ok, f"SnowBots /goals reachable; persona directory {len(ps)} roles ({'channels set' if ok else 'channels MISSING'})"

    chk("v1.3 goal API + persona directory", c_goal_api)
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
    if cmd == "timings":  # per-step timings of the current run (or --last for the last archived one), slowest first
        if "--last" in sys.argv:
            rows = open(os.path.join(STATE, "step_timings_history.jsonl")).read().strip().splitlines()
            t = json.loads(rows[-1]) if rows else {}
        else:
            t = json.loads(val(f"SELECT value FROM {CORE}.GD_CONSOLE_FACTS WHERE key = 'step_timings'") or "{}")
        steps = sorted(t.get("steps", []), key=lambda x: -x["secs"])
        print(f"run {t.get('run')}: {len(steps)} steps, {sum(x['secs'] for x in steps) // 60} min in total")
        for x in steps:
            print(f"  {x['secs'] // 60:3d}m {x['secs'] % 60:02d}s  {'done' if x['done'] else 'RUNNING'}  {x['step']}{(': ' + x['label']) if x.get('label') else ''}")
        sys.exit(0)
    if cmd == "brief":  # CoS: the only way to brief a specialist (Round C2)
        a = sys.argv[2:]
        pur = a[a.index("--purpose") + 1] if "--purpose" in a else "investigate"
        sys.exit(brief(a[0], pur, "cos") if a else 2)
    if cmd == "accept-brief":  # specialist: first command on every Chief of Staff message
        sys.exit(accept_brief(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else ""))
    if cmd == "code-lock":  # on | off | check: bots never edit this repo during a demo (Round C2)
        sys.exit(code_lock(sys.argv[2] if len(sys.argv) > 2 else "check"))
    if cmd == "fixit-pr":
        k = sys.argv[2] if len(sys.argv) > 2 else ""
        if not re.fullmatch(r"COCD-\d+", k):  # 2026-12-20: `fixit-pr --help` opened PR #18 titled "(--help)"
            print("usage: demo_ops.py fixit-pr COCD-<n>   (opens the one Fix-it PR for that Jira key; changes nothing otherwise)")
            sys.exit(0 if k in ("-h", "--help") else 2)
        sys.exit(fixit_pr(k))
    if cmd == "release":
        sys.exit(release(sys.argv[2]))
    if cmd == "replay":
        sys.exit(replay())
    if cmd == "mlr-definition":
        sys.exit(mlr_definition_cmd())
    if cmd == "goal-proposals":
        sys.exit("goal-proposals is retired (2026-12-23): the Chief of Staff drafts the goal from the transcript itself. "
                 "Run `demo_ops.py personas`, write the draft JSON, then `demo_ops.py propose-goal --channel <id> --owner <role> --key G1 --file <draft.json> [--dry-run]`.")
    if cmd == "personas":
        sys.exit(personas_cmd())
    if cmd in ("propose-goal", "goal-propose"):
        import argparse
        ap = argparse.ArgumentParser(prog="demo_ops.py propose-goal")
        ap.add_argument("--channel", required=True); ap.add_argument("--owner", required=True)
        ap.add_argument("--key", required=True); ap.add_argument("--file", required=True); ap.add_argument("--dry-run", action="store_true")
        a = ap.parse_args(sys.argv[2:])
        sys.exit(propose_goal(a.file, a.channel, a.owner, a.key, a.dry_run))
    if cmd == "goal-spec":
        sys.exit(goal_spec(sys.argv[2], sys.argv[3], sys.argv[4], " ".join(sys.argv[5:]) or None))
    if cmd == "goal-ack":
        sys.exit(goal_ack(*sys.argv[2:7]))
    if cmd == "goals":
        sys.exit(goals_cmd())
    if cmd == "goal-check":
        sys.exit(goal_check())
    if cmd == "run-progress":
        sys.exit(run_progress())
    if cmd in ("claim", "claim-done"):
        sys.exit(claim_cmd(sys.argv[2:], done=cmd == "claim-done"))
    if cmd == "console-agent":
        sys.exit(console_agent())
    if cmd == "console-fact":
        sys.exit(console_fact(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None))
    if cmd == "monitor-setup":
        sys.exit(monitor_setup())
    if cmd == "driver-mix":  # Round C: Trend picks the dims; usage: driver-mix --dims provider_system,subcategory [--category OUTPATIENT] [--top N]
        a = sys.argv[2:]
        opt = lambda k, dflt=None: a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else dflt
        sys.exit(driver_mix(opt("--dims", ""), opt("--category"), int(opt("--top", 12))))
    if cmd == "findings":  # Round C: findings <specialist> [--wait N]
        a = sys.argv[2:]
        if not a:
            raise SystemExit("usage: demo_ops.py findings <gd-trend-analyst|...> [--wait N]")
        sys.exit(findings(a[0], int(a[a.index("--wait") + 1]) if "--wait" in a else 0))
    if cmd == "price-options":  # Round C: Reserving's option file; price-options <file.json> [--commit]
        if len(sys.argv) < 3:
            raise SystemExit("usage: demo_ops.py price-options <file.json> [--commit]")
        sys.exit(price_options(sys.argv[2], "--commit" in sys.argv))
    if cmd == "decision":
        sys.exit(decision(sys.argv[2], " ".join(sys.argv[3:])))
    if cmd == "ack-option":
        if len(sys.argv) < 4:
            print("usage: demo_ops.py ack-option <thread_ts> OPT-n"); sys.exit(2)
        sys.exit(ack_option(sys.argv[2], sys.argv[3]))
    if cmd == "say":
        sys.exit(say(sys.argv[2], sys.argv[3], " ".join(sys.argv[4:])))
    sys.exit(__doc__)
