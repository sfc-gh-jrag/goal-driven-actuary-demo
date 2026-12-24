"""Duplicate specialist briefs and Chief of Staff turns after the story closed, since the last reset (read-only).
(2026-12-24, Group B) A duplicate = a second brief from the CoS to the same specialist for the same breach (Part 1 = after
the resend, Part 2 = after the Feb close) within DUP_S of the first: parallel wake paths briefed 6-40 s apart. A later
follow-up (Data Quality's remediate after the approval) is minutes later and is not counted.
Story closed = the end of the CoS's epilogue task turn (the first task conversation after the simulated closes).
  python3 console/tests/dup_briefs.py     exit 1 when either count is non-zero"""
import json, os, sqlite3, sys, time
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../ops"))
import demo_ops as d  # noqa: E402

DUP_S = int(os.environ.get("GD_DUP_S", 180))
SPEC = ("gd-data-quality-lineage", "gd-trend-analyst", "gd-reserving", "gd-finops", "gd-fixit-engineer")
at = (d.load_state("last_reset.json") or {}).get("at", "")
since = int(datetime.fromisoformat(at.replace("Z", "+00:00")).timestamp() * 1000)
age = {r["EVENT_TYPE"]: r["A"] for r in d.sq(f"SELECT event_type, DATEDIFF(second, MAX(event_ts), CURRENT_TIMESTAMP()::TIMESTAMP_NTZ) a "
                                              f"FROM {d.CORE}.GD_SIM_EVENTS GROUP BY 1")}
ev_ms = {k: (time.time() - v) * 1000 for k, v in age.items() if v is not None}
db = lambda b: sqlite3.connect(f"file:{os.path.expanduser(f'~/.snowflake/bots/bots/{b}/sessions.db')}?mode=ro", uri=True)
part = lambda ms: "part2" if ms >= ev_ms.get("FEB_CLOSE", 1e18) else ("part1" if ms >= ev_ms.get("FEED_RESEND", 1e18) else "pre")
fmt = lambda ms: datetime.fromtimestamp(ms / 1000).strftime("%H:%M:%S")
dups = []
for b in SPEC:
    ss = db(b).execute("SELECT created_at, title FROM sessions WHERE created_at > ? AND peer_source_bot_id = ? ORDER BY 1",
                       (since, d.GOAL_BOT)).fetchall()
    for (a, ta), (c, tc) in zip(ss, ss[1:]):
        if part(a) == part(c) and c - a <= DUP_S * 1000:
            dups.append((b, part(c), fmt(a), fmt(c), (c - a) // 1000, ta, tc))
cos = db(d.GOAL_BOT)
ff = ev_ms.get("FAST_FORWARD")
close = None
if ff:
    epi = cos.execute("SELECT uri FROM sessions WHERE created_at > ? AND source LIKE '%task%' ORDER BY created_at LIMIT 1", (ff,)).fetchone()
    if epi:
        close = cos.execute("SELECT MAX(COALESCE(ended_at, started_at)) FROM turns WHERE session_uri = ?", epi).fetchone()[0]
after = cos.execute("SELECT t.started_at, s.title FROM turns t JOIN sessions s ON s.uri = t.session_uri WHERE t.started_at > ? ORDER BY 1",
                    (close,)).fetchall() if close else []
print(f"Duplicate briefs (same specialist, same breach, <= {DUP_S}s apart): {len(dups)}")
for x in dups:
    print(f"  {x[0]} {x[1]}: {x[2]} and {x[3]} ({x[4]}s): {x[5][:50]!r} / {x[6][:50]!r}")
print(f"Story closed: {fmt(close) if close else 'not reached'}; CoS turns after it: {len(after)}")
for s, t in after:
    print(f"  {fmt(s)} {(t or '')[:70]}")
cl = os.path.dirname(d._claim_path("x", "y"))
log = [json.loads(x) for x in open(os.path.join(cl, "log.jsonl"))] if cl and os.path.exists(os.path.join(cl, "log.jsonl")) else []
print(f"Claims this run: {sum(x['claimed'] for x in log)} won, {sum(not x['claimed'] for x in log)} refused (a refused claim = a duplicate prevented)")
for x in log:
    if not x["claimed"]:
        print(f"  refused {x['scope']} {x['key']} at {datetime.fromtimestamp(x['t']):%H:%M:%S}")
sys.exit(1 if dups or after else 0)
