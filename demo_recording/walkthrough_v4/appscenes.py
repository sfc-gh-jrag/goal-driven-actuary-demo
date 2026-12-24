# Dark, app-faithful animated scenes (1536x864) built from the run's real records in collected.json: Slack, Jira, GitHub, Snowsight.
import json, re, html, subprocess, glob, shutil, os, sys
from playwright.sync_api import sync_playwright
W = "/Users/jrag/Projects/goal-driven-actuary-demo/demo_recording/walkthrough_v2"
C = json.load(open(f"{W}/collected.json")); S = C["slack"]
def dur(p): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True).stdout)
A = lambda i: dur(f"{W}/audio/{i}.wav") + 1.2
F = "font-family:Lato,-apple-system,'Helvetica Neue',Helvetica,Arial,sans-serif"

def md(t, who="Chief Actuary"):
    t = html.escape(html.unescape(t or ""))
    t = re.sub(r"&lt;(https?://[^|&]+)\|([^&]+)&gt;", r'<a>\2</a>', t)
    t = re.sub(r"&lt;@U\w+&gt;", f'<span class="at">@{who}</span>', t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t); t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?!\w)", r"<b>\1</b>", t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    return t.replace("\n", "<br>")

def is_person(x):
    t = (x.get("text") or "").strip().lower()
    return len(t.split()) <= 3 and t.startswith(("approve", "adjust", "reject"))

def slack(chan, threads, human, D, clip=520):
    items = []
    for m, nrep in threads:
        items.append((m, False)); items += [(r, True) for r in m["replies"][:nrep]]
    def one(x, rep):
        p = is_person(x); name, col, tag = (human, "#e8912d", "") if p else ("Chief of Staff Bot", "#1d9bd1", '<span class="app">APP</span>')
        t = x.get("text") or ""; t = t if len(t) <= clip else t[:clip].rsplit(" ", 1)[0] + " …"
        return f'<div class="m{" r" if rep else ""}"><div class="av" style="background:{col}">{name[0]}</div><div class="c"><div class="w">{name}{tag}<span class="tm">today</span></div><div class="x">{md(t, human)}</div></div></div>'
    body = "".join(one(x, r) for x, r in items)
    chans = ["demo-gd-chief-of-staff", "demo-gd-chief-actuary", "demo-gd-data-steward", "demo-gd-code-owner"]
    side = "".join(f'<div class="ch{" on" if c == chan else ""}"># {c}</div>' for c in chans)
    step = max(700, (D * 1000 - 2500) / max(1, len(items)))
    return f"""<html><body style="margin:0;width:1536px;height:864px;background:#1a1d21;{F};color:#d1d2d3;overflow:hidden">
<style>.sb{{position:absolute;left:0;top:0;bottom:0;width:260px;background:#19171d;border-right:1px solid #2c2d30;padding-top:14px}}.ws{{color:#fff;font-weight:800;font-size:19px;padding:6px 18px 16px}}
.ch{{padding:6px 18px;font-size:16px;color:#9a9b9e}}.ch.on{{background:#1164a3;color:#fff}}.hd{{position:absolute;left:260px;right:0;top:0;height:54px;border-bottom:1px solid #2c2d30;display:flex;align-items:center;padding:0 22px;font-weight:800;color:#fff;font-size:19px}}
.fd{{position:absolute;left:260px;right:0;top:54px;bottom:0;padding:18px 26px;overflow:hidden}}.m{{display:flex;gap:12px;margin-bottom:16px;opacity:0;transform:translateY(10px);transition:.6s}}.m.v{{opacity:1;transform:none}}
.r{{margin-left:52px;padding-left:14px;border-left:3px solid #35373b}}.av{{width:38px;height:38px;border-radius:8px;flex:none;color:#fff;font-weight:800;display:flex;align-items:center;justify-content:center}}
.w{{font-weight:800;color:#fff;font-size:16px}}.app{{background:#35373b;color:#ababad;font-size:11px;padding:1px 4px;border-radius:3px;margin-left:6px}}.tm{{color:#7b7c7e;font-weight:400;font-size:12px;margin-left:8px}}
.x{{font-size:16px;line-height:1.48;margin-top:2px}}.x b{{color:#fff}}a{{color:#1d9bd1}}.at{{background:rgba(29,155,209,.18);color:#1d9bd1;padding:0 3px;border-radius:3px}}code{{background:#222529;border:1px solid #35373b;padding:0 4px;border-radius:3px;color:#e8912d}}</style>
<div class="sb"><div class="ws">Snowflake ▾</div>{side}</div><div class="hd"># {chan}</div><div class="fd" id="fd">{body}</div>
<script>const ms=[...document.querySelectorAll('.m')];let i=0;function nx(){{if(i>=ms.length)return;ms[i].classList.add('v');const fd=document.getElementById('fd');
const over=ms[i].offsetTop+ms[i].offsetHeight-fd.clientHeight+20;if(over>0)fd.scrollTo({{top:over,behavior:'smooth'}});i++;setTimeout(nx,{step:.0f});}}setTimeout(nx,500);</script></body></html>"""

