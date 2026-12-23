"""Per-bot turn time since the last demo reset, from each GD bot's SnowBots sessions.db (read-only).
Shows where the bots spent the run: turns, total busy time, and the longest turns with their topic.
  python3 console/tests/bot_turn_times.py"""
import json, os, sqlite3
from datetime import datetime

BOTS = {"gd-demo-chief-of-staff": "Chief of Staff", "gd-data-quality-lineage": "Data Quality", "gd-trend-analyst": "Trend",
        "gd-reserving": "Reserving", "gd-finops": "FinOps", "gd-fixit-engineer": "Fix-it"}
HERE = os.path.dirname(os.path.abspath(__file__))
at = json.load(open(os.path.join(HERE, "../../.demo_state/last_reset.json"))).get("at", "")
since = int(datetime.fromisoformat(at.replace("Z", "+00:00")).timestamp() * 1000)
fmt = lambda ms: f"{ms // 60000}m {ms // 1000 % 60:02d}s"
rows, longest = [], []
for bot, name in BOTS.items():
    db = os.path.expanduser(f"~/.snowflake/bots/bots/{bot}/sessions.db")
    if not os.path.exists(db):
        continue
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    ts = c.execute("SELECT t.started_at, COALESCE(t.ended_at, t.started_at), s.title FROM turns t JOIN sessions s ON s.uri = t.session_uri "
                   "WHERE t.started_at > ? ORDER BY 1", (since,)).fetchall()
    busy = sum(e - b for b, e, _ in ts)
    rows.append((name, len(ts), busy))
    longest += [(e - b, name, datetime.fromtimestamp(b / 1000).strftime("%H:%M:%S"), (t or "")[:70]) for b, e, t in ts]
print(f"Bot turns since reset {at[:19]}Z\n\n| Bot | Turns | Busy |\n|---|---|---|")
for n, k, b in sorted(rows, key=lambda r: -r[2]):
    print(f"| {n} | {k} | {fmt(b)} |")
print("\n| Longest turns | Bot | Started | Topic |\n|---|---|---|---|")
for d, n, t, ti in sorted(longest, reverse=True)[:10]:
    print(f"| {fmt(d)} | {n} | {t} | {ti.replace('|', '/')} |")
