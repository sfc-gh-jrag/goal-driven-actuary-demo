import os, sys
from playwright.sync_api import sync_playwright
B=os.environ["BASE"]; T=open(os.environ["SF_TOKEN_FILE"]).read().strip()
out=os.path.dirname(os.path.abspath(__file__)); f=0
def ck(n,ok):
    global f; print(("PASS " if ok else "FAIL ")+n); f+= (not ok)
with sync_playwright() as p:
    b=p.chromium.launch(); c=b.new_context(viewport={"width":1440,"height":900}, extra_http_headers={"Authorization":f'Snowflake Token="{T}"'})
    pg=c.new_page(); pg.goto(B+"/"); pg.wait_for_selector("text=Site-of-care steering")
    ck("queue shows Chief Actuary recommendation", pg.locator("text=endorsed by").count()==1)
    ck("signed-in user shown", pg.locator("#me").inner_text()!="…")
    pg.screenshot(path=f"{out}/ui_queue_light.png", full_page=True)
    pg.click("#theme"); pg.click("text=Provider contracts"); pg.reload(); pg.wait_for_selector("text=C-LKS-OP-2025")
    ck("theme and tab persist across reload", pg.evaluate("document.documentElement.dataset.theme")=="dark")
    pg.click("text=Work queue"); pg.wait_for_selector("text=Site-of-care steering"); pg.screenshot(path=f"{out}/ui_queue_dark.png", full_page=True)
    pg.click("#theme")
    pg.fill("input[id^=note-]","Accept - start 1/1")
    ck("Accept needs the attestation", pg.locator("button[data-d=ACCEPTED]").is_disabled())
    pg.check("input[id^=att-]"); pg.click("button:has-text('Accept')")
    pg.wait_for_selector("text=No recommendations waiting for you.")
    pg.click("text=Decided"); ck("decision recorded with approver", pg.locator("text=Decided by").count()==1)
    pg.click("text=Audit log"); ck("audit shows HUMAN accept", pg.locator("td:has-text('accept')").count()>=1)
    pg.screenshot(path=f"{out}/ui_audit.png", full_page=True)
    b.close()
print("ALL PASS" if not f else f"{f} FAILED"); sys.exit(f)
