import os,sys
from playwright.sync_api import sync_playwright
HERE=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
files=sys.argv[1:]
with sync_playwright() as p:
    b=p.chromium.launch()
    for f in files:
        for W,H in ((1440,900),(1280,720)):
            pg=b.new_page(viewport={"width":W,"height":H}); errs=[]
            pg.on("pageerror",lambda e:errs.append(str(e)))
            pg.goto("file://"+os.path.join(HERE,f)); pg.wait_for_timeout(700)
            name=f.split('_')[0]; pg.screenshot(path=f"{HERE}/shots/smoke_{name}_{W}_00.png")
            clicks=0
            for step in range(60):   # press the main forward/gate button whenever one is enabled
                btn=pg.locator("button:visible:not([disabled])").filter(has_not_text="Dark").filter(has_not_text="Light").filter(has_not_text="Back").filter(has_not_text="Start").filter(has_not_text="Restart").filter(has_not_text="↺")
                cands=[btn.nth(i) for i in range(btn.count())]
                cands=[c for c in cands if (c.get_attribute("class") or "").find("step")<0 and (c.get_attribute("data-step") is None) and (c.get_attribute("data-beat") is None)]
                if not cands: pg.wait_for_timeout(1200); continue
                cands[-1].click(); clicks+=1; pg.wait_for_timeout(1600)
                if step in (4,10,18): pg.screenshot(path=f"{HERE}/shots/smoke_{name}_{W}_{step:02d}.png")
            pg.screenshot(path=f"{HERE}/shots/smoke_{name}_{W}_end.png")
            print(f, W, H, "clicks", clicks, "errors", errs or "none"); pg.close()
    b.close()
