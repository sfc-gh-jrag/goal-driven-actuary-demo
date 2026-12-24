# Cinematic assets: dark stage background with window shadow, per-app window chrome (transparent content hole), lower-third titles, cards.
import json, base64, html, sys
from playwright.sync_api import sync_playwright
W = "/Users/jrag/Projects/goal-driven-actuary-demo/demo_recording/walkthrough_v4"
N = json.load(open(f"{W}/narration.json"))
ICON = base64.b64encode(open("/Users/jrag/Library/CloudStorage/GoogleDrive-jeevan.rag@snowflake.com/My Drive/5_Best_Practices/Icons/Snowflake_Icon.png", "rb").read()).decode()
X, Y, CW, CH, TB = 192, 150, 1536, 864, 40   # content rect; title bar sits above it
APPS = {"console": ("Goal-Driven Enterprise · Presenter console", "pwkzb2fz6qsoe-apps…snowflake.app", "#29b5e8"),
        "slack": ("Slack", "app.slack.com", "#e01e5a"), "jira": ("Jira", "snowflakecomputing.atlassian.net", "#2684ff"),
        "github": ("GitHub", "github.com/sfc-gh-jrag/goal-driven-actuary-demo", "#8b949e"), "planops": ("Clarity UM · Plan Operations", "fhb4ovyg…snowflakecomputing.app", "#3fb950"),
        "snowflake": ("Snowflake · Business Ontology + semantic view", "app.snowflake.com", "#29b5e8"), "meeting": ("Q1 MA Pricing Review · meeting transcript", "Recorded review", "#2d8cff")}
BG = """html,body{margin:0;width:1920px;height:1080px;overflow:hidden;background:#05070d}
.bg{position:absolute;inset:0;background:radial-gradient(1200px 700px at 18% 12%,rgba(41,181,232,.30),transparent 60%),radial-gradient(900px 600px at 88% 85%,rgba(113,80,255,.26),transparent 60%),
radial-gradient(700px 500px at 70% 10%,rgba(17,86,140,.35),transparent 60%),linear-gradient(160deg,#070b16 0%,#0a1222 50%,#05070d 100%)}
.grain{position:absolute;inset:0;opacity:.07;background-image:repeating-linear-gradient(0deg,#fff 0 1px,transparent 1px 3px)}
.vig{position:absolute;inset:0;box-shadow:inset 0 0 260px 60px rgba(0,0,0,.75)}"""
def stage():
    return f"""<html><head><style>{BG}.sh{{position:absolute;left:{X}px;top:{Y-TB}px;width:{CW}px;height:{CH+TB}px;border-radius:16px;
box-shadow:0 60px 140px rgba(0,0,0,.75),0 0 0 1px rgba(255,255,255,.06),0 0 120px rgba(41,181,232,.18);background:#0b1020}}
.wm{{position:absolute;right:56px;top:40px;display:flex;gap:12px;align-items:center;color:rgba(255,255,255,.55);font:600 20px -apple-system,Helvetica;letter-spacing:.08em}}
.wm img{{height:30px}}</style></head><body><div class="bg"></div><div class="grain"></div><div class="vig"></div><div class="sh"></div>
<div class="wm"><img src="data:image/png;base64,{ICON}">ALWAYS-ON AGENTIC BOTS</div></body></html>"""
def chrome(name, url, col):
    return f"""<html><head><style>html,body{{margin:0;width:1920px;height:1080px;background:transparent}}
.tb{{position:absolute;left:{X}px;top:{Y-TB}px;width:{CW}px;height:{TB}px;background:linear-gradient(#1c2333,#161c29);border-radius:16px 16px 0 0;display:flex;align-items:center;
border-bottom:1px solid rgba(255,255,255,.06);font:500 16px -apple-system,Helvetica;color:#c9d1d9}}
.d{{width:13px;height:13px;border-radius:50%;margin-left:9px}}.u{{margin-left:auto;margin-right:auto;background:#0d1117;padding:5px 18px;border-radius:8px;color:#8b949e;display:flex;gap:10px;align-items:center}}
.dot{{width:9px;height:9px;border-radius:50%;background:{col}}}.n{{position:absolute;left:110px;color:#e6edf3;font-weight:600}}
.fr{{position:absolute;left:{X}px;top:{Y}px;width:{CW}px;height:{CH}px;outline:1px solid rgba(255,255,255,.07)}}</style></head><body>
<div class="tb"><span class="d" style="margin-left:16px;background:#ff5f57"></span><span class="d" style="background:#febc2e"></span><span class="d" style="background:#28c840"></span>
<span class="n">{html.escape(name)}</span><span class="u"><span class="dot"></span>{html.escape(url)}</span></div><div class="fr"></div></body></html>"""
def lower(t, sub, col):
    return f"""<html><head><style>html,body{{margin:0;width:1920px;height:1080px;background:transparent}}
.l{{position:absolute;left:{X-40}px;bottom:28px;padding:16px 30px 16px 26px;border-radius:14px;background:rgba(8,12,22,.78);backdrop-filter:blur(8px);
border:1px solid rgba(255,255,255,.08);border-left:6px solid {col};box-shadow:0 20px 60px rgba(0,0,0,.6);font-family:-apple-system,Helvetica}}
.t{{color:#fff;font:700 34px -apple-system,Helvetica,Arial,sans-serif}}.s{{color:#9fb0c8;font:400 21px -apple-system,Helvetica,Arial,sans-serif;margin-top:4px;letter-spacing:.02em}}</style></head><body>
<div class="l"><div class="t">{html.escape(t)}</div><div class="s">{html.escape(sub)}</div></div></body></html>"""
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={"width": 1920, "height": 1080})
    pg.set_content(stage()); pg.wait_for_timeout(200); pg.screenshot(path=f"{W}/assets/stage.png")
    pg.set_content(stage().replace('<div class="sh"></div>', '').replace('<div class="wm">', '<div class="wm" style="display:none">')); pg.wait_for_timeout(200); pg.screenshot(path=f"{W}/assets/stage_bare.png")
    for k, (n, u, c) in APPS.items():
        pg.set_content(chrome(n, u, c)); pg.screenshot(path=f"{W}/assets/chrome_{k}.png", omit_background=True)
    for c in N:
        app = c["visual"].split(":")[0]; col = APPS.get(app, ("", "", "#29b5e8"))[2]
        pg.set_content(lower(c["title"], c["sub"], col)); pg.screenshot(path=f"{W}/assets/lower_{c['id']}.png", omit_background=True)
    b.close()
print("assets ok")