def jira(D):
    j = C["jira"][0]; f = j["fields"]
    return f"""<html><body style="margin:0;width:1536px;height:864px;background:#1d2125;{F};color:#b6c2cf;overflow:hidden">
<style>.top{{height:56px;background:#161a1d;border-bottom:1px solid #2c333a;display:flex;align-items:center;padding:0 22px;gap:16px;color:#9fadbc;font-size:15px}}.lg{{color:#579dff;font-weight:800;font-size:19px}}
.bc{{padding:20px 36px 0;font-size:14px;color:#8c9bab}}.t{{padding:10px 36px;font-size:30px;font-weight:600;color:#dee4ea;max-width:980px}}.a{{opacity:0;animation:u .8s ease forwards}}
@keyframes u{{from{{opacity:0;transform:translateY(12px)}}to{{opacity:1;transform:none}}}}.l{{position:absolute;left:36px;top:210px;width:960px}}.r{{position:absolute;right:36px;top:150px;width:420px;border:1px solid #2c333a;border-radius:8px;padding:18px}}
.k{{font-size:13px;color:#8c9bab;margin-top:14px}}.v{{font-size:16px;color:#dee4ea;margin-top:4px}}.st{{display:inline-block;background:#1c2b41;color:#85b8ff;font-weight:700;padding:4px 10px;border-radius:4px;font-size:14px}}
.h{{font-weight:700;color:#dee4ea;font-size:17px;margin:18px 0 8px}}.p{{font-size:16px;line-height:1.55}}.lab{{background:#2c333a;padding:2px 8px;border-radius:4px;margin-right:6px;font-size:14px}}</style>
<div class="top"><span class="lg">◆ Jira</span><span>Your work</span><span>Projects</span><span>Filters</span><span>Dashboards</span></div>
<div class="bc">Projects / COCD / Goal_Driven_Healthcare_Demo (COCD-8) / <b style="color:#579dff">{j['key']}</b></div>
<div class="t a">{html.escape(f['summary'])}</div>
<div class="l"><div class="h a" style="animation-delay:.8s">Description</div><div class="p a" style="animation-delay:1.2s">Goal alert: rolling MA MLR moved from 86.83% to 88.43% (out of the 86-87% band).
Data Quality &amp; Lineage traced the jump to batch <code>B-DUP-0917</code>: 1,842 claim lines ($178,005) that repeat the clean original <code>B-LKS-0917</code> from Lakeside Health.</div>
<div class="h a" style="animation-delay:{D*.35:.1f}s">Evidence</div><div class="p a" style="animation-delay:{D*.4:.1f}s">• Same claim ids, service dates and amounts as B-LKS-0917<br>• Loaded through intake, which has no duplicate guard<br>• No change in medical cost: the breach is a data problem</div>
<div class="h a" style="animation-delay:{D*.6:.1f}s">Proposed remediation</div><div class="p a" style="animation-delay:{D*.65:.1f}s">Quarantine only the repeated lines (reversible), rerun the close, then a code fix so a resent file cannot load twice. Needs the Claims Data Steward's approval.</div></div>
<div class="r a" style="animation-delay:.5s"><span class="st">{html.escape(f['status']['name']).upper()}</span><div class="k">Type</div><div class="v">{html.escape(f['issuetype']['name'])}</div>
<div class="k">Reporter</div><div class="v">Data Quality &amp; Lineage Bot</div><div class="k">Parent</div><div class="v">COCD-8 Goal_Driven_Healthcare_Demo</div>
<div class="k">Labels</div><div class="v">{''.join(f'<span class="lab">{l}</span>' for l in f.get('labels', []))}</div><div class="k">Linked</div><div class="v">Goal G1 · MA MLR 86-87%</div></div></body></html>"""

