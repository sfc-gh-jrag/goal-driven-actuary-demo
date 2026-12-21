import sys,time
from playwright.sync_api import sync_playwright
U='file:///Users/jrag/Projects/goal-driven-actuary-demo/exec_story/variants/v4_value_scoreboard.html'
ok=True
with sync_playwright() as p:
  b=p.chromium.launch()
  for W,H in[(1440,900),(1280,720)]:
    pg=b.new_page(viewport={'width':W,'height':H});errs=[]
    pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.goto(U);pg.wait_for_timeout(400)
    pg.click('.tl >> nth=3');pg.wait_for_timeout(500)
    pg.screenshot(path=f'shots/v4_{W}_b1.png')
    seen=set();t0=time.time()
    while pg.evaluate('__demo.frontier')<pg.evaluate('__demo.steps'):
      if time.time()-t0>90: ok=False;print('timeout');break
      act=pg.get_attribute('#next','data-act')
      vb=pg.evaluate('__demo.viewBeat')
      if vb not in seen:
        pg.wait_for_timeout(50);seen.add(vb)
      if act=='gate':
        s=time.time();pg.click('#next');dt=(time.time()-s)*1000
        if dt>300:print('slow click',dt)
        pg.wait_for_timeout(150)
        pg.screenshot(path=f'shots/v4_{W}_f{pg.evaluate("__demo.frontier"):02d}.png')
      else: pg.wait_for_timeout(250)
    pg.wait_for_timeout(1400)
    pg.screenshot(path=f'shots/v4_{W}_end.png')
    f=pg.evaluate('__demo.frontier')
    for _ in range(3): pg.click('#back')
    assert pg.evaluate('__demo.viewBeat')==2 and pg.evaluate('__demo.frontier')==f,'back lost'
    pg.screenshot(path=f'shots/v4_{W}_back.png')
    for _ in range(3): pg.click('#fwd')
    assert pg.evaluate('__demo.viewBeat')==5 and pg.evaluate('__demo.frontier')==f,'fwd lost'
    pg.click('#theme');pg.click('#stepper button >> nth=4');pg.wait_for_timeout(800)
    pg.screenshot(path=f'shots/v4_{W}_dark_b5.png')
    pg.click('#stepper button >> nth=0');pg.wait_for_timeout(400)
    pg.screenshot(path=f'shots/v4_{W}_dark_b1.png')
    pg.click('#stepper button >> nth=5');pg.wait_for_timeout(800)
    pg.screenshot(path=f'shots/v4_{W}_dark_end.png')
    print(W,H,'errors:',errs);ok=ok and not errs
  b.close()
print('PASS' if ok else 'FAIL')
