#!/usr/bin/env python3
"""Goal-Driven Actuary demo v1.1: reset to Day 0, verify, and preflight.

  demo_ops.py reset [--yes]   dry run unless --yes; ends with verify
  demo_ops.py verify          PASS/FAIL table (exit 1 on any FAIL)
  demo_ops.py preflight       readiness checks before presenting

Scope guards (hard-coded on purpose):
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
DAY0 = {"clock": "2027-01-05", "mlr": 86.81}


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


def step(title):
    print(f"\n== {title}", flush=True)


# ---------- reset ----------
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

    def sim():
        step("1. Simulation (GD_SIM_RESET)")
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
        step("7. v1.2 intake (INTAKE.CLAIMS_INBOX, DCM PROD)")
        n = int(val("SELECT COUNT(*) FROM GOAL_DRIVEN_DEMO.INTAKE.CLAIMS_INBOX"))
        print(f"   INTAKE.CLAIMS_INBOX rows: {n}")
        if execute and n:
            sq("DELETE FROM GOAL_DRIVEN_DEMO.INTAKE.CLAIMS_INBOX")
        d = sq("SHOW DEPLOYMENTS IN DCM PROJECT GOAL_DRIVEN_DEMO.CICD.GD_INTAKE")
        print(f"   DCM PROD deployments: {[x.get('alias') or x['name'] for x in d]} "
              "(not rolled back automatically: redeploy v0-baseline by hand if a demo deployed the fix)")

    def watcher():
        step("8. Approvals watcher state")
        print("   mark every existing #demo-gd-approvals message as seen")
        if execute:
            save_state("watcher.json", {"seen_after": f"{time.time():.6f}", "handled": []})

    for name, fn in [("sim", sim), ("ops", ops), ("slack", slack_clear), ("jira", jira_clean),
                     ("tasks", task_clean), ("drive", drive_clean), ("v1.2", v12), ("watcher", watcher)]:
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
        ok = (fp.startswith("on_track|on_track|on_track|on_track|on_track#") and str(r["CLK"]) == DAY0["clock"]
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
        d = sq("SHOW DEPLOYMENTS IN DCM PROJECT GOAL_DRIVEN_DEMO.CICD.GD_INTAKE")
        last = max(d, key=lambda x: x["created_on"]) if d else {}
        return last.get("alias") == "v0-baseline", f"latest PROD deployment {last.get('alias') or last.get('name')}"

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

    for n, f in [("Connection hcls_demo", c_conn), ("Warehouse GOAL_DRIVEN_DEMO_WH", c_wh),
                 ("Plan Ops app /healthz", c_app), ("Plan Ops MCP tools", c_mcp), ("Mirror lag", c_lag),
                 ("SnowBots gd-* bots", c_bots), ("CoS fingerprint heartbeat", c_heartbeat),
                 ("Approvals watcher", c_watch), ("Slack auth", c_slack), ("Jira auth", c_jira)]:
        chk(n, f)
    rc = table(rows)
    print("\nDay-0 data:")
    return verify() or rc


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "reset"
    if cmd == "reset":
        sys.exit(reset("--yes" in sys.argv))
    if cmd == "verify":
        sys.exit(verify())
    if cmd == "preflight":
        sys.exit(preflight())
    sys.exit(__doc__)