def github(D):
    pr = next((p for p in C["prs"] if p["state"] == "MERGED"), C["prs"][0])
    body = md(pr["body"][:700])
    runs = [r for r in C["runs"] if r["conclusion"] == "success"][:3]
    checks = "".join(f'<div class="ck a" style="animation-delay:{D*.45 + i*.8:.1f}s"><span class="ok">✓</span>{html.escape(r["name"])}<span class="sm">Successful</span></div>' for i, r in enumerate(runs))
    return f"""<html><body style="margin:0;width:1536px;height:864px;background:#0d1117;{F};color:#e6edf3;overflow:hidden">
<style>.top{{height:60px;background:#010409;border-bottom:1px solid #30363d;display:flex;align-items:center;padding:0 24px;gap:14px;font-size:16px;color:#e6edf3}}.a{{opacity:0;animation:u .8s ease forwards}}
@keyframes u{{from{{opacity:0;transform:translateY(12px)}}to{{opacity:1;transform:none}}}}.t{{padding:22px 32px 6px;font-size:30px}}.n{{color:#7d8590}}.mg{{display:inline-block;background:#8957e5;color:#fff;border-radius:999px;padding:5px 14px;font-weight:600;font-size:15px;margin:0 10px 0 32px}}
.sub{{color:#7d8590;font-size:15px}}.tabs{{margin:18px 32px 0;border-bottom:1px solid #30363d;display:flex;gap:26px;font-size:15px;color:#7d8590;padding-bottom:10px}}.tabs b{{color:#e6edf3;border-bottom:2px solid #f78166;padding-bottom:9px}}
.bd{{position:absolute;left:32px;top:230px;width:930px;border:1px solid #30363d;border-radius:8px}}.bh{{background:#161b22;padding:10px 16px;border-bottom:1px solid #30363d;font-size:14px;color:#7d8590}}.bb{{padding:16px;font-size:15px;line-height:1.55}}
code{{background:#343941;padding:1px 5px;border-radius:5px}}.side{{position:absolute;right:32px;top:230px;width:470px}}.box{{border:1px solid #30363d;border-radius:8px;padding:14px 16px;margin-bottom:14px}}
.ck{{font-size:15px;padding:7px 0;display:flex;gap:10px;align-items:center}}.ok{{color:#3fb950;font-weight:800}}.sm{{margin-left:auto;color:#7d8590;font-size:13px}}.k{{color:#7d8590;font-size:13px;margin-bottom:6px}}</style>
<div class="top"><b>⬤ GitHub</b><span style="color:#7d8590">sfc-gh-jrag / goal-driven-actuary-demo</span></div>
<div class="t a">{html.escape(pr['title'])} <span class="n">#{pr['number']}</span></div>
<div class="a" style="animation-delay:.4s"><span class="mg">⇋ Merged</span><span class="sub">github-actions merged into <code>main</code> from <code>{html.escape(pr['headRefName'])}</code> · opened by GD_Fixit_Engineer</span></div>
<div class="tabs"><b>Conversation</b><span>Commits</span><span>Checks {len(runs)}</span><span>Files changed</span></div>
<div class="bd a" style="animation-delay:.9s"><div class="bh">github-actions commented</div><div class="bb">{body}</div></div>
<div class="side"><div class="box a" style="animation-delay:{D*.3:.1f}s"><div class="k">Reviewers</div><div class="ck"><span class="ok">✓</span>Code owner approved these changes</div></div>
<div class="box"><div class="k">Checks</div>{checks}</div><div class="box a" style="animation-delay:{D*.75:.1f}s"><div class="k">Deployments</div><div class="ck"><span class="ok">✓</span>PROD · gated release · duplicate guard live</div></div></div></body></html>"""

