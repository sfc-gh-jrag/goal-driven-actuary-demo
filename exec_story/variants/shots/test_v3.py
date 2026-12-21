import pathlib, time
from playwright.sync_api import sync_playwright
V = pathlib.Path(__file__).resolve().parent.parent
URL = (V / "v3_executive_briefing.html").as_uri()
SH = V / "shots"

def gate(p):
    return p.locator(".panel.on .gate:visible")

def wait_gate(p, text=None):
    g = gate(p); g.wait_for(timeout=15000)
    if text: assert text in g.inner_text(), (text, g.inner_text())
    return g

def run(w, h):
    errs = []
    with sync_playwright() as pw:
        b = pw.chromium.launch(); p = b.new_page(viewport={"width": w, "height": h})
        p.on("pageerror", lambda e: errs.append(str(e)))
        p.goto(URL); p.wait_for_timeout(300)
        p.locator("#trn li").nth(3).click(); p.wait_for_timeout(600)
        assert "now" in p.locator("#trn li").nth(3).get_attribute("class")
        p.screenshot(path=str(SH / f"v3_{w}_1_meeting.png"))
        t0 = time.time(); wait_gate(p, "goal-driven").click()
        assert p.locator("#sec-goal").is_visible() and time.time() - t0 < 1
        wait_gate(p, "Chief Actuary approves").click()
        assert "Approved" in p.text_content("#goal-stamp")
        p.screenshot(path=str(SH / f"v3_{w}_2_goal.png"))
        wait_gate(p, "go to work").click()
        wait_gate(p, "vendor").click()
        wait_gate(p, "Vendor resends").click()
        assert p.inner_text("#k-mlr") == "88.4%"
        wait_gate(p, "Data Steward").click(); assert p.inner_text("#k-mlr") == "86.8%"
        wait_gate(p, "Code owner").click()
        wait_gate(p, "February")
        p.screenshot(path=str(SH / f"v3_{w}_3_surprise1.png"))
        n_before = p.locator(".ent:not(.pending)").count()
        # back and forward: progress kept
        p.click(".panel.on .btn:has-text('Back')"); p.click(".panel.on .btn:has-text('Back')")
        assert p.locator("#sec-goal").is_visible() and "Approved" in p.text_content("#goal-stamp")
        p.locator("#nav button").nth(3).click()
        assert "February" in wait_gate(p).inner_text()
        assert p.locator(".ent:not(.pending)").count() == n_before
        wait_gate(p, "February").click(); wait_gate(p, "Run the February").click(); assert p.inner_text("#k-mlr") == "88.7%"
        wait_gate(p, "site-of-care").click()
        assert p.locator("#options").is_visible()
        wait_gate(p, "UM Director").click()
        wait_gate(p, "what changed").click() if False else wait_gate(p, "See what changed")
        assert p.inner_text("#k-mlr") == "87.0%" and p.inner_text("#k-appr") == "5"
        p.screenshot(path=str(SH / f"v3_{w}_4_surprise2.png"))
        wait_gate(p, "See what changed").click()
        p.screenshot(path=str(SH / f"v3_{w}_5_close.png"))
        p.click("#theme"); assert p.evaluate("document.documentElement.dataset.theme") == "dark"
        p.screenshot(path=str(SH / f"v3_{w}_6_close_dark.png"))
        p.locator("#nav button").nth(4).click(); p.wait_for_timeout(400)
        p.screenshot(path=str(SH / f"v3_{w}_7_surprise2_dark.png"))
        p.locator("#nav button").nth(0).click(); p.wait_for_timeout(300)
        p.screenshot(path=str(SH / f"v3_{w}_8_meeting_dark.png"))
        # no horizontal overflow
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
        b.close()
    assert not errs, errs
    print(w, h, "PASS")

for w, h in [(1440, 900), (1280, 720)]:
    run(w, h)
