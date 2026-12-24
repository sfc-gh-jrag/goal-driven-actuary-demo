# Record animated HTML scenes (dark): meeting transcript (window content 1536x864), framework recap, title and end cards (full frame).
import sys, json, base64, html, subprocess, os, glob, shutil
from playwright.sync_api import sync_playwright
W = "/Users/jrag/Projects/goal-driven-actuary-demo/demo_recording/walkthrough_v4"
N = {x["id"]: x for x in json.load(open(f"{W}/narration.json"))}
ICON = base64.b64encode(open("/Users/jrag/Library/CloudStorage/GoogleDrive-jeevan.rag@snowflake.com/My Drive/5_Best_Practices/Icons/Snowflake_Icon.png", "rb").read()).decode()
STAGE = base64.b64encode(open(f"{W}/assets/stage_bare.png", "rb").read()).decode()
TR = json.load(open("/Users/jrag/Projects/goal-driven-actuary-demo/goal_driven_demo/zoom_pickup/meeting_transcript.json"))
def dur(p): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True).stdout)
F = "font-family:-apple-system,'Helvetica Neue',Helvetica,Arial,sans-serif"

def meeting(D):
    ppl = {}
    for l in TR["lines"]: ppl.setdefault(l["speaker"], len(ppl))
    cols = ["#e8912d", "#29b5e8", "#8a63ff", "#3fb950"]
    tiles = "".join(f'<div class="tile" id="p{i}"><div class="av" style="background:{cols[i % 4]}">{"".join(w[0] for w in s.split(",")[0].split()[:2])}</div>'
                    f'<div class="nm">{html.escape(s)}</div></div>' for s, i in ppl.items())
    lines = json.dumps([{"s": ppl[l["speaker"]], "who": l["speaker"].split(",")[0], "t": l["line"], "g": l.get("traced_to", "")} for l in TR["lines"]])
    step = (D - 1.5) / len(TR["lines"]) * 1000
    return f"""<html><body style="margin:0;width:1536px;height:864px;background:#0e1117;{F};color:#e6edf3;overflow:hidden">
<style>.grid{{position:absolute;left:24px;top:24px;width:860px;display:grid;grid-template-columns:1fr 1fr;gap:16px}}
.tile{{height:250px;background:#1b1f27;border-radius:14px;display:flex;flex-direction:column;align-items:center;justify-content:center;border:3px solid transparent;transition:.3s}}
.tile.on{{border-color:#2d8cff;box-shadow:0 0 30px rgba(45,140,255,.45)}}.av{{width:96px;height:96px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:36px;font-weight:700;color:#fff}}
.nm{{margin-top:14px;font-size:19px;color:#c9d1d9}}.side{{position:absolute;right:24px;top:24px;width:604px;bottom:24px;background:#161b22;border-radius:14px;padding:22px;box-sizing:border-box;overflow:hidden}}
.h{{font-size:15px;letter-spacing:.1em;color:#8b949e;text-transform:uppercase;margin-bottom:14px;display:flex;justify-content:space-between}}.rec{{color:#ff5f57}}
.ln{{opacity:0;transform:translateY(8px);transition:.5s;margin-bottom:12px;font-size:18px;line-height:1.4}}.ln.v{{opacity:1;transform:none}}.ln b{{color:#58a6ff}}
.g{{display:inline-block;margin-top:5px;background:rgba(41,181,232,.15);color:#7fd3f5;border:1px solid rgba(41,181,232,.4);border-radius:999px;padding:2px 10px;font-size:14px}}
.cap{{position:absolute;left:24px;width:860px;top:560px;background:rgba(0,0,0,.55);border-radius:12px;padding:18px 22px;font-size:26px;line-height:1.35;min-height:90px;box-sizing:border-box}}
.bar{{position:absolute;left:24px;width:860px;bottom:24px;height:150px;background:#1b1f27;border-radius:14px;display:flex;align-items:center;justify-content:center;gap:16px;color:#8b949e;font-size:17px}}
.bar span{{background:#262c36;padding:10px 18px;border-radius:10px}}</style>
<div class="grid">{tiles}</div><div class="cap" id="cap"></div><div class="bar"><span>🎙 Mute</span><span>📹 Video</span><span style="color:#ff5f57">● Recording</span><span>Transcript</span></div>
<div class="side"><div class="h"><span>Transcript · {html.escape(TR['meeting_topic'])}</span><span class="rec">● REC</span></div><div id="tl"></div></div>
<script>const L={lines};let i=0;function nx(){{if(i>=L.length)return;const l=L[i];document.querySelectorAll('.tile').forEach(t=>t.classList.remove('on'));
document.getElementById('p'+l.s).classList.add('on');document.getElementById('cap').innerHTML='<b style="color:#58a6ff">'+l.who+':</b> '+l.t;
const d=document.createElement('div');d.className='ln';d.innerHTML='<b>'+l.who+'</b> '+l.t+(l.g?'<br><span class="g">→ '+l.g+'</span>':'');const tl=document.getElementById('tl');tl.appendChild(d);
requestAnimationFrame(()=>d.classList.add('v'));while(tl.scrollHeight>760&&tl.firstChild)tl.removeChild(tl.firstChild);i++;setTimeout(nx,{step:.0f});}}setTimeout(nx,600);</script></body></html>"""

def full(inner, extra=""):
    return f"""<html><body style="margin:0;width:1920px;height:1080px;overflow:hidden;{F};color:#fff;background:url(data:image/png;base64,{STAGE}) center/cover">
<style>@keyframes up{{from{{opacity:0;transform:translateY(24px)}}to{{opacity:1;transform:none}}}}.a{{opacity:0;animation:up 1s ease forwards}}
@keyframes glow{{0%,100%{{filter:drop-shadow(0 0 18px rgba(41,181,232,.5))}}50%{{filter:drop-shadow(0 0 42px rgba(41,181,232,.9))}}}}{extra}</style>{inner}</body></html>"""

