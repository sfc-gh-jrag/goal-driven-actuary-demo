# Real headless captures of the public GitHub pages for run cast_r1 (PR #56 and its gated PROD release run).
from playwright.sync_api import sync_playwright
R = "https://github.com/sfc-gh-jrag/goal-driven-actuary-demo"
P = {"gh_1": f"{R}/pull/56", "gh_2": f"{R}/actions/runs/51605604997"}
with sync_playwright() as p:
    b = p.chromium.launch()
    c = b.new_context(viewport={"width": 1600, "height": 900}, device_scale_factor=2, color_scheme="dark")
    for k, u in P.items():
        pg = c.new_page(); pg.goto(u, wait_until="networkidle", timeout=60000); pg.wait_for_timeout(1500)
        pg.screenshot(path=f"stills/{k}.png"); print(k, pg.title()[:90]); pg.close()
    b.close()
