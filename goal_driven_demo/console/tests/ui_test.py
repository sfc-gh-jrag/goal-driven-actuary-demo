"""GD Presenter Console browser test (Playwright).

  BASE=http://localhost:8811 python3 ui_test.py                     local server (hcls_demo connection)
  BASE=https://<console-url> SF_TOKEN_FILE=/tmp/pat python3 ui_test.py   deployed app (PAT header)
  ... ui_test.py --live-cmd feed_resend   also press a real step and leave/return mid-flight (changes demo state)

Checks: light default + theme toggle, every pane fits (no page scroll, no clipping or overlap) at 1280x720,
1440x900 and 1920x1080 (full screen), state survives tab switches and reload, pop-out notes two-way sync.
"""
import os, sys, time
from playwright.sync_api import sync_playwright

B = os.environ.get("BASE", "http://localhost:8811").rstrip("/")
T = open(os.environ["SF_TOKEN_FILE"]).read().strip() if os.environ.get("SF_TOKEN_FILE") else None
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evidence")
os.makedirs(OUT, exist_ok=True)
fails = 0


def ck(name, ok, detail=""):
    global fails
    print(("PASS " if ok else "FAIL ") + name + (f"  ({detail})" if detail and not ok else ""), flush=True)
    fails += not ok


FIT_JS = """() => {
  const r = [], vh = innerHeight, vw = innerWidth;
  if (document.scrollingElement.scrollHeight > vh + 1) r.push('page scrolls vertically ' + document.scrollingElement.scrollHeight + '>' + vh);
  if (document.scrollingElement.scrollWidth > vw + 1) r.push('page scrolls horizontally');
  for (const el of document.querySelectorAll('.top, .narr, .goals, .g, .act, .part, .tabs')) {
    if (el.offsetParent === null) continue;
    if (el.scrollWidth > el.clientWidth + 2) r.push('h-clip ' + el.className);
    const b = el.getBoundingClientRect();
    if (b.right > vw + 1 || b.bottom > vh + 1) r.push('offscreen ' + el.className);
  }
  const n = document.querySelector('.narr'); if (n.scrollHeight > n.clientHeight + 2) r.push('narrative clipped');
  const tiles = [...document.querySelectorAll('.g')].map(e => e.getBoundingClientRect());
  for (let i = 0; i < tiles.length; i++) for (let j = i + 1; j < tiles.length; j++) {
    const a = tiles[i], b = tiles[j];
    if (a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1) r.push('tiles overlap');
  }
  const cols = [...document.querySelectorAll('.col')].map(e => e.getBoundingClientRect().height);
  if (Math.min(...cols) < 200) r.push('a column is squeezed: ' + cols.map(Math.round));
  return r;
}"""