def title(cid, kicker):
    t = N[cid]
    return full(f"""<div style="position:absolute;left:160px;top:300px;width:1600px">
<img class="a" src="data:image/png;base64,{ICON}" style="height:110px;animation:up 1s ease forwards,glow 4s ease-in-out 1s infinite">
<div class="a" style="animation-delay:.5s;margin-top:34px;font-size:22px;letter-spacing:.32em;color:#7fd3f5">{kicker}</div>
<div class="a" style="animation-delay:.9s;font-size:96px;font-weight:800;letter-spacing:-.02em;margin-top:14px;background:linear-gradient(90deg,#fff,#9fdcf5);-webkit-background-clip:text;color:transparent">{html.escape(t['title'])}</div>
<div class="a" style="animation-delay:1.5s;font-size:40px;color:#b7c4d8;margin-top:16px">{html.escape(t['sub'])}</div>
<div class="a" style="animation-delay:2.4s;font-size:22px;color:#6f7f99;margin-top:60px">Illustrative synthetic data · $5B Medicare Advantage book</div></div>""")

def framework(D):
    P = [("Goals from leaders", "Drafted by the bot from the transcript, approved by the owner", "#e8912d"),
         ("One governed definition", "Business Ontology + semantic view in Snowflake", "#29b5e8"),
         ("Specialists assemble", "Data first, then cost: the right bots per problem", "#8a63ff"),
         ("Guardrails hold", "85% CMS floor: refused, no matter who asks", "#ff6b6b"),
         ("People approve", "Slack · Jira · GitHub · UM app: in their own tools", "#3fb950")]
    gap = (D - 3) / len(P)
    cards = "".join(f"""<div class="a" style="animation-delay:{1 + i * gap:.2f}s;background:rgba(14,20,34,.82);border:1px solid rgba(255,255,255,.09);border-top:5px solid {c};
border-radius:18px;padding:30px 26px;box-shadow:0 30px 80px rgba(0,0,0,.5)"><div style="font-size:54px;font-weight:800;color:{c}">{i + 1}</div>
<div style="font-size:31px;font-weight:700;margin-top:10px">{t}</div><div style="font-size:21px;color:#a9b6ca;margin-top:12px;line-height:1.4">{s}</div></div>""" for i, (t, s, c) in enumerate(P))
    return full(f"""<div style="position:absolute;left:120px;right:120px;top:150px"><div class="a" style="font-size:22px;letter-spacing:.3em;color:#7fd3f5">THE GOAL-DRIVEN FRAMEWORK</div>
<div class="a" style="animation-delay:.3s;font-size:68px;font-weight:800;margin-top:12px">How the goal stays intact</div>
<div style="display:grid;grid-template-columns:repeat(5,1fr);gap:22px;margin-top:70px">{cards}</div>
<div class="a" style="animation-delay:{D - 2.5:.2f}s;margin-top:60px;font-size:30px;color:#cfe8f5;text-align:center">One goal. Always on. Every decision with the person accountable.</div></div>""")

def end(D):
    E = json.load(open(f"{W}/endcard.json"))
    S = [(E["e1"], E["e1s"]),
         (E["e2"], E["e2s"]),
         ("0", "Actions taken without the accountable owner")]
    rows = "".join(f"""<div class="a" style="animation-delay:{1.2 + i * 1.4:.1f}s;display:flex;gap:40px;align-items:baseline;margin-top:30px"><div style="font-size:62px;font-weight:800;color:#29b5e8;min-width:520px">{a}</div>
<div style="font-size:30px;color:#c3cfe0">{b}</div></div>""" for i, (a, b) in enumerate(S))
    return full(f"""<div style="position:absolute;left:160px;top:180px;width:1600px"><img class="a" src="data:image/png;base64,{ICON}" style="height:90px;animation:up 1s ease forwards,glow 4s ease-in-out 1s infinite">
<div class="a" style="animation-delay:.4s;font-size:84px;font-weight:800;margin-top:26px">{html.escape(N['v16']['title'])}</div>{rows}
<div class="a" style="animation-delay:{D - 3:.1f}s;margin-top:70px;font-size:34px;color:#7fd3f5;letter-spacing:.06em">Snowflake's always-on agentic bots</div></div>""")

def rec(name, htm, D, vp):
    tmp = f"{W}/scenes/tmp_{name}"; shutil.rmtree(tmp, ignore_errors=True)
    with sync_playwright() as p:
        b = p.chromium.launch(); c = b.new_context(viewport=vp, record_video_dir=tmp, record_video_size=vp)
        pg = c.new_page(); pg.set_content(htm); pg.wait_for_timeout(int(D * 1000) + 600); c.close(); b.close()
    v = glob.glob(f"{tmp}/*.webm")[0]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", v, "-r", "30", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-an", f"{W}/scenes/{name}.mp4"], check=True)
    shutil.rmtree(tmp); print(name, round(dur(f"{W}/scenes/{name}.mp4"), 1), flush=True)

os.makedirs(f"{W}/scenes", exist_ok=True)
A = lambda i: dur(f"{W}/audio/{i}.wav") + 1.2
ONLY = sys.argv[1:] or ["v00", "v15", "v16"]
if "v00" in ONLY: rec("v00", title("v00", "A GOAL-DRIVEN HEALTH PLAN"), A("v00"), {"width": 1920, "height": 1080})
if "v15" in ONLY: rec("v15", framework(A("v15")), A("v15"), {"width": 1920, "height": 1080})
if "v16" in ONLY: rec("v16", end(A("v16")), A("v16"), {"width": 1920, "height": 1080})
