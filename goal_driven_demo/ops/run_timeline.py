"""Where does a demo run's time go? One merged timeline since a given time (default: the last reset):
every demo bot conversation (start, last activity, length), every Slack post in the demo channels, and the
laptop agent and watcher log lines. Read-only.

    python3 ops/run_timeline.py [--since <epoch seconds>]
"""
import json, os, re, sys, time, urllib.request
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import demo_ops as d  # noqa: E402

NAMES = {"gd-demo-chief-of-staff": "Chief of Staff", "gd-data-quality-lineage": "Data Quality", "gd-trend-analyst": "Trend",
         "gd-reserving": "Reserving", "gd-finops": "FinOps", "gd-fixit-engineer": "Fix-it"}


def since_default():
    at = (d.load_state("last_reset.json") or {}).get("at")
    return datetime.fromisoformat(at).timestamp() - 180 if at else time.time() - 3 * 3600


def hm(t):
    return time.strftime("%H:%M:%S", time.localtime(t))


def main():
    since = float(sys.argv[sys.argv.index("--since") + 1]) if "--since" in sys.argv else since_default()
    rows = []
    with urllib.request.urlopen(d.SNOWBOTS + "/sessions") as r:
        for s in json.load(r)["sessions"]:
            who = NAMES.get(s.get("personaId"))
            if who and s["createdAt"] / 1000 >= since:
                a, b = s["createdAt"] / 1000, s["lastAt"] / 1000
                rows.append((a, "BOT", who, f"{s['title'][:90]}  [{int(b - a)}s, last {hm(b)}]"))
    for ch, name in d.SLACK_CHANNELS.items():
        for m in d.channel_messages(ch, f"{since:.6f}"):
            rows.append((float(m["ts"]), "SLACK", name, d._plain(m.get("text", ""))[:110]))
            for r in (d.thread_replies(ch, m["ts"]) if m.get("reply_count") else [])[1:]:
                rows.append((float(r["ts"]), "SLACK", name + " (thread)", d._plain(r.get("text", ""))[:110]))
    day = time.strftime("%Y-%m-%d ", time.localtime(since))
    for f, tag in (("console_agent.log", "AGENT"), ("watcher.log", "WATCHER")):
        p = os.path.join(d.STATE, f)
        lines = open(p).read().splitlines() if os.path.exists(p) else []
        last = None
        for line in reversed(lines):  # log lines carry no date: read back from the end, stop at this run's start
            m = re.match(r"(\d\d:\d\d:\d\d) (.*)", line)
            if not m:
                continue
            t = time.mktime(time.strptime(day + m[1], "%Y-%m-%d %H:%M:%S"))
            if t < since or (last is not None and t > last):
                break
            rows.append((t, tag, "", m[2][:110])); last = t
    rows.sort()
    prev = None
    for t, kind, who, text in rows:
        gap = f"+{int(t - prev):>4}s" if prev else "      "
        print(f"{hm(t)} {gap}  {kind:<7} {who:<28} {text}")
        prev = t


if __name__ == "__main__":
    main()