with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 1440, "height": 900},
                         extra_http_headers={"Authorization": f'Snowflake Token="{T}"'} if T else {})
    pg = ctx.new_page()
    pg.goto(B + "/")
    pg.wait_for_selector(".g", state="attached", timeout=120000)  # opens on Meeting notes; tiles are mounted but hidden
    ck("one MLR goal tile renders (MLR-only)", pg.locator(".g").count() == 1)
    ck("light mode is the default", pg.evaluate("document.documentElement.dataset.theme") == "light")
    ck("step tracker shows 4 parts", pg.locator(".part").count() == 4)
    ck("opens on the meeting-notes card", pg.locator(".tabs button.on").inner_text().startswith("Meeting") and pg.locator(".mn-l li").count() == 4)
    ck("Hand to Chief of Staff button present", pg.locator("#handoff").count() == 1)
    ck("no clip / video path", pg.locator("video, #clipmodal").count() == 0)
    ck("six controls, gated", pg.locator(".act").count() == 6 and pg.locator(".act:disabled").count() >= 3)

    # fit: normal, small and full-screen sizes, every tab, both themes
    for w, h in [(1440, 900), (1280, 720), (1920, 1080)]:
        pg.set_viewport_size({"width": w, "height": h})
        for theme in ("light", "dark"):
            if pg.evaluate("document.documentElement.dataset.theme") != theme:
                pg.click("#theme")
            for tab in ("meeting", "goals", "options", "monitor", "activity"):
                pg.click(f".tabs button[data-tab={tab}]")
                pg.wait_for_timeout(150)
                bad = pg.evaluate(FIT_JS)
                ck(f"fits {w}x{h} {theme} {tab}", not bad, "; ".join(bad))
            for shot in ("meeting", "goals"):
                pg.click(f".tabs button[data-tab={shot}]")
                pg.screenshot(path=f"{OUT}/console_{w}x{h}_{theme}" + ("_meeting" if shot == "meeting" else "") + ".png")
    pg.set_viewport_size({"width": 1440, "height": 900})
    if pg.evaluate("document.documentElement.dataset.theme") != "light":
        pg.click("#theme")

    # state survives switching panes and a reload
    pg.click(".tabs button[data-tab=activity]")
    pg.fill("#evfilter", "RESET")
    pg.click("#nnext"); pg.click("#nnext")
    idx = pg.inner_text("#npos")
    pg.click(".tabs button[data-tab=options]"); pg.click(".tabs button[data-tab=goals]"); pg.click(".tabs button[data-tab=activity]")
    ck("filter kept across pane switches", pg.input_value("#evfilter") == "RESET")
    ck("activity pane stayed mounted (hidden, not removed)", pg.locator(".pane[data-pane=goals]").count() == 1)
    pg.reload(); pg.wait_for_selector(".g", state="attached")
    ck("tab, filter and narrative position survive reload",
       pg.locator(".tabs button.on").inner_text().startswith("Activity") and pg.input_value("#evfilter") == "RESET" and pg.inner_text("#npos") == idx)
    pg.fill("#evfilter", ""); pg.click("#nfollow"); pg.click(".tabs button[data-tab=goals]")

    # pop-out notes: two-way sync, theme, closes on reload
    with ctx.expect_page() as pop:
        pg.click("#popout")
    nw = pop.value
    nw.wait_for_selector("#title")
    nw.wait_for_function("document.querySelector('#title').textContent !== 'Waiting for the console…'", timeout=10000)
    ck("notes open with the console step", nw.inner_text("#title") == pg.inner_text("#ntitle"))
    pg.click("#nnext"); nw.wait_for_timeout(400)
    ck("notes follow console navigation", nw.inner_text("#title") == pg.inner_text("#ntitle"))
    before = pg.inner_text("#ntitle")
    nw.click("#nxt"); pg.wait_for_timeout(400)
    ck("notes Next moves the console", pg.inner_text("#ntitle") != before and nw.inner_text("#title") == pg.inner_text("#ntitle"))
    nw.click("#golive"); pg.wait_for_timeout(400)
    pg.click("#theme"); nw.wait_for_timeout(400)
    ck("theme syncs to the notes window", nw.evaluate("document.documentElement.dataset.theme") == "dark")
    pg.click("#theme")
    nw.screenshot(path=f"{OUT}/notes_popout.png")
    pg.reload(); pg.wait_for_selector(".g", state="attached"); time.sleep(1)
    ck("notes window closes when the console reloads", nw.is_closed())

    # optional: real in-flight work, leave and come back
    if "--live-cmd" in sys.argv:
        cmd = sys.argv[sys.argv.index("--live-cmd") + 1]
        btn = pg.locator(f".act[data-cmd={cmd}]")
        ck(f"{cmd} is open", btn.is_enabled())
        btn.click()
        pg.wait_for_selector(f".act[data-cmd={cmd}].running", timeout=15000)
        pg.click(".tabs button[data-tab=activity]"); pg.click(".tabs button[data-tab=options]"); pg.wait_for_timeout(2500)
        pg.click(".tabs button[data-tab=goals]")
        ck(f"{cmd} still running/finished after leaving the pane",
           pg.locator(f".act[data-cmd={cmd}].running").count() == 1 or pg.locator(".log .s.DONE").count() >= 1)
        pg.reload(); pg.wait_for_selector(".g", state="attached")
        ck(f"{cmd} state survives a reload (server-side command log)", pg.locator(".log li").count() >= 1)
        pg.wait_for_function("!document.querySelector('.act.running')", timeout=300000)
        pg.screenshot(path=f"{OUT}/after_{cmd}.png")
    br.close()

print("ALL PASS" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
