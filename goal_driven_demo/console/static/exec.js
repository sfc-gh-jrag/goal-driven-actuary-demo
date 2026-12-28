// Goal-Driven Enterprise · live exec story. Every step reflects real demo state from /api/state.
// The app starts only four things: Reset, the hand-off to the Chief of Staff Bot, Scenario 1, Scenario 2.
// Approvals happen where people really work (Slack, GitHub, the UM application); the screens follow.
(() => {
  const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
  const T = window.GD_T;
  const WHO = {ca: "Elena Brooks · Chief Actuary", cfo: "Marcus Hale · CFO", vp: "Raj Patel · VP, MA Pricing", me: "Priya Nair · Head of Med Econ"};
  const KEY = [0, 3, 5, 7, 9];
  const ss = sessionStorage;
  let S = null;

  // ---------- full screen (button or F) ----------
  const wide = () => innerWidth > 1440;   // icon-only header controls on laptop screens (tooltips keep the words)
  const fsLabel = () => { const on = !!document.fullscreenElement; $("#fs").textContent = on ? (wide() ? "⤡ Exit full screen" : "⤡") : (wide() ? "⤢ Full screen" : "⤢"); };
  addEventListener("resize", () => { fsLabel(); setTheme(document.documentElement.dataset.theme || "dark"); });
  const fsToggle = () => document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen().catch(() => {});
  $("#fs").addEventListener("click", fsToggle);
  document.addEventListener("fullscreenchange", fsLabel);
  document.addEventListener("keydown", e => { if (e.key === "f" && !["VIDEO", "INPUT", "TEXTAREA"].includes(e.target.tagName)) fsToggle(); });

  // ---------- theme: light by default ----------
  const setTheme = t => { document.documentElement.dataset.theme = t; localStorage.setItem("gdx.theme.v2", t); $("#theme").textContent = t === "dark" ? (wide() ? "☀ Light" : "☀") : (wide() ? "☾ Dark" : "☾"); $("#theme").title = t === "dark" ? "Light mode" : "Dark mode"; };
  $("#theme").addEventListener("click", () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));

  // ---------- screens: kept mounted, only hidden ----------
  const SCR = $$(".scr");
  let cur = +(ss.getItem("gdx.scr") || 0);
  SCR.forEach((s, i) => { const b = document.createElement("button"); b.textContent = (i + 1) + " · " + s.dataset.title; b.addEventListener("click", () => show(i)); $("#steps").appendChild(b); });
  function show(i) {
    $$(".card.flow.lx .lexp").forEach(b => b.click());   // an expanded diagram closes when the screen changes
    cur = Math.max(0, Math.min(SCR.length - 1, i)); ss.setItem("gdx.scr", cur);
    SCR.forEach((s, k) => s.classList.toggle("on", k === cur));
    [...$("#steps").children].forEach((b, k) => b.classList.toggle("on", k === cur));
    if (cur !== 0) $("#mv").pause();
  }
  $$("[data-back]").forEach(b => b.addEventListener("click", () => show(cur - 1)));
  document.addEventListener("keydown", e => { if (["VIDEO", "INPUT"].includes(e.target.tagName)) return; if (e.key === "ArrowRight") show(cur + 1); if (e.key === "ArrowLeft") show(cur - 1); });
  ["b-goal", "b-dup"].forEach(id => $("#" + id).addEventListener("click", () => show(cur + 1)));

  // ---------- meeting: transcript synced to the video ----------
  const fmt = s => String(Math.floor(s / 60)).padStart(2, "0") + ":" + String(Math.floor(s % 60)).padStart(2, "0");
  $("#trn").innerHTML = T.map((l, i) => `<li data-i="${i}" class="${KEY.includes(i) ? "key" : ""}"><span class="ts">${fmt(l.start)}</span><div><b>${WHO[l.who]}</b>${l.line}</div></li>`).join("");
  const v = $("#mv");
  $$("#trn li").forEach(li => li.addEventListener("click", () => { v.currentTime = T[+li.dataset.i].start; v.play(); }));
  v.addEventListener("timeupdate", () => {
    $("#trnclock").textContent = fmt(v.currentTime);
    const i = T.findIndex(l => v.currentTime >= l.start - .05 && v.currentTime <= l.end + .4);
    $$("#trn li").forEach((li, k) => { const on = k === i; if (on && !li.classList.contains("now")) li.scrollIntoView({block: "nearest", behavior: "smooth"}); li.classList.toggle("now", on); });
  });

  // ---------- the four presenter actions ----------
  const toast = (t, ms = 3500) => { const el = $("#toast"); el.textContent = t; el.hidden = false; clearTimeout(toast.t); toast.t = setTimeout(() => (el.hidden = true), ms); };
  const pending = new Set();   // optimistic: the click shows at once, the real state confirms it
  async function send(cmd) {
    if (cmd !== "reset") ss.setItem("gdx.t." + cmd, Date.now());   // marks where this part of the story starts in the feed
    else ["play_meeting", "feed_resend", "feb_close"].forEach(c => ss.removeItem("gdx.t." + c));
    pending.add(cmd); render();
    let j = {};
    try {
      const r = await fetch("/api/cmd", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({cmd, mode: "notes"})});
      j = await r.json().catch(() => ({}));
      if (!r.ok) { pending.delete(cmd); await refresh(); if (S && S.gates[cmd]) toast(j.detail || "That step isn't open yet."); render(); return false; }
    } catch (e) { pending.delete(cmd); toast("Couldn't reach the demo. Check the Live light."); render(); return false; }
    setTimeout(() => { pending.delete(cmd); }, 20000);
    refresh(); return j.cmd_id || true;
  }
  // move on at once; the hand-off runs in the background (back to the meeting only if the demo refuses it)
  // move on at once; the hand-off runs in the background. Back to the meeting only if it failed and has not happened
  // (a second presenter's press, or a stale screen, is refused because it already happened: stay on the goal)
  $("#go").addEventListener("click", async () => {
    show(1); if (S && !S.gates.play_meeting) return;
    if (!(await send("play_meeting")) && S && S.gates.play_meeting) show(0);
  });
  // starting a scenario moves the presenter to the screen where it plays out, so the live paths are on screen (2026-12-21)
  $("#b-live").addEventListener("click", async () => { if (await send("feed_resend")) show(3); });
  $("#b-spike").addEventListener("click", async () => { if (await send("feb_close")) show(4); });
  // Reset: warn first if a bot is mid-task (the reset waits for it to finish, which can take a few minutes)
  const ask = (title, body, yes, no) => new Promise(done => {
    const m = $("#ask"); $("#ask-t").textContent = title; $("#ask-b").textContent = body;
    $("#ask-y").textContent = yes; $("#ask-n").textContent = no; m.hidden = false;
    const end = v => { m.hidden = true; $("#ask-y").onclick = $("#ask-n").onclick = null; done(v); };
    $("#ask-y").onclick = () => end(true); $("#ask-n").onclick = () => end(false);
  });
  $("#reset").addEventListener("click", async () => {
    let busy = []; try { busy = JSON.parse(F("bots_busy").value || "[]"); } catch (e) {}
    const ok = busy.length
      ? await ask(`${busy.join(" and ")} ${busy.length > 1 ? "are" : "is"} mid-task`,
          "A reset waits for the bots to finish what they're doing, so nothing lands in the clean channels afterwards. Right now that could add a few minutes. Reset now and wait, or try again shortly (from a quiet demo the reset takes about a minute).",
          "Reset now (it will wait)", "Not now")
      : await ask("Reset the whole demo?", "This puts the data, Slack, Jira, the code change, the UM application and the bots' goals back to the start. It takes about a minute.", "Reset", "Cancel");
    if (!ok) return;
    resetFloor = S ? Math.max(0, ...S.commands.map(c => +c.CMD_ID)) : 1e12;   // only a reset newer than this one counts
    ss.setItem("gdx.resetFloor", resetFloor);
    resetAt = Date.now(); ss.setItem("gdx.resetAt", resetAt); renderVeil();
    const id = await send("reset");
    if (!id) { resetAt = 0; ss.removeItem("gdx.resetAt"); renderVeil(); } else if (id !== true) { resetId = +id; ss.setItem("gdx.resetId", resetId); }
  });

  // ---------- state -> steps ----------
  const F = k => (S && S.facts[k]) || {};
  const esc = t => String(t ?? "").replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
  const url = k => F(k).url;
  // the Chief of Staff Bot's real read of the governed MLR (Business Ontology node + its semantic view), written by demo_ops.py
  const mlrDef = () => { try { return JSON.parse(F("mlr_definition").value || "null"); } catch (e) { return null; } };
  // the goal the Chief of Staff Bot drafted from the transcript, and the owner + channel it resolved from the persona directory
  const gp = () => { try { return JSON.parse(F("goal_proposal").value || "null"); } catch (e) { return null; } };
  const owner = () => (gp() && gp().owner_role) || "goal owner";
  const has = k => !!(S && S.facts[k]);
  const ev = t => S && S.events.some(e => e.EVENT_TYPE === t);
  const stepDone = (part, key) => { const p = S && S.parts[part]; const s = p && p.steps.find(x => x.key === key); return !!(s && s.state === "done"); };
  const running = c => pending.has(c) || (S && S.pending.includes(c));

  // ---------- swimlanes: who reaches whom, from the same steps ----------
  const LN = {cos: ["Chief of Staff Bot", "Coordinator", "cos"],
    dq: ["Data Quality Bot", "Data trust", "bot"], trend: ["Trend Analyst Bot", "Cost drivers", "bot"], res: ["Reserving Bot", "Prices options", "bot"],
    fin: ["FinOps Bot", "Compute cost", "bot"], fix: ["Fix-it Bot", "Code fixes", "bot"],
    ca: ["Chief Actuary", "Owns the goal", "human"], ds: ["Data Steward", "Owns claims data", "human"], co: ["Code owner", "Reviews code", "human"], um: ["UM Director", "Owns UM policy", "human"],
    meet: ["Meeting transcript", "Q1 MA Pricing Review", "sys"], ec: ["Enterprise Context", "Business Ontology · Semantic Views", "ctx"], snow: ["Snowflake", "Claims data · MLR", "sys"], jira: ["Jira", "Incidents", "sys"], gh: ["GitHub", "Code · release", "sys"], umapp: ["UM application", "Policies", "sys"]};
  // five rows: Enterprise Context sits between the bots and the systems (every bot reads the governed definitions; it is not a data source)
  const LP = {ca: [27, 10], ds: [46, 10], co: [65, 10], um: [84, 10], cos: [55, 30],
    dq: [23, 50], trend: [39, 50], res: [55, 50], fin: [71, 50], fix: [87, 50], ec: [55, 70],
    meet: [18, 90], snow: [36, 90], jira: [54, 90], gh: [70, 90], umapp: [86, 90]};
  const LSYS = {meet: ["▤", "#5b6b80"], ec: ["◈", "#0d7c86"], snow: ['<img src="/static/snowflake.png" alt="">', "#fff"], jira: ["J", "#1868db"], gh: ["G", "#24292f"], umapp: ["UM", "#7a4bd0"]};
  const LK = {brief: "var(--lbrief)", reply: "var(--lbrief)", ask: "var(--lhuman)", ok: "var(--lhuman)", act: "var(--lact)", event: "var(--levent)"};
  let _pbN = 0;
  const botFace = () => { const n = ++_pbN;   // unique gradient/clip ids per face: a repeated id makes faces borrow another's
    return `<svg class="pb" viewBox="0 0 100 100" aria-hidden="true"><defs><linearGradient id="pbd${n}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f4f7fa"/><stop offset="1" stop-color="#aeb9c4"/></linearGradient><clipPath id="pbc${n}"><circle cx="50" cy="50" r="38"/></clipPath></defs>`
      + `<g clip-path="url(#pbc${n})"><rect width="100" height="100" fill="url(#pbd${n})"/><rect y="54" width="100" height="50" fill="#29B5E8"/><rect y="54" width="100" height="6" fill="#fff" opacity=".35"/></g>`
      + `<circle cx="50" cy="50" r="38" fill="none" stroke="#29B5E8" stroke-width="3" opacity=".8"/><ellipse cx="38" cy="32" rx="12" ry="6" fill="#fff" opacity=".55"/>`
      + `<g class="pbe"><ellipse cx="41" cy="44" rx="4" ry="6.5" fill="#1b2533"/><ellipse cx="59" cy="44" rx="4" ry="6.5" fill="#1b2533"/></g>`
      + `<g class="pbz"><rect x="34" y="42" width="14" height="3" rx="1.5" fill="#1b2533"/><rect x="52" y="42" width="14" height="3" rx="1.5" fill="#1b2533"/></g></svg>`; };
  function lanesInit(card) {
    const st = document.createElement("div"); st.className = "lanes";
    st.innerHTML = '<svg class="ledges"></svg>' + [["People", 10], ["Chief of Staff", 30], ["Specialist Bots", 50], ["Enterprise Context", 70], ["Systems", 90]]
      .map(([t, y]) => `<div class="lane" style="top:${y}%"><span>${t}</span></div>`).join("") +
      Object.entries(LN).map(([id, [nm, role, g]]) => {
        const av = g === "cos" ? `<span class="av"><img src="/static/snowflake.png" alt=""></span>` : g === "sys" || g === "ctx" ? `<span class="av" style="background:${LSYS[id][1]}">${LSYS[id][0]}</span>`
                 : g === "bot" ? `<span class="av pbw">${botFace()}</span>`
                 : `<span class="av">${nm.split(" ").map(w => w[0]).join("").slice(0, 2)}</span>`;
        const sh = nm.replace(/ Bot$/, "").replace("Chief Actuary", "Chief Actuary");
        return `<div class="ln ${g}" data-id="${id}" style="left:${LP[id][0]}%;top:${LP[id][1]}%">${av}<span><b><span class="fu">${nm}</span><span class="sh">${sh}</span></b><small>${role}</small></span></div>`;
      }).join("");
    card.prepend(st);
    const cap = document.createElement("div"); cap.className = "lcap"; card.appendChild(cap);
    const leg = document.createElement("div"); leg.className = "lleg";
    leg.innerHTML = '<span><i class="ls"></i>done</span><span><i class="ld"></i>happening now</span><span><i class="lb"></i>bot to bot</span><span><i class="la"></i>a person</span><span><i class="lg"></i>in a system</span>';
    card.appendChild(leg);
    // Expand: the whole diagram fills the window for a room (Esc or the button again to close); stays mounted, no state lost
    const ex = document.createElement("button"); ex.type = "button"; ex.className = "lexp"; ex.title = "Expand the diagram (Esc to close)";
    ex.textContent = "⤢ Expand";
    const setX = on => { card.classList.toggle("lx", on); document.body.classList.toggle("lx-open", on); ex.textContent = on ? "✕ Close" : "⤢ Expand"; };
    ex.onclick = () => setX(!card.classList.contains("lx"));
    document.addEventListener("keydown", e => { if (e.key === "Escape" && card.classList.contains("lx")) setX(false); });
    card.appendChild(ex);
    new ResizeObserver(() => { if (st._items) lanes(card, st._items, st._first); }).observe(st);
    return st;
  }
  // What the canvas really drew, per screen, on every change (newest last, bounded): the E2E reads window.gdx.trace() to
  // check that no hop, highlight or caption appeared before its fact (2026-12-27, Jeevan: show only what is happening).
  const TRACE = [], NOWT = [];
  function trace(card, items, firstOpen, svg, on) {
    const ol = card.querySelector("ol"), id = ol ? ol.id : "?";
    const hops = [...svg.matchAll(/<path class="le( cur)?" id="ln\d+-(\d+)-(\d+)-(\d+)"/g)].map(m => {
      const it = items[+m[2]], list = h => !h || !h.length ? [] : Array.isArray(h[0]) ? h : [h];
      const hs = it.human && it.ask ? (it.done ? [...list(it.ask), ...list(it.h)] : list(it.ask)) : list(it.h), h = hs[+m[3]] || [];
      return [h[0], h[1], [h[2], ...(h[3] || [])][+m[4]], m[1] ? "cur" : "done"].join(":");
    });
    const row = {t: Date.now(), id, cur: firstOpen, hops, on: [...on].sort(), items: items.map(it => [it.w, it.t, it.d, it.done ? "done" : it.active ? "active" : ""])};
    const last = TRACE.filter(x => x.id === id).pop();
    if (last && JSON.stringify([last.hops, last.on, last.items, last.cur]) === JSON.stringify([row.hops, row.on, row.items, row.cur])) return;
    TRACE.push(row); if (TRACE.length > 3000) TRACE.splice(0, TRACE.length - 3000);
  }
  let _lanesN = 0;
  const lanesUid = card => card.dataset.lanesUid || (card.dataset.lanesUid = String(++_lanesN));
  function lanes(card, items, firstOpen) {
    const st = card.querySelector(".lanes") || lanesInit(card); st._items = items; st._first = firstOpen;
    const box = st.getBoundingClientRect(); if (!box.width) return;
    const sig = [firstOpen, Math.round(box.width), Math.round(box.height), ...items.map(it => (it.done ? 1 : 0) + (it.active ? 2 : 0) + it.t + it.d + JSON.stringify([it.h, it.ask]) + (it.link && it.link[1] || ""))].join("|");   // hops and caption too: a new real hand-off must redraw at once
    if (st._sig === sig) return;   // redraw only when a step changes, so the moving dot never restarts
    st._sig = sig;
    const at = id => { const r = st.querySelector(`[data-id="${id}"]`).getBoundingClientRect(); return [r.left - box.left + r.width / 2, r.top - box.top + r.height / 2]; };
    const path = (a, b) => {
      const [x1, y1] = at(a), [x2, y2] = at(b), dy = y2 - y1;
      if (Math.abs(dy) < 4) { const lift = Math.min(70, 26 + Math.abs(x2 - x1) * .12); return `M${x1},${y1} C${x1},${y1 - lift} ${x2},${y2 - lift} ${x2},${y2}`; }
      return `M${x1},${y1} C${x1},${y1 + dy * .55} ${x2},${y2 - dy * .55} ${x2},${y2}`;
    };
    const used = new Set(), on = new Set(); let svg = "", self = false;
    items.forEach((it, i) => {
      // a parallel track (par) that is under way is drawn live too (2026-12-27: the Fix-it Bot and the code owner's wait
      // ran with nothing on the canvas, because only the first open step was ever drawn)
      const cur = (i === firstOpen || it.par) && it.active && !it.done;
      if (!(it.done || cur)) return;
      const list = h => !h || !h.length ? [] : Array.isArray(h[0]) ? h : [h];   // [] = no real hand-off yet, not one empty hop
      // a person's step: while waiting, the request; once done, the request and the answer
      const hops = it.human && it.ask ? (it.done ? [...list(it.ask), ...list(it.h)] : list(it.ask)) : list(it.h);
      if (!hops.length) { used.add(it.actor || "cos"); if (cur) { on.add(it.actor || "cos"); if (!it.actor || it.actor === "cos") self = true; } return; }
      hops.filter(x => x && x[1] && x[2]).forEach(([k, a, b, ex], hj) => [b, ...(ex || [])].forEach((t, j) => {
        // unique per card: every screen has its own lanes, and a repeated id makes a dot follow another screen's (hidden) path
        const id = `ln${lanesUid(card)}-${i}-${hj}-${j}`;
        svg += `<path class="le${cur ? " cur" : ""}" id="${id}" d="${path(a, t)}" stroke="${LK[k]}"/>`;
        if (cur) svg += `<circle class="lpkt" r="5.5" fill="${LK[k]}"><animateMotion dur="1.4s" begin="${hj * 0.5}s" repeatCount="indefinite"><mpath href="#${id}"/></animateMotion></circle>`;
        used.add(a); used.add(t); if (cur) { on.add(a); on.add(t); }
      }));
    });
    st.querySelector(".ledges").innerHTML = svg;
    trace(card, items, firstOpen, svg, on);
    st.querySelectorAll(".ln").forEach(n => { n.classList.toggle("used", used.has(n.dataset.id)); n.classList.toggle("on", on.has(n.dataset.id)); });
    st.querySelector('.ln[data-id="cos"]').classList.toggle("self", self);   // working on its own: no bot, person or system involved
    const it = items[firstOpen], all = firstOpen < 0;
    const touchesSf = it && it.active && JSON.stringify([it.h, it.actor]).includes('"snow"');
    const q = touchesSf && it._tm ? sfQueries(it._tm.s).find(x => !/fail|error/i.test(x.status || "")) || null : null;   // only a query from this step that succeeded (a bot's failed try is not evidence)
    const link = (it && it.link && it.link[1] ? `<a href="${it.link[1]}" target="_blank" rel="noopener">${it.link[0]} ↗</a>` : "")
      + (q ? `<a class="sfq" href="${q.url}" target="_blank" rel="noopener" title="${esc(q.sql)}">Query in Snowflake · ${sfLabel(q)} ↗</a>` : "");
    // a parallel track under way is named too, so the caption covers everything that is really moving
    const par = items.find((x, i) => x.par && x.active && !x.done && i !== firstOpen);
    const parTxt = par ? `<span class="lmut"> · In parallel: <b>${par.human ? "waiting on " + par.w : par.w}</b> ${par.d || par.t}</span>` : "";
    card.querySelector(".lcap").innerHTML = all ? `<b>All steps done.</b>` : !it.active ? `<span class="lmut">Next:</span> <b>${it.w}</b> · ${it.t}`
      : `<span class="lpill ${it.human ? "h" : it.k}">${it.human ? "Waiting on " + it.w : it.w}</span><b>${it.t}</b><span class="lmut">${it.d || ""}</span>${link}${parTxt}`;
  }

  // ---- per-step timer (Jeevan 2026-12-21: "where are we losing time"). A step starts when it becomes the current one
  // and ends when it is done. Kept per run (the reset's start time) in localStorage and sent to /api/timings.
  const runKey = () => { try { return (JSON.parse(F("reset_progress").value || "{}")._at) || "run"; } catch (e) { return "run"; } };
  let TM = {run: null, steps: {}}, tmSent = 0;
  const tmLoad = () => { const r = runKey(); if (TM.run !== r) { TM = JSON.parse(localStorage.getItem("gdx.tm." + r) || "null") || {run: r, steps: {}}; } };
  // force: a step just finished, so send at once (2026-12-24: the run's last step stayed RUNNING, because the story ended
  // inside the 15 s throttle and its done entry was never posted)
  const tmSave = force => { localStorage.setItem("gdx.tm." + TM.run, JSON.stringify(TM));
    if (force || Date.now() - tmSent > 15000) { tmSent = Date.now();
      fetch("/api/timings", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({run: TM.run,
        steps: Object.entries(TM.steps).map(([k, v]) => ({step: k, label: v.t || "", start: v.s, end: v.e || null, secs: Math.round(((v.e || Date.now()) - v.s) / 1000), done: !!v.e, seen: !!v.seen}))})}).catch(() => {}); } };
  const tmFmt = ms => { const s = Math.max(0, Math.round(ms / 1000)); return s < 60 ? s + "s" : Math.floor(s / 60) + "m " + String(s % 60).padStart(2, "0") + "s"; };
  function tmTrack(ol, items, firstOpen) {
    tmLoad(); let dirty = false, ended = false;
    items.forEach((it, i) => {
      const k = (ol.id || "f") + " · " + (i + 1) + " · " + (it.tk || it.w), lb = it.t.replace(/ · \d.*$/, "");  // stable key: a label change (Jira key, MLR) must not start a new, never-ending entry (2026-12-24)
      let v = TM.steps[k];
      // Right after a reset the screen can still show the last run as done for a moment: a step that goes back to
      // not-done was never really done in this run, so drop that entry and time it again (2026-12-24: every step read 0 s)
      if (v && v.e && !it.done) { delete TM.steps[k]; v = undefined; dirty = true; }
      if (!v && (i === firstOpen || it.done)) { TM.steps[k] = {s: Date.now(), e: it.done ? Date.now() : 0, seen: i === firstOpen, t: lb}; dirty = true; }
      else if (v && v.t !== lb) { v.t = lb; dirty = true; }
      else if (v && it.done && !v.e) { v.e = Date.now(); dirty = ended = true; }
      it._tm = TM.steps[k];
    });
    if (dirty || firstOpen >= 0) tmSave(ended);
  }
  function tmLabel(it, isCur) {
    const v = it._tm; if (!v) return "";
    if (v.e && v.e - v.s < 1500 && !v.seen) return "";            // already done when this screen first saw it: no real timing
    return `<span class="tm${v.e ? "" : " run"}" title="Time this step took">⏱ ${tmFmt((v.e || Date.now()) - v.s)}${v.e ? "" : "…"}</span>`;
  }
  function flow(ol, items) {
    // state: done | live (bots working) | wait (waiting on a person) | todo
    let firstOpen = items.findIndex(it => !it.done && !it.par);   // a parallel track (par) runs alongside, never becomes "the" current step
    tmTrack(ol, items, firstOpen);
    if (items[0] && items[0]._tm) SCR_T0[ol.id] = items[0]._tm.s;
    ol.innerHTML = items.map((it, i) => {
      const st = it.done ? "done" : ((i === firstOpen || it.par) && it.active ? (it.human ? "live wait" : "live") : "");
      const link = it.link && it.link[1] ? `<a href="${it.link[1]}" target="_blank" rel="noopener">${it.link[0]} ↗</a>` : "";
      return `<li class="${st}${i === firstOpen ? " cur" : ""}"><span class="dot">${i + 1}</span><b><span class="who ${it.k}">${it.w}</span>${it.t}${it.sim ? '<span class="sim">simulated</span>' : ""}${link}${tmLabel(it, i === firstOpen)}</b><span>${it.d}</span></li>`;
    }).join("");
    lanes(ol.parentElement, items, firstOpen);
    const cur = ol.querySelector("li.cur");
    if (cur && ol.dataset.cur !== String(firstOpen)) { ol.dataset.cur = firstOpen; cur.scrollIntoView({block: "nearest", behavior: "smooth"}); }
  }
  const mlrSet = (id, val) => {
    if (val == null) return; const el = $("#k-" + id); el.textContent = (+val).toFixed(1) + "%";
    el.className = "v " + (+val >= 86 && +val <= 87 ? "ok" : "bad");
    $("#p-" + id).style.left = Math.max(2, Math.min(98, (+val - 84) / 5 * 100)) + "%";
  };
  const chip = (scr, i, href) => {
    const a = $$(scr + " .chips a")[i]; if (!a) return;
    if (href) { a.href = href; a.classList.remove("nyet"); a.removeAttribute("aria-disabled"); a.title = ""; }
    else { a.removeAttribute("href"); a.classList.add("nyet"); a.setAttribute("aria-disabled", "true"); a.title = "Not yet: appears once it really happens"; }
  };
  // The bots' Snowflake queries this run, newest first (console agent: query history, our own polling left out).
  const sfQueries = since => { let a = []; try { a = JSON.parse(F("sf_queries").value || "[]"); } catch (e) {}
    return since ? a.filter(q => q.ts && q.ts * 1000 >= since - 5000) : a; };
  const SCR_T0 = {};   // when each screen's first step started (per-step timer), so its links show only its own queries
  const SF_WHAT = [[/GD_SIM_FEB_CLOSE/, "February close: claims loaded"], [/GD_SIM_FEED_RESEND/, "Vendor file loaded"], [/GD_SIM_FAST_FORWARD/, "Three closes simulated"], [/GD_SIM_ADVANCE_DAYS/, "Month-end close"],
    [/INFUSION|SUBCATEGORY|PROVIDER_SYSTEM|LAKESIDE/, "Cost drivers"], [/DUP_LINES|DUP_BATCH|DUPLICATE/, "Duplicate check"], [/GD_QUARANTINE/, "Quarantined claims"], [/GD_OPTIONS|GD_SIM_DRAFT_OPTIONS|GD_SIM_PRICE_OPTIONS|PRICE-OPTIONS|DRIVER-MIX/, "Priced options"], [/APPLY_OPTION/, "Applies the option"],
    [/REMEDIATE/, "Removes the duplicate file"], [/SCORECARD|MLR/, "MLR scorecard"], [/PMPM/, "Cost per member"], [/IBNR/, "Claims not yet reported"],
    [/FEED_ARRIVALS|INBOX/, "Claims feed"], [/SLA/, "Data SLA check"], [/OPS_PIPELINE|OPS_MIRROR|RECOMMENDED_ACTIONS/, "UM policy status"], [/CONTRACT_TERMS/, "Provider contract terms"], [/PLAN_ASSUMPTIONS/, "Pricing assumptions"], [/GD_CLAIMS/, "Claims"]];
  const sfLabel = q => { const u = (q.sql || "").toUpperCase(), w = (SF_WHAT.find(([re]) => re.test(u)) || [0, q.type === "CALL" ? "Procedure" : "Query"])[1];
    return w + (q.status && q.status !== "SUCCESS" ? " · " + q.status.toLowerCase() : q.type === "SELECT" ? ` · ${q.rows} row${q.rows === 1 ? "" : "s"}` : ""); };
  function sfLinks(scr, mlr) {
    const box = $(scr + " .chips"); if (!box) return;
    // redraw only when a link really changes: replacing them every refresh replayed their fade-in, so they blinked
    const since = SCR_T0[scr.replace("#s-", "f-")], qs0 = since ? sfQueries(since)[0] : null, sig = [url("sf_mlr"), mlr != null ? (+mlr).toFixed(1) : "", qs0 && qs0.id].join("|");
    if (box.dataset.sfsig === sig) return;
    box.dataset.sfsig = sig;
    box.querySelectorAll("a.sfx").forEach(a => a.remove());
    const fixed = box.querySelector("a .i-sf") && box.querySelector("a .i-sf").closest("a:not(.sfx)"); if (fixed) fixed.style.display = "none";   // the old "Snowflake ·" home link (kept in place: chip() counts by position)
    const qs = qs0 ? [qs0] : [], add = (href, txt, tip) => box.insertAdjacentHTML("beforeend",
      `<a class="sfx" href="${href}" target="_blank" rel="noopener" title="${esc(tip)}"><i class="i-sf"><img src="/static/snowflake.png" alt=""></i>${txt}</a>`);
    if (url("sf_mlr")) add(url("sf_mlr"), `MLR${mlr != null ? " " + (+mlr).toFixed(1) + "%" : ""} · the query in Snowflake`, "Opens the MLR query the bots ran, with its result");
    if (qs[0]) add(qs[0].url, `Latest query · ${sfLabel(qs[0])}`, qs[0].sql);
  }
  const hotChip = (scr, i) => $$(scr + " .chips a").forEach((a, k) => a.classList.toggle("hot", k === i));

  function render() {
    if (!S) return;
    const live = $("#live"); live.classList.toggle("off", !S.agent.alive); live.querySelector("span").textContent = S.agent.alive ? "Live" : "Offline";
    const mlr = S.scorecard[0] ? S.scorecard[0].VALUE : null;
    const goalsLive = +(F("goals_live").value || 0) >= 1;
    let HO = {h: [], marks: {}}; try { HO = Object.assign(HO, JSON.parse(F("handoffs").value || "{}")); } catch (e) {}
    const mark = t => HO.marks[t] || 0, apTs = k => +F(k).value || 0;
    // the real bot-to-bot messages in a time window: each becomes a line (blue brief from the Chief of Staff Bot, blue reply to it)
    const real = (lo, hi, among) => !lo ? [] : HO.h.filter(x => x.from !== "agent" && x.at >= lo && x.at < (hi || 9e12)   // no start yet = nothing yet
                                            && (!among || (among.includes(x.from) && among.includes(x.to))));
    const hopsOf = list => [...new Map(list.map(x => [x.from + ">" + x.to, [x.from === "cos" ? "brief" : "reply", x.from, x.to]])).values()];
    const liveTo = (bot, lo) => HO.h.some(x => x.to === bot && x.live && x.at >= lo);
    const okAt = k => F(k).value ? new Date(+F(k).value * 1000).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit"}) : "";
    const apGoal = has("approved_goal") || goalsLive;
    // handed off = the hand-off is running or finished, or the Chief of Staff Bot has already posted (kickoff or goal proposal)
    const handed = running("play_meeting") || !S.gates.play_meeting || S.commands.some(c => c.CMD === "play_meeting" && c.STATUS === "DONE")
                   || !!F("slack_kickoff").url || !!F("slack_proposals").url;

    // 0 · meeting
    $("#go").disabled = running("play_meeting");
    $("#go").textContent = running("play_meeting") ? "Handing the meeting to the Chief of Staff Bot…" : (handed ? "See what happened after the meeting →" : "What happens when we become a goal-driven enterprise? →");

    // 1 · goal
    const proposed = has("goal_proposal");  // recorded by demo_ops.py propose-goal from the bot's own draft
    flow($("#f-goal"), [
      {k: "bot", w: "Chief of Staff Bot", t: "Reads the meeting transcript", h: ["event", "meet", "cos"], d: gp() ? `It keeps only what was decided: ${gp().owner_person}, ${gp().owner_role}.` : "Every line and who said it. It keeps only what was decided, and by whom.", done: has("slack_kickoff") || proposed, active: handed},
      {k: "bot", w: "Chief of Staff Bot", t: "Asks Enterprise Context how MLR is defined", h: ["act", "cos", "ec"], d: mlrDef() ? `Governed “${mlrDef().term}” from the Business Ontology, computed through its semantic view: paid + IBNR over premium, 3 months to the close. Latest close ${(+mlrDef().mlr_pct).toFixed(2)}%.` : "Looking up the Business Ontology metric and running the semantic view behind it, so the goal uses the governed number, not a typed formula.", done: !!mlrDef() || proposed, active: handed && (has("slack_kickoff") || has("mlr_reading"))},
      {k: "bot", w: "Chief of Staff Bot", t: "Coins one goal", h: null, d: gp() ? gp().target : "From the decisions in the transcript: the target, the floor and how to work.", done: proposed, active: handed},
      {k: "bot", w: "Chief of Staff Bot", t: `Reaches out to the ${owner()} for approval`, h: ["ask", "cos", "ca"], d: gp() ? `Found in the persona directory: ${gp().channel_name}. The goal is only a proposal until its owner confirms it.` : "It looks up who owns the goal in the persona directory. The goal is only a proposal until its owner confirms it.", done: proposed, active: handed, link: [`${owner()}'s approval · Slack`, url("slack_proposals")]},
      {k: "human", w: gp() ? gp().owner_role : "Goal owner", h: ["ok", "ca", "cos"], ask: ["ask", "cos", "ca"], t: "Approves the goal" + (okAt("approved_goal") ? " · " + okAt("approved_goal") : ""), d: "One reply, “approve”, and the goal is theirs.", done: apGoal, active: proposed, human: true, link: ["Owner's approval · Slack", url("approved_goal") || url("slack_proposals")]},
      {k: "bot", w: "Chief of Staff Bot", t: "Makes the goal live", h: ["act", "cos", "snow"], d: "Logs it as an owned goal and starts watching MLR.", done: goalsLive, active: apGoal},
    ]);
    $("#goalcard").hidden = !proposed;
    if (gp()) {
      $("#goalcard .t").textContent = gp().title;
      $("#goalcard ul").innerHTML = `<li>${esc(gp().target)}</li>` + (gp().guardrails ? `<li>${esc(gp().guardrails)}</li>` : "")
        + `<li>Owner: ${esc(gp().owner_person)}, ${esc(gp().owner_role)} · asked in ${esc(gp().channel_name)} (persona directory)</li>`
        + (gp().mlr_term ? `<li>MLR as governed: ${esc(gp().mlr_term.split(".").pop())}${gp().mlr_pct != null ? ", " + (+gp().mlr_pct).toFixed(2) + "% at the latest close" : ""}</li>` : "");
      const oc = $("#ownerchip"); if (oc) { oc.href = "https://snowflake.slack.com/archives/" + gp().channel; oc.lastChild.textContent = `${gp().owner_role}'s approval · Slack`; }
    }
    // three states, same facts as the top status line: waiting -> approved (going live) -> live
    $("#goalst").textContent = goalsLive ? "Live · owned by the Chief of Staff Bot"
      : apGoal ? `Approved by the ${owner()}` + (okAt("approved_goal") ? " at " + okAt("approved_goal") : "") + " · going live…"
      : `Waiting for the ${owner()}'s approval`;
    $("#goalst").classList.toggle("live", goalsLive);
    $("#h-goal").textContent = !handed ? "Start from the meeting screen." : !proposed ? "The Chief of Staff Bot is reading the meeting…" : !apGoal ? `Waiting on the ${owner()}'s approval.` : !goalsLive ? "Approved. The Chief of Staff Bot is making the goal live…" : "The goal is live.";
    $("#b-goal").hidden = !goalsLive;
    chip("#s-goal", 0, url("slack_proposals")); chip("#s-goal", 1, url("slack_kickoff") || url("slack_plan"));

    // 2 · live
    flow($("#f-live"), [
      {k: "bot", w: "Chief of Staff Bot", t: "Logs the goal and starts watching", h: ["act", "cos", "snow"], d: "MLR is checked after every month-end close.", done: goalsLive, active: proposed},
      // no brief is sent when the goal goes live: the Chief of Staff Bot briefs a specialist only when the goal needs it, so
      // nothing is drawn here (2026-12-27: five brief lines were drawn that never happened)
      {k: "bot", w: "Chief of Staff Bot", t: "Keeps the Specialist Bots on call", h: null, d: "Data Quality, Trend, Reserving, FinOps and Fix-it. It briefs one only when the goal needs it.", done: goalsLive, active: proposed},
      {k: "sys", w: "Today", t: mlr == null ? "Reading today's MLR…" : `MLR is ${(+mlr).toFixed(1)}%, ${+mlr > 87 || +mlr < 86 ? "outside" : "inside"} the band`, h: mlr != null && (+mlr > 87 || +mlr < 86) ? ["event", "snow", "cos"] : ["act", "cos", "snow"], d: mlr == null ? "" : +mlr > 87 || +mlr < 86 ? "Out of the 86–87% band: the goal watch alerts the Chief of Staff Bot (below)." : "Nothing to do. The Chief of Staff Bot stays quiet when nothing changes.", done: goalsLive && mlr != null, active: goalsLive},
    ]);
    $$("#roster span").forEach(s => s.classList.toggle("on", goalsLive));
    mlrSet("live", mlr);
    const resent = stepDone("p1", "breach") || ev("FEED_RESEND");
    $("#b-live").disabled = !S.gates.feed_resend || running("feed_resend");
    $("#b-live").textContent = running("feed_resend") ? "The vendor is resending the file…" : resent ? "See what happened →" : "Scenario 1 · The vendor resends a claims file";
    $("#h-live").textContent = goalsLive ? "Scenario 1: a claims vendor resends an old file." : `The goal goes live when the ${owner()} approves it.`;

    // 3 · duplicate load
    const jira = has("jira"), dqDec = has("slack_dq_decision"), cleaned = stepDone("p1", "remediated");
    const apClean = has("approved_cleanup") || cleaned;
    const prOpen = has("pr"), merged = F("pr_merged").value === "true", deployed = F("guard_deployed").value === "true";
    const tRes = mark("FEED_RESEND"), tRem = mark("REMEDIATE_BATCH"), tFeb = mark("FEB_CLOSE"), tClean = apTs("approved_cleanup");
    const breach = mlr != null && +mlr > 87;               // the scorecard itself, not "the resend command finished"
    const SPEC = ["dq", "trend", "res", "fin"], BN = {dq: "Data Quality", trend: "Trend", res: "Reserving", fin: "FinOps", fix: "Fix-it"};
    const names = bs => bs.map(b => BN[b]).join(bs.length > 2 ? ", " : " + ").replace(/, ([^,]*)$/, " + $1") + (bs.length > 1 ? " Bots" : " Bot");
    // the goal watch really woke the Chief of Staff Bot: a session the console agent opened for it after the event
    const alertedAt = lo => lo ? HO.h.some(x => x.from === "agent" && x.to === "cos" && x.at >= lo) : false;
    const toSp = real(tRes, tClean || tRem || tFeb, ["cos", ...SPEC]);   // the CoS and the specialists it briefed, before the approval
    const toDq = toSp.filter(x => x.from === "dq" || x.to === "dq");
    const briefDq = toDq.some(x => x.from === "cos"), alerted1 = alertedAt(tRes) || toSp.some(x => x.from === "cos");
    const cleanH = real(tClean, tFeb, ["cos", "dq"]);
    const fixH = HO.h.filter(x => x.from !== "agent" && x.at >= (tRes || 9e12) && x.at < (tFeb || 9e12) && (x.to === "fix" || x.from === "fix"));  // parallel track: from the resend
    const deploying = /^(in_progress|queued)/.test(F("deploy_run").value || "");
    // the Fix-it Bot really briefed (or started by the agent's safety net): a conversation for it since the resend
    const fixStarted = HO.h.some(x => x.to === "fix" && x.at >= (tRes || 9e12) && x.at < (tFeb || 9e12));
    // what the Data Quality Bot really found: its duplicate check writes dq_finding the moment it runs (the Jira key comes with the jira fact)
    let dqF = null; try { dqF = JSON.parse(F("dq_finding").value || "null"); } catch (e) {}
    const jkey = (F("jira").value || "").split(" ")[0];
    const dqFound = !!dqF || jira, dqWhat = dqF ? `${(+dqF.lines).toLocaleString("en-US")} duplicate claim lines (vendor resend ${dqF.batch})` : "duplicate claim lines";
    const others1 = [...new Set(toSp.filter(x => x.from === "cos" && x.to !== "dq").map(x => x.to))];
    // headline follows what the Data Quality Bot actually found (nothing is claimed before it reports)
    $("#lede-dup").textContent = dqFound
      ? `The Data Quality Bot found ${dqWhat}${jkey ? " and logged " + jkey : ""}: a data problem, not cost. The Data Steward approves the cleanup and the code owner the fix, in parallel.`
      : "MLR jumps overnight. The Chief of Staff Bot doesn't guess: it asks the Data Quality Bot whether this is a data problem or real cost, then fixes it with people in the loop.";
    flow($("#f-dup"), [
      {k: "sys", w: "Event", t: "Vendor resends September's claims file", h: null, actor: "snow", d: "The same file lands twice. Nobody has looked at it yet.", done: resent, active: running("feed_resend")},
      {k: "bot", w: "Chief of Staff Bot", t: "Gets the goal alert: MLR left the band",
       h: [...(alerted1 ? [["event", "snow", "cos"]] : []), ...hopsOf(toSp.filter(x => x.from === "cos"))],
       d: !alerted1 ? "MLR is out of the band. The goal watch on Snowflake is alerting the Chief of Staff Bot…"
         : !briefDq ? "Got the goal alert. It runs no analysis itself: it is deciding the next step…"
         : `It asked the Data Quality Bot “data problem or real cost?” before anyone prices anything${others1.length ? ", and briefed the " + names(others1) : ""}.`,
       done: briefDq || dqFound, active: resent && breach, link: ["Chief of Staff Bot's plan · Slack", url("slack_plan")]},
      {k: "bot", w: "Data Quality Bot", t: dqFound ? "Found " + dqWhat + (jkey ? ", logged " + jkey : "") : "Checks the claims data: data problem or real cost?",
       h: [...(briefDq ? [["act", "dq", "snow"]] : []), ...(dqFound ? [["act", "dq", "jira"]] : []), ...hopsOf(toDq.filter(x => x.from === "dq"))],
       d: dqFound ? `A data problem, not cost: the same lines were already loaded${dqF ? " by " + dqF.original : ""}. Recommends removing only the copies; the original file stays.`
         : "Checking the new claims in Snowflake for duplicate loads, late or bad feeds…",
       done: dqFound || dqDec || cleaned, active: briefDq, link: ["Data incident · Jira", url("jira")]},
      {k: "bot", w: "Fix-it Bot", t: "In parallel: opens a code fix so it can't happen again", h: [...hopsOf(fixH.filter(x => x.to === "fix")), ...(prOpen || fixStarted ? [["act", "fix", "gh"]] : []), ...hopsOf(fixH.filter(x => x.from === "fix"))],
       d: prOpen ? "The code change is open for review." : "Briefed by the Chief of Staff Bot with the root cause: it is writing an intake guard and a test, alongside the cleanup approval.", done: prOpen, active: fixStarted || prOpen, par: true, link: ["The code change · GitHub", url("pr")]},
      {k: "human", w: "Data Steward", h: ["ok", "ds", "cos"], ask: ["ask", "cos", "ds"], t: "Approves the cleanup" + (okAt("approved_cleanup") ? " · " + okAt("approved_cleanup") : ""),
       d: apClean ? "Approved in Slack. Only now does anything change." : dqDec ? "The Chief of Staff Bot asked in Slack; nothing changes until the Data Steward replies." : "The Chief of Staff Bot has the finding and is writing the request…",
       done: apClean, active: dqDec, human: true, link: ["Data Steward's approval · Slack", url("approved_cleanup") || url("slack_dq_decision")]},
      {k: "bot", w: "Data Quality Bot", t: "Cleans the data" + (cleaned ? `: MLR ${mlr != null ? "back to " + (+mlr).toFixed(1) + "%, " : ""}in band` : " (only the copies)"),
       h: [...hopsOf(cleanH.filter(x => x.from === "cos")), ...(tRem || cleanH.length || liveTo("dq", tClean) ? [["act", "dq", "snow"]] : []), ...hopsOf(cleanH.filter(x => x.from === "dq"))],
       d: cleaned ? "No pricing action needed." : tRem || cleanH.length ? "Quarantining the duplicate lines and rerunning the close in Snowflake…" : "The Chief of Staff Bot is passing the approval to the Data Quality Bot…",
       done: cleaned, active: apClean},
      {k: "human", w: "Code owner", t: "Reviews and approves the code change", h: ["ok", "co", "gh"], ask: ["ask", "fix", "co"], d: merged ? "Approved and merged in GitHub." : "Review requested on GitHub. A person signs off on every change before it ships.", done: merged, active: prOpen, par: !cleaned, human: true, link: ["Code owner's review · GitHub", url("pr")]},
      {k: "sys", w: "Release", t: "Ships the fix to production", h: ["act", "gh", "snow"], d: deployed ? "The same file would now be rejected." : "CI/CD is deploying the guarded intake to production…", done: deployed, active: merged && (deploying || deployed), link: ["Release to production · CI/CD", url("deploy_run")]},
    ]);
    if (resent) mlrSet("dup", mlr);
    chip("#s-dup", 0, url("slack_dq_decision")); chip("#s-dup", 1, url("jira")); chip("#s-dup", 2, url("pr")); chip("#s-dup", 3, url("deploy_run"));
    hotChip("#s-dup", !dqDec ? -1 : !cleaned ? 0 : !prOpen ? 1 : !merged ? 2 : !deployed ? 3 : -1);
    $("#h-dup").textContent = !resent ? "Start Scenario 1 on the previous screen." : !dqDec ? "The bots are working…" : !apClean ? "Waiting on the Data Steward's approval." : !cleaned ? "Approved. The Data Quality Bot is cleaning the data…" :
      !prOpen ? "Data fixed. The Fix-it Bot is finishing the code fix…" : !merged ? "Waiting on the code owner's review." : !deployed ? "Releasing the fix to production…" : "Fixed today, and protected for tomorrow.";
    $("#b-dup").hidden = !S.parts.p1.met;

    // 4 · provider spike
    const febDone = ev("FEB_CLOSE"), priced = S.options.length >= 1, optDec = has("slack_options_decision");
    const act = (F("ops_action_status").value || ""), accepted = ["ACCEPTED", "ENABLED"].includes(act);
    const active = F("ops_policy_status").value === "ACTIVE", monitored = F("monitoring").value === "on", epi = ev("FAST_FORWARD");
    const opt1 = S.options.find(o => o.OPTION_ID === "OPT-1") || {};
    // Part 1 is complete only when MLR is back in band, the fix is in production, the Chief of Staff Bot has posted its
    // Part 1 wrap-up and no demo bot is still mid-task. Scenario 2 waits for all four (the server enforces it too).
    let busyBots = []; try { busyBots = JSON.parse(F("bots_busy").value || "[]"); } catch (e) {}
    const p1Left = [!S.parts.p1.met && "MLR back in band", !deployed && "the fix released to production",
                    F("p1_wrap").value !== "true" && "the Chief of Staff Bot's Part 1 wrap-up", busyBots.length && busyBots.join(" and ") + " finishing"].filter(Boolean);
    const p1Done = !p1Left.length, p1Why = "Scenario 2 opens once Part 1 is complete. Waiting on: " + p1Left.join(", ") + ".";
    // the trickle-down, from the data: rolling MLR after the February close and each close since
    const hist = (S.mlr_history || []).filter(r => String(r.MONTH) >= "2027-01-01").map(r => (+r.MLR).toFixed(1) + "%");
    const traj = hist.length ? hist.join(" → ") : (mlr != null ? (+mlr).toFixed(1) + "%" : "");
    const inBand = mlr != null && +mlr >= 86 && +mlr <= 87;
    const apOpt = has("approved_options") || !!act;
    const spikeH = real(tFeb, apTs("approved_options") || 0, ["cos", "dq", "trend", "res", "fin"]);
    const dqH = spikeH.filter(x => x.from === "dq" || x.to === "dq");
    const pricH = spikeH.filter(x => ["trend", "res", "fin"].includes(x.to) || ["trend", "res", "fin"].includes(x.from));
    // answered: a new Data Quality -> Chief of Staff message, OR its in-thread reply, which leaves no new conversation but is
    // proven by the Chief of Staff briefing pricing (its rules allow that only after a clean verdict; run 2026-12-24)
    // the Trend Bot is often briefed together with the Data Quality Bot (run 2026-12-27 23:31), so only a brief to Reserving
    // (pricing, which its rules allow only after a clean verdict) counts as that proof, not any specialist's brief
    const dqClean = spikeH.some(x => x.from === "dq" && x.to === "cos") || pricH.some(x => x.from === "cos" && ["res", "fin"].includes(x.to)) || priced;
    const alerted2 = alertedAt(tFeb) || spikeH.some(x => x.from === "cos"), briefDq2 = dqH.some(x => x.from === "cos");
    // who really took part in pricing, in the order the Chief of Staff Bot briefed them (2026-12-27: the card named FinOps,
    // which was never used, and showed no Reserving hop while Reserving was pricing)
    const pricBots = [...new Set(pricH.filter(x => x.from === "cos").map(x => x.to))], pricLive = pricBots.filter(b => liveTo(b, tFeb));
    const replied = b => pricH.some(x => x.from === b);
    const optFloor = S.options.filter(o => o.BELOW_FLOOR_FLAG).length;
    const PRIC_DO = {trend: "finding the cost drivers in Snowflake", res: "building and pricing options in MLR points and dollars", fin: "checking the compute cost"};
    const pricNow = pricLive.length ? pricLive : pricBots.filter(b => !replied(b)).slice(-1);
    $("#title-spike").textContent = dqClean ? "A real cost spike, not bad data." : "A new month closes. MLR jumps again.";
    $("#lede-spike").textContent = dqClean
      ? "The Data Quality Bot found the February claims clean, so this is real cost. The Specialist Bots price the options, and the fix happens upstream, with the UM team, where the work really lives."
      : "Same question first: the Chief of Staff Bot asks the Data Quality Bot whether this is a data problem or real cost. Only then do the Specialist Bots price options, and the fix happens upstream, with the UM team, where the work really lives.";
    flow($("#f-spike"), [
      {k: "sys", w: "Event", t: "February close: new claims land for the month", h: null, actor: "snow", d: "New claims land for the month. Whether it is a data problem or real cost is for the Data Quality Bot to find out.", done: febDone, active: running("feb_close")},
      {k: "bot", w: "Chief of Staff Bot", t: "Gets the goal alert, asks the Data Quality Bot first",
       h: [...(alerted2 ? [["event", "snow", "cos"]] : []), ...hopsOf(dqH.filter(x => x.from === "cos")), ...(briefDq2 ? [["act", "dq", "snow"]] : []), ...hopsOf(dqH.filter(x => x.from === "dq")), ...(dqClean && briefDq2 && !dqH.some(x => x.from === "dq") ? [["reply", "dq", "cos"]] : [])],
       d: dqClean ? "The Data Quality Bot reports the February claims are clean, so this is real cost. Only then does pricing start."
         : briefDq2 ? "The Data Quality Bot is checking the February claims in Snowflake. Nobody prices options before it answers."
         : alerted2 ? "Got the goal alert. It is deciding the next step…" : "MLR is out of the band. The goal watch on Snowflake is alerting the Chief of Staff Bot…",
       done: dqClean, active: febDone && breach, link: ["Chief of Staff Bot's plan · Slack", url("slack_plan")]},
      {k: "bot", tk: "Specialist Bots", w: pricBots.length ? names(pricBots) : "Specialist Bots", t: priced ? `Priced ${S.options.length} option${S.options.length === 1 ? "" : "s"} in MLR points and dollars` : "Find the drivers, build and price options",
       // each hop when its real message lands; a bot's Snowflake work while it is briefed and has not reported back
       h: [...hopsOf(pricH.filter(x => x.from === "cos")), ...pricBots.filter(b => !replied(b) || (b === "res" && priced) || liveTo(b, tFeb)).map(b => ["act", b, "snow"]), ...hopsOf(pricH.filter(x => x.from !== "cos"))],
       d: priced ? `Best: ${opt1.NAME ? esc(opt1.NAME).toLowerCase() : S.options[0].NAME}${opt1.LANDING_MLR_FORWARD != null ? ", lands at " + (+opt1.LANDING_MLR_FORWARD).toFixed(1) + "%" : ""}${optFloor ? `. ${optFloor} would break the 85% floor, so ${optFloor === 1 ? "it is" : "they are"} refused` : ""}.`
         : pricNow.length ? `The ${names(pricNow)} ${pricNow.length > 1 ? "are" : "is"} ${pricNow.map(b => PRIC_DO[b] || "working").join(" and ")}…`
         : pricBots.length ? "Reported back to the Chief of Staff Bot, which is deciding the next step…" : "Waiting for the Chief of Staff Bot's brief.",
       done: priced && optDec, active: pricH.length > 0, par: !dqClean},   // runs alongside the data check when briefed together
      {k: "human", w: "Chief Actuary", h: ["ok", "ca", "cos"], ask: ["ask", "cos", "ca"], t: "Approves " + (opt1.NAME ? "the " + opt1.NAME.toLowerCase() + " option" : "the recommended option") + (okAt("approved_options") ? " · " + okAt("approved_options") : ""), d: "The Chief of Staff Bot brings her every option, priced. The decision stays with her.", done: apOpt, active: optDec, human: true, link: ["Chief Actuary's decision · Slack", url("approved_options") || url("slack_options_decision")]},
      {k: "bot", w: "Chief of Staff Bot", t: "Hands it to the UM team", h: ["act", "cos", "umapp"], d: "Upstream, where utilization management really runs.", done: !!act, active: apOpt},
      {k: "human", w: "UM Director", t: "Accepts the new policy", h: ["ok", "um", "umapp"], ask: ["ask", "umapp", "um"], d: "The UM Director makes the call, in the team's own system.", done: accepted, active: !!act, human: true, link: ["UM Director's decision · UM application", url("plan_ops_url")]},
      {k: "bot", w: "Chief of Staff Bot", t: "Activates the policy and sets up monitoring", h: ["act", "cos", "umapp", ["snow"]], d: "Savings are checked against plan, 40/75/90%, at every close.", done: active && monitored, active: accepted, link: ["Savings tracking · Slack", url("monitoring")]},
      {k: "sys", w: "Next three month-end closes", t: epi ? `MLR close by close: ${traj}` : "Savings come in over the next closes",
       h: ["event", "snow", "cos"], done: epi, active: monitored, sim: true,
       d: !epi ? "40% of plan in month one, 75% in month two, 90% after that."
          : inBand ? "Back in the band as the savings came in." : "Still above the band: the policy's savings have not shown up yet."},
    ]);
    if (febDone) mlrSet("spike", mlr);
    chip("#s-spike", 0, url("slack_options_decision")); chip("#s-spike", 1, act ? url("plan_ops_url") : null); chip("#s-spike", 3, url("monitoring"));   // the app address always exists: show it once OPT-1 is filed with the UM team
    ["#s-goal", "#s-dup", "#s-spike"].forEach(scr => sfLinks(scr, mlr));
    hotChip("#s-spike", !optDec ? -1 : !act ? 0 : !accepted ? 1 : !monitored ? -1 : 3);
    $("#b-spike").disabled = !S.gates.feb_close || running("feb_close") || !p1Done;
    $("#b-spike").hidden = febDone && !running("feb_close");
    $("#h-spike").textContent = !p1Done && !febDone ? p1Why : !febDone ? "Scenario 2: the February close." :
      !optDec ? (priced ? "Options priced. The Chief of Staff Bot is writing the decision…" : dqClean ? "The Specialist Bots are pricing options…" : "The bots are working…") : !apOpt ? "Waiting on the Chief Actuary's decision." : !act ? "Approved. The Chief of Staff Bot is handing it to the UM team…" : !accepted ? "Waiting on the UM Director's decision." :
      !monitored ? "Activating the policy and setting up monitoring…" : !epi ? "Policy live. MLR comes down as the savings arrive, close by close (simulated)." : inBand ? "Back in the band, close by close." : "Still above the band after three closes.";

    // "Live from the team": real posts (Slack) for this part of the story, since the presenter started it
    let feed = []; try { feed = JSON.parse(F("feed").value || "[]"); } catch (e) {}
    // the Enterprise Context read is not a Slack post, so it joins the feed from its own fact (Jeevan 2026-12-22)
    const md = mlrDef(), mdAt = md && md.read_at ? Date.parse(md.read_at) / 1000 : 0;
    if (mdAt) feed = [...feed, {ts: String(mdAt), kind: "bot", who: "Chief of Staff Bot · Enterprise Context",
      text: `Read “${md.term}” from the Business Ontology and ran its semantic view: ${(+md.mlr_pct).toFixed(2)}% at the ${md.close_month} close ($${md.incurred_m}M incurred incl. $${md.ibnr_m}M IBNR on $${md.premium_m}M premium).`}].sort((a, b) => +a.ts - +b.ts);
    const ms = t => t ? t * 1000 : 0;
    const since = {"s-goal": 1, "s-live": 1, "s-dup": ms(tRes) || +ss.getItem("gdx.t.feed_resend") || 0,
                   "s-spike": ms(tFeb) || +ss.getItem("gdx.t.feb_close") || 0};
    const until = {"s-goal": ms(tRes) || 9e15, "s-live": ms(tRes) || 9e15, "s-dup": ms(tFeb) || 9e15, "s-spike": 9e15};
    $$(".feed").forEach(box => {
      const id = box.dataset.feed, from = since[id] / 1000 - 5, to = until[id] / 1000;
      const items = since[id] ? feed.filter(x => +x.ts >= from && +x.ts < to) : [];   // nothing yet beats another part's posts
      const shown = items.slice(-8).reverse(), last = shown.length ? shown[0].ts : null;   // newest first, in view
      box.querySelector(".fd-empty").hidden = shown.length > 0;
      const ol = box.querySelector(".fd"), key = shown.map(x => x.ts).join();
      if (ol.dataset.key === key) return;
      ol.dataset.key = key;
      ol.innerHTML = shown.map(x => `<li class="k-${x.kind}${x.ts === last ? " new" : ""}"><span class="tm">${new Date(+x.ts * 1000).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit"})}</span><b>${esc(x.who)}</b>${esc(x.text)}</li>`).join("");
      ol.scrollTop = 0;
    });

    // "What's happening now" bar: the one thing the presenter needs to know, from live state
    const nowSet = (kind, who, what, link) => {
      const l = NOWT[NOWT.length - 1]; if (!l || l.who !== who || l.what !== what) { NOWT.push({t: Date.now(), who, what}); if (NOWT.length > 2000) NOWT.shift(); }
      const n = $("#now"); n.className = "now " + kind; $("#nowwho").textContent = who; $("#nowwhat").textContent = what;
      const a = $("#nowlink"); a.hidden = !link; if (link) a.href = link;
    };
    // Who is working right now and for how long, from the bots' own turn logs (2026-12-24: the bar said what the step
    // waits on, never which bot was mid-turn), plus how old the live facts are, marked stale past the server's limit.
    let botsNow = []; try { botsNow = JSON.parse(F("bots_now").value || "[]"); } catch (e) {}
    const nb = $("#nowbot"), nf = $("#nowfresh");
    nb.hidden = true;   // no per-bot task chips on screen (Jeevan 2026-12-24); bots_now is still collected for debugging and timings
    if (!nb.hidden) nb.innerHTML = botsNow.sort((a, b) => a.since - b.since).slice(0, 3).map(x => `<span><b>${esc(x.name.replace(/ Bot$/, ""))}</b> ${esc(x.topic)} · ${tmFmt(Date.now() - x.since * 1000)}</span>`).join("");
    const fa = S.agent.facts_age_s;
    // only speak up when something is really behind (Jeevan 2026-12-24: no routine "live · updated 19s ago" on screen)
    nf.hidden = true;   // never shown on screen (Jeevan 2026-12-27: remove "bot activity last checked ..."); real outages still show via net_down / "Demo offline"
    nf.className = "now-fresh" + (S.agent.facts_stale ? " stale" : "");
    // say WHAT is behind and why it matters, not just "Stale" (2026-12-24: confusing right after a reset)
    const SRC = {slack_links: "Slack", bots_now: "bot activity", bots_busy: "bot activity", handoffs: "bot hand-offs"};
    const what = SRC[S.agent.stale_src] || "live data";
    nf.textContent = S.agent.facts_stale ? `${what} last checked ${tmFmt(fa * 1000)} ago` : "live · updated " + tmFmt(fa * 1000) + " ago";
    nf.title = S.agent.facts_stale
      ? `The laptop helper hasn't refreshed ${what} for ${tmFmt(fa * 1000)}. Usually it is restarting or the network dropped; it catches up by itself. If it stays like this for minutes, restart the console agent.`
      : "Every live source (Slack, bot activity, hand-offs) refreshed in the last 20 seconds.";
    const netDown = +F("net_down").value || 0;
    if (netDown && !resetting()) nowSet("off", "Connection lost", `The laptop can't reach Slack, Jira or GitHub (since ${new Date(netDown * 1000).toLocaleTimeString([], {hour: "2-digit", minute: "2-digit"})}). The bots pick up where they left off when it's back.`);
    else if (!S.agent.alive) nowSet("off", "Demo offline", "The laptop helper isn't running, so nothing will move. Start it before presenting.");
    else if (resetting()) nowSet("busy", "Resetting", "Putting the whole demo back to the start…");
    else if (!handed) nowSet("press", "Your move", "Play the meeting, then press “What happens when we become a goal-driven enterprise?”");
    else if (!proposed && !mlrDef() && (has("mlr_reading") || has("slack_kickoff"))) nowSet("bots", "Chief of Staff Bot → Enterprise Context", "is asking how MLR is defined: the Business Ontology metric and the semantic view behind it…");
    else if (!proposed && mlrDef()) nowSet("bots", "Chief of Staff Bot", `read the governed ${mlrDef().term} from Enterprise Context (${(+mlrDef().mlr_pct).toFixed(2)}% at the ${mlrDef().close_month} close) and is writing the goal…`);
    else if (!proposed) nowSet("bots", "Chief of Staff Bot", "is reading the meeting and writing the goal…");
    else if (!apGoal) nowSet("human", `Waiting on the ${owner()}`, "to approve the goal (via Slack" + (gp() ? ", " + gp().channel_name : "") + ")", url("slack_proposals"));
    else if (!goalsLive) nowSet("bots", `${owner()} approved at ` + okAt("approved_goal"), "The Chief of Staff Bot is making the goal live…", url("approved_goal"));
    else if (!resent && !running("feed_resend")) nowSet("press", "Your move", "The goal is live. Start Scenario 1: the vendor resends a claims file.");
    else if (!breach && !dqDec) nowSet("bots", "Simulated", "The vendor's file is loading…");
    else if (!alerted1 && !dqFound && !dqDec) nowSet("bots", "Goal watch", `MLR left the band (${(+mlr).toFixed(1)}%). The goal watch is alerting the Chief of Staff Bot…`);
    else if (!briefDq && !dqFound && !dqDec) nowSet("bots", "Chief of Staff Bot", `got the goal alert (MLR ${(+mlr).toFixed(1)}%, out of band) and is deciding the next step…`, url("slack_plan"));
    else if (!dqFound && !dqDec) nowSet("bots", "Data Quality Bot", "was asked “data problem or real cost?” and is checking the new claims in Snowflake…", url("slack_plan"));
    else if (!dqDec) nowSet("bots", "Chief of Staff Bot", `has the Data Quality Bot's finding (${dqWhat}${jkey ? ", " + jkey : ""}) and is asking the Data Steward to approve the cleanup…`, url(jira ? "jira" : "slack_plan"));
    else if (!apClean) nowSet("human", "Waiting on the Data Steward", prOpen ? "to approve the cleanup (via Slack). In parallel, the code fix is ready for review." : fixStarted ? "to approve the cleanup (via Slack). In parallel, the Fix-it Bot is preparing the code fix…" : "to approve the cleanup (via Slack).", url("slack_dq_decision"));
    else if (!cleaned) nowSet("bots", "Data Steward approved" + (okAt("approved_cleanup") ? " at " + okAt("approved_cleanup") : ""), tRem || cleanH.length ? "The Data Quality Bot is cleaning the data…" : "The Chief of Staff Bot is passing the approval to the Data Quality Bot…", url("approved_cleanup"));
    else if (!prOpen && !fixStarted) nowSet("bots", "Chief of Staff Bot", "is briefing the Fix-it Bot on the code fix…");
    else if (!prOpen) nowSet("bots", "Fix-it Bot", "is preparing a code fix so it can't happen again…");
    else if (!merged) nowSet("human", "Waiting on the code owner", "to review and approve the code change (via GitHub)", url("pr"));
    else if (!deployed && deploying) nowSet("bots", "Release", "is shipping the fix to production…", url("deploy_run"));
    else if (!deployed) nowSet("off", "Release not started", "The fix is merged, but no release to production is running yet.", url("pr"));
    else if (!febDone && !running("feb_close") && !p1Done) nowSet("bots", "Finishing Part 1", p1Why);
    else if (!febDone && !running("feb_close")) nowSet("press", "Your move", "Scenario 1 is fixed and protected. Start Scenario 2: the February close.");
    else if (!breach && !optDec) nowSet("bots", "Simulated", "The February close is loading…");
    else if (!dqClean && !optDec && !alerted2) nowSet("bots", "Goal watch", `MLR left the band again (${(+mlr).toFixed(1)}%). The goal watch is alerting the Chief of Staff Bot…`);
    else if (!dqClean && !optDec && !briefDq2) nowSet("bots", "Chief of Staff Bot", `got the goal alert (MLR ${(+mlr).toFixed(1)}%) and is deciding the next step…`, url("slack_plan"));
    else if (!dqClean && !optDec) nowSet("bots", "Data Quality Bot", "is checking the February claims data. Pricing waits for it…" + (pricNow.length ? ` In parallel, the ${names(pricNow)} ${pricNow.length > 1 ? "are" : "is"} ${pricNow.map(b => PRIC_DO[b] || "working").join(" and ")}.` : ""), url("slack_plan"));
    else if (!optDec && !pricH.some(x => x.from === "cos")) nowSet("bots", "Chief of Staff Bot", "The data is clean, so this is real cost: it is deciding who prices the options…", url("slack_plan"));
    else if (!optDec && priced) nowSet("bots", "Chief of Staff Bot", `has ${S.options.length} priced option${S.options.length === 1 ? "" : "s"} from the Reserving Bot and is writing the decision for the Chief Actuary…`, url("slack_plan"));
    else if (!optDec && pricNow.length) nowSet("bots", names(pricNow), `${pricNow.length > 1 ? "are" : "is"} ${pricNow.map(b => PRIC_DO[b] || "working").join(" and ")}…`, url("slack_plan"));
    else if (!optDec) nowSet("bots", "Chief of Staff Bot", `heard back from the ${names(pricBots)} and is deciding the next step…`, url("slack_plan"));
    else if (!apOpt) nowSet("human", "Waiting on the Chief Actuary", "to decide on the options (via Slack)", url("slack_options_decision"));
    else if (!act) nowSet("bots", "Chief Actuary approved at " + okAt("approved_options"), "The Chief of Staff Bot is handing it to the UM team…", url("approved_options"));
    else if (!accepted) nowSet("human", "Waiting on the UM Director", "to accept the new policy (via the UM application)", url("plan_ops_url"));
    else if (!monitored) nowSet("bots", "Chief of Staff Bot", "is activating the policy and setting up monitoring…");
    else if (!epi) nowSet("bots", "Policy live", "MLR is still out of band: savings come in over the next month-end closes (simulated, fast-forwarding three)…");
    else if (!inBand) nowSet("off", "Still above the band", `Three closes on, MLR is ${(+mlr).toFixed(1)}% (${traj}): the policy's savings have not shown up yet.`);
    else nowSet("ok", "Back in the band", `Three closes on, MLR is ${(+mlr).toFixed(1)}% (${traj}): the savings came in as planned.`);
    renderVeil();

    // header step markers
    const doneScr = [handed, goalsLive, goalsLive, S.parts.p1.met, epi, false];
    if (epi && mlr != null) $("#loopout").textContent = inBand
      ? `Three month-end closes later (simulated), MLR is back at ${(+mlr).toFixed(1)}%: ${traj}.`
      : `Three month-end closes later (simulated), MLR is ${(+mlr).toFixed(1)}%, still above the band: ${traj}.`;
    // the status bar follows the live action; if that is on another screen, offer to jump there
    const liveScr = resetting() || !$("#veil").hidden ? 0 : !handed ? 0 : !goalsLive ? 1 : !resent && !running("feed_resend") ? 2 : !p1Done && !febDone ? 3 : !epi ? 4 : 5;
    const go = $("#nowgo"); go.hidden = resetting() || !$("#veil").hidden || liveScr === cur;
    if (!go.hidden) { go.textContent = `Go to ${SCR[liveScr].dataset.title} →`; go.onclick = () => show(liveScr); }
    [...$("#steps").children].forEach((b, k) => b.classList.toggle("done", doneScr[k] && k !== cur));
  }

  // reset panel: up from the click until the real reset command finishes; ticks are timed estimates
  let resetAt = +(ss.getItem("gdx.resetAt") || 0), resetId = +(ss.getItem("gdx.resetId") || 0),
      resetFloor = +(ss.getItem("gdx.resetFloor") || 1e12);
  const resetting = () => !!resetAt || running("reset");
  function renderVeil() {
    // the reset command this click started (fallback: the newest reset, if the id never came back)
    const cmd = S && (resetId ? S.commands.find(c => +c.CMD_ID === resetId)
                              : S.commands.find(c => c.CMD === "reset" && +c.CMD_ID > resetFloor));
    if (resetAt && cmd && ["DONE", "FAILED", "EXPIRED"].includes(cmd.STATUS)) {
      const ok = cmd.STATUS === "DONE";
      resetAt = 0; resetId = 0; ss.removeItem("gdx.resetAt"); ss.removeItem("gdx.resetId");
      $("#veil").hidden = true; toast(ok ? "Reset complete. Everything is back at the start." : "Reset finished with a problem. Check the backup console.", 6000);
      show(0); return;
    }
    // the click never became a reset (no command row 30 s on, e.g. the laptop helper was restarting): say so, don't spin forever
    if (resetAt && !cmd && S && Date.now() - resetAt > 30000 && !S.commands.some(c => c.CMD === "reset" && ["PENDING", "RUNNING"].includes(c.STATUS))) {
      resetAt = 0; resetId = 0; ss.removeItem("gdx.resetAt"); ss.removeItem("gdx.resetId");
      $("#veil").hidden = true; toast("The reset didn't start. Check the Live light, then press Reset again.", 8000); return;
    }
    const other = S && S.commands.find(c => c.CMD === "reset" && ["PENDING", "RUNNING"].includes(c.STATUS));
    if (!resetAt && other) {   // started from another window (or the test): follow that reset here too
      resetId = +other.CMD_ID; resetAt = Date.now();   // the command's timestamp is in the account's zone: time from first sight
      ss.setItem("gdx.resetAt", resetAt); ss.setItem("gdx.resetId", resetId);
    }
    $("#veil").hidden = !resetAt;
    if (!resetAt) return;
    const sec = (Date.now() - resetAt) / 1000;
    // real progress from the reset itself (fact reset_progress); timed estimate only until the first report arrives
    let prog = null; try { prog = JSON.parse(F("reset_progress").value || "null"); } catch (e) {}
    const ROWS = [["quiesce"], ["sim"], ["ops", "slack"], ["jira", "v1.2", "drive", "tasks"], ["goals", "watcher", "console", "brains"], ["verify"]];
    // only this reset's own report counts: an older, all-green report must not show while this one runs (2026-12-21).
    // (A "has verify while running = stale" guard used to sit here; it also wiped THIS reset's rows the moment its
    // verify step started, so the screen looked like the reset restarted at ~30 s. Removed 2026-12-22.)
    if (prog && (!prog._at || Date.parse(prog._at) < resetAt - 15000)) prog = null;
    if (prog && Object.keys(prog).length) {
      const RANK = {"": 0, on: 1, ok: 2, err: 2}, key = "gdx.rsmax." + resetId, best = JSON.parse(ss.getItem(key) || "{}");
      $$("#rs li").forEach((li, i) => {
        const st = ROWS[i].map(n => prog[n]).filter(Boolean);
        let c = st.length === ROWS[i].length && st.every(x => x === "done") ? "ok" : st.includes("error") ? "err" : st.includes("running") || st.includes("done") ? "on" : "";
        if (RANK[best[i] || ""] > RANK[c]) c = best[i];   // forward only: a late, older progress write must not undo a row
        best[i] = c; li.className = c;
      });
      ss.setItem(key, JSON.stringify(best));
    } else $$("#rs li").forEach((li, i) => { li.className = i === 0 ? "on" : ""; });   // no report yet: only the first row is under way (a timed guess ran ahead of the real reset, 2026-12-21)
    $("#rst").textContent = `${Math.floor(sec / 60)}:${String(Math.floor(sec % 60)).padStart(2, "0")} elapsed`;
  }
  setInterval(() => { if (resetAt) renderVeil(); }, 1000);

  async function refresh() {
    try {
      const r = await fetch("/api/state", {cache: "no-store"});
      if (!r.ok) throw new Error();
      S = await r.json();
      // a new console version went live: reload once (screen, theme and progress are kept in session/local storage)
      if (S.build && window._gdBuild && S.build !== window._gdBuild) { location.reload(); return; }
      window._gdBuild = window._gdBuild || S.build;
      render();
    } catch (e) { const l = $("#live"); l.classList.add("off"); l.querySelector("span").textContent = "Offline"; }
  }

  setTheme(localStorage.getItem("gdx.theme.v2") || "dark"); fsLabel();   // dark by default (Jeevan 2026-12-24); new key so an old "light" choice does not stick
  show(cur);
  refresh(); setInterval(refresh, 2000);
  window.gdx = {state: () => S, show, trace: since => TRACE.filter(x => !since || x.t >= since), now: since => NOWT.filter(x => !since || x.t >= since)};
})();
