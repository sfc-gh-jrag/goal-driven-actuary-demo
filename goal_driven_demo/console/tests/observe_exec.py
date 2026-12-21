"""Watch the exec app like an audience member during an E2E run: follow the live screen, screenshot every second,
and log what the page says (status bar, screen, steps, lanes, MLR, feed) so the run can be reviewed afterwards.
Never presses a demo button: it only switches screens with the app's own 'Go to' button.
    python3 console/tests/observe_exec.py <out_dir> [max_minutes]
"""
import json, os, sys, time
from playwright.sync_api import sync_playwright

B = os.environ["BASE"].rstrip("/")
T = open(os.environ["SF_TOKEN_FILE"]).read().strip()
OUT = sys.argv[1]; MAXM = float(sys.argv[2]) if len(sys.argv) > 2 else 75
os.makedirs(OUT, exist_ok=True)
SNAP = """() => {
  const q = s => document.querySelector(s), t = s => (q(s) || {}).textContent || "";
  const scr = q('.scr.on'), lanes = scr && scr.querySelector('.lanes');
  return {
    screen: scr ? scr.dataset.title : null,
    status: t('#now').replace("What's happening", '').trim(),
    go: q('#nowgo') && !q('#nowgo').hidden ? t('#nowgo') : null,
    veil: q('#veil') && !q('#veil').hidden, veil_rows: [...document.querySelectorAll('#rs li')].map(l => l.className || '-').join(''),
    ask: q('#ask') && !q('#ask').hidden ? t('#ask-t') : null,
    live: t('#live'), h1: scr ? (scr.querySelector('h1,h2') || {}).textContent : null,
    steps: scr ? [...scr.querySelectorAll('.card.flow ol li')].map(l => (l.className.includes('done') ? 'D' : l.className.includes('wait') ? 'W' : l.className.includes('live') ? 'L' : '.')).join('') : '',
    step_titles: scr ? [...scr.querySelectorAll('.card.flow ol li b')].map(b => b.textContent.trim()) : [],
    caption: lanes ? t('.scr.on .lcap') : null,
    lines: lanes ? [...lanes.querySelectorAll('path.le')].length : 0, cur_lines: lanes ? [...lanes.querySelectorAll('path.le.cur')].length : 0,
    lit: lanes ? [...lanes.querySelectorAll('.ln.on')].map(n => n.dataset.id) : [],
    used: lanes ? [...lanes.querySelectorAll('.ln.used')].map(n => n.dataset.id) : [],
    mlr: scr && scr.querySelector('.v') ? scr.querySelector('.v').textContent : null,
    feed: scr ? [...scr.querySelectorAll('.fd li')].map(l => l.textContent.trim().slice(0, 160)) : [],
    links: scr ? [...scr.querySelectorAll('.chips a')].map(a => a.textContent.trim() + (a.getAttribute('href') ? '' : ' [no link]')) : [],
    hint: scr ? (scr.querySelector('[id^=h-]') || {}).textContent : null,
  };
}"""
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 1440, "height": 900}, extra_http_headers={"Authorization": f'Snowflake Token="{T}"'})
    pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(B + "/"); pg.wait_for_selector("#trn li", state="attached", timeout=180000)
    log = open(os.path.join(OUT, "observe.jsonl"), "w")
    t0, i, last_go, seen_reset = time.time(), 0, 0, False  # the end only counts after this run's reset
    while time.time() - t0 < MAXM * 60:
        i += 1
        try:
            s = pg.evaluate(SNAP)
            # follow the live action, as a presenter would (never a demo button)
            if s.get("veil") and s.get("screen") != "The meeting":  # a reset starts the story over: screen 1, behind the panel
                pg.evaluate("document.querySelector('#steps button:nth-child(1)').click()"); pg.wait_for_timeout(300); s = pg.evaluate(SNAP); s["followed"] = "reset"
            elif s.get("go"):  # the app says the action is on another screen: go there now
                pg.evaluate("document.querySelector('#nowgo').click()"); pg.wait_for_timeout(300); s = pg.evaluate(SNAP); s["followed"] = True
            s.update({"i": i, "t": round(time.time() - t0, 1), "clock": time.strftime("%H:%M:%S"), "errors": errs[-3:]})
            pg.screenshot(path=os.path.join(OUT, f"s{i:05d}.jpg"), type="jpeg", quality=55, timeout=8000)
            log.write(json.dumps(s) + "\n"); log.flush()
            seen_reset = seen_reset or s.get("veil")
            if seen_reset and s.get("status", "").startswith(("Back in the band", "Still above the band")) and s.get("screen") == "The loop":
                time.sleep(20); break  # the story has ended; a few more frames, then stop
        except Exception as e:  # noqa: BLE001 - keep observing through a reload or a brief app error
            log.write(json.dumps({"i": i, "t": round(time.time() - t0, 1), "observer_error": str(e)[:200]}) + "\n"); log.flush()
        time.sleep(max(0, 1 - (time.time() - t0) % 1))
    b.close()