def snowsight(D):
    d = C["mlr_def"]
    return f"""<html><body style="margin:0;width:1536px;height:864px;background:#0f1419;{F};color:#e1e6ec;overflow:hidden">
<style>.nav{{position:absolute;left:0;top:0;bottom:0;width:220px;background:#0a0e12;border-right:1px solid #232a33;padding:18px 0}}.nv{{padding:9px 20px;color:#9aa6b3;font-size:15px}}.nv.on{{background:#13324a;color:#5bc4f0;border-left:3px solid #29b5e8}}
.a{{opacity:0;animation:u .8s ease forwards}}@keyframes u{{from{{opacity:0;transform:translateY(12px)}}to{{opacity:1;transform:none}}}}.mn{{position:absolute;left:250px;right:30px;top:24px}}
.bc{{color:#7f8b98;font-size:14px}}.t{{font-size:30px;font-weight:700;margin-top:8px;display:flex;gap:14px;align-items:center}}.pill{{background:rgba(63,185,80,.18);color:#56d364;font-size:13px;padding:3px 10px;border-radius:999px}}
.g{{display:grid;grid-template-columns:1.25fr .75fr;gap:20px;margin-top:20px}}.card{{background:#151b22;border:1px solid #232a33;border-radius:10px;padding:18px 20px}}.k{{color:#7f8b98;font-size:13px;text-transform:uppercase;letter-spacing:.06em;margin-top:12px}}
.v{{font-size:16px;line-height:1.5;margin-top:4px}}code{{background:#0b1016;border:1px solid #232a33;padding:2px 6px;border-radius:5px;color:#7fd3f5;font-size:14px}}.big{{font-size:64px;font-weight:800;color:#29b5e8}}
.edge{{display:flex;gap:10px;flex-wrap:wrap;margin-top:8px}}.e{{background:#1b2430;border:1px solid #2b3644;border-radius:6px;padding:5px 10px;font-size:14px}}</style>
<div class="nav"><div style="padding:0 20px 18px;font-weight:800;color:#29b5e8">❄ Snowsight</div><div class="nv">Projects</div><div class="nv">Data</div><div class="nv on">Business Ontology</div><div class="nv">Semantic views</div><div class="nv">Monitoring</div></div>
<div class="mn"><div class="bc">Business Ontology / {html.escape(d['domain'])} / Metrics</div><div class="t a">{html.escape(d['term'])}<span class="pill">ACTIVE</span></div>
<div class="g"><div class="card a" style="animation-delay:.6s"><div class="k" style="margin-top:0">Definition</div><div class="v">{html.escape(d['description'])}</div>
<div class="k">Formula</div><div class="v"><code>{html.escape(d['formula'])}</code></div><div class="k">Relationships</div><div class="edge"><span class="e">Premium → DERIVES</span><span class="e">RELATED_TO → Simple MLR</span><span class="e">Domain: {html.escape(d['domain'])}</span></div></div>
<div><div class="card a" style="animation-delay:{D*.35:.1f}s"><div class="k" style="margin-top:0">Bound to semantic view</div><div class="v"><code>{d['semantic_view']}</code></div><div class="k">Metric</div><div class="v"><code>{d['metric']}</code></div></div>
<div class="card a" style="animation-delay:{D*.55:.1f}s;margin-top:20px"><div class="k" style="margin-top:0">Live value · close {d['close_month']}</div><div class="big">{d['mlr_pct']:.2f}%</div><div class="v" style="color:#9aa6b3">Read by every bot, goal check and decision</div></div></div></div></div></body></html>"""

def rec(name, htm, D):
    tmp = f"{W}/scenes/tmp_{name}"; shutil.rmtree(tmp, ignore_errors=True); vp = {"width": 1536, "height": 864}
    with sync_playwright() as p:
        b = p.chromium.launch(); c = b.new_context(viewport=vp, record_video_dir=tmp, record_video_size=vp)
        pg = c.new_page(); pg.set_content(htm); pg.wait_for_timeout(int(D * 1000) + 600); c.close(); b.close()
    v = glob.glob(f"{tmp}/*.webm")[0]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", v, "-r", "30", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-an", f"{W}/scenes/{name}.mp4"], check=True)
    shutil.rmtree(tmp); print(name, round(dur(f"{W}/scenes/{name}.mp4"), 1), flush=True)

find = lambda ch, s: next(m for m in S[ch] if s in (m.get("text") or ""))
rec("v03", snowsight(A("v03")), A("v03"))
rec("v04", slack("demo-gd-chief-actuary", [(find("chief_actuary", "[Goal proposal]"), 2)], "Chief Actuary", A("v04"), clip=700), A("v04"))
rec("v08", jira(A("v08")), A("v08"))
rec("v09", slack("demo-gd-data-steward", [(S["data_steward"][0], 3)], "Claims Data Steward", A("v09"), clip=640), A("v09"))
rec("v10", github(A("v10")), A("v10"))
rec("v12", slack("demo-gd-chief-actuary", [(find("chief_actuary", "[Decision]"), 3)], "Chief Actuary", A("v12"), clip=560), A("v12"))
rec("v14s", slack("demo-gd-chief-of-staff", [(find("chief_of_staff", "tracking whether"), 0), (find("chief_of_staff", "Draft for next month"), 0)], "Chief Actuary", A("v14") * .5, clip=700), A("v14") * .5)
