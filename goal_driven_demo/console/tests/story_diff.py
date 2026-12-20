"""Story-beat text diff: talk track before the MLR-only change vs the shipped story.js (writes evidence/story_beat_diff.md)."""
import os, re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")


def beats(path):
    s, out = open(path).read(), {}
    for m in re.finditer(r'\{ part: "(\w+)", key: "(\w+)",(.*?)\n  \}', s.replace("] },", "]\n  },").replace('" },', '"\n  },'), re.S):
        body = m.group(3)
        for f in ("title", "say", "show", "ask"):
            x = re.search(f + r': "((?:[^"\\]|\\.)*)"', body)
            if x:
                out[f"{m.group(1)}.{m.group(2)}.{f}"] = x.group(1)
        n = re.search(r"notes: \[(.*?)\]", body, re.S)
        if n:
            out[f"{m.group(1)}.{m.group(2)}.notes"] = " | ".join(re.findall(r'"((?:[^"\\]|\\.)*)"', n.group(1)))
    return out


a = beats(os.path.join(ROOT, ".demo_state", "pre_mlr_only", "story.js"))
b = beats(os.path.join(ROOT, "console", "static", "story.js"))
lines = ["# Story-beat text diff: before MLR-only -> shipped console", ""]
for k in b:
    if a.get(k) != b[k]:
        lines += [f"**{k}**", f"- before: {a.get(k, '(none)')}", f"- after:  {b[k]}", ""]
lines.append(f"{sum(1 for l in lines if l.startswith('**'))} fields changed of {len(b)}; {len(b) - len(a)} added.")
open(os.path.join(HERE, "evidence", "story_beat_diff.md"), "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
