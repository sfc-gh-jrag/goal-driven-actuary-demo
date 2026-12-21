(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const STORY = window.GD_STORY, PARTS = window.GD_PARTS;
  const ss = sessionStorage;
  let S = null, notesWin = null;
  let idx = +(ss.getItem("gd.idx") || 0), follow = ss.getItem("gd.follow") !== "0";
  const chan = new BroadcastChannel("gd-console-notes");

  // ---------- theme (light by default) ----------
  const setTheme = t => {
    document.documentElement.dataset.theme = t; localStorage.setItem("gd.theme", t);
    $("#theme").textContent = t === "dark" ? "☀ Light" : "☾ Dark"; sync();
  };
  $("#theme").onclick = () => setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");

  // ---------- tabs: hide, never unmount ----------
  const showTab = t => {
    $$(".tabs button").forEach(b => b.classList.toggle("on", b.dataset.tab === t));
    $$(".pane").forEach(p => (p.hidden = p.dataset.pane !== t));
    ss.setItem("gd.tab", t);
  };
  $$(".tabs button").forEach(b => (b.onclick = () => { showTab(b.dataset.tab); if (S && b.dataset.tab === "goals") renderGoals(); }));
  window.addEventListener("resize", () => S && renderGoals());
  $("#evfilter").value = ss.getItem("gd.filter") || "";
  $("#evfilter").oninput = e => { ss.setItem("gd.filter", e.target.value); renderEvents(); };
  $$(".pane").forEach(p => p.addEventListener("scroll", () => ss.setItem("gd.scroll." + p.dataset.pane, p.scrollTop)));
  $("#override").checked = ss.getItem("gd.override") === "1";
  $("#override").onchange = e => { ss.setItem("gd.override", e.target.checked ? "1" : "0"); renderButtons(); };

  // ---------- narrative ----------
  const stepIndex = (part, key) => Math.max(0, STORY.findIndex(s => s.part === part && s.key === key));
  const setIdx = i => {
    idx = Math.min(STORY.length - 1, Math.max(0, i));
    follow = !!S && idx === stepIndex(S.current.part, S.current.step);  // browsing away from the live step pauses follow
    ss.setItem("gd.idx", idx); ss.setItem("gd.follow", follow ? "1" : "0"); renderNarr(); sync();
  };
  $("#nprev").onclick = () => setIdx(idx - 1);
  $("#nnext").onclick = () => setIdx(idx + 1);
  $("#nfollow").onclick = () => { follow = true; ss.setItem("gd.follow", "1"); if (S) idx = stepIndex(S.current.part, S.current.step); renderNarr(); sync(); };
  document.addEventListener("keydown", e => {
    if (e.target.tagName === "INPUT") return;
    if (e.key === "ArrowRight") setIdx(idx + 1);
    if (e.key === "ArrowLeft") setIdx(idx - 1);
    if (e.key.toLowerCase() === "p") popout();
  });
  function renderNarr() {
    const s = STORY[idx];
    $("#npart").textContent = PARTS[s.part]; $("#ntitle").textContent = s.title; $("#ntime").textContent = "~" + s.time;
    $("#nsay").textContent = "“" + s.say + "”"; $("#nshow").textContent = "Show: " + s.show;
    $("#npos").textContent = `${idx + 1}/${STORY.length}`; $("#nfollow").classList.toggle("on", follow);
  }

  // ---------- presenter notes window (two-way sync) ----------
  function sync() {
    chan.postMessage({ type: "state", idx, follow, theme: document.documentElement.dataset.theme,
      live: S ? stepIndex(S.current.part, S.current.step) : null, sim: S && S.sim });
  }
  chan.onmessage = e => {
    const m = e.data || {};
    if (m.type === "hello") sync();
    if (m.type === "nav") setIdx(m.idx);
    if (m.type === "follow") $("#nfollow").click();
  };
  function popout() {
    notesWin = window.open("/notes", "gd-talktrack", "width=540,height=780");
    if (!notesWin) return toast("Pop-ups are blocked: allow pop-ups for this site to open the presenter notes.");
    setTimeout(sync, 400);
  }
  $("#popout").onclick = popout;
  window.addEventListener("beforeunload", () => { try { notesWin && notesWin.close(); } catch (_) {} chan.postMessage({ type: "bye" }); });

  // ---------- commands ----------
  const toast = (t, ms = 6000) => { const el = $("#toast"); el.textContent = t; el.hidden = false; clearTimeout(toast.t); toast.t = setTimeout(() => (el.hidden = true), ms); };
  async function send(cmd, extra = {}) {
    const r = await fetch("/api/cmd", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ cmd, override: $("#override").checked, ...extra }) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) return toast(j.detail || "Command refused");
    toast(j.runner === "AGENT" ? `Queued for the laptop agent (#${j.cmd_id})` : `Running in Snowflake (#${j.cmd_id})`);
    refresh();
  }
  $$(".act, #handoff").forEach(b => (b.onclick = () => {
    const c = b.dataset.cmd;
    if (c === "reset" && !confirm("Reset the whole demo to Day 0? (Snowflake, Plan Ops + mirror, Slack, Jira, PR, goals)")) return;
    send(c, c === "play_meeting" ? { mode: "notes" } : {});
  }));

  // ---------- meeting-notes card (static, MEETING_NOTES_SPEC.md) ----------
  const M = window.GD_MEETING;
  $("#mntitle").textContent = M.title; $("#mnatt").textContent = "Attendees: " + M.attendees + " · illustrative demo, synthetic data";
  $("#mnlines").innerHTML = M.lines.map(l => `<li><span class="mn-n">${l.n}</span><div><b>${l.who}</b><q>${l.line}</q></div><span class="mn-t">${l.trace}</span></li>`).join("");
  $("#mnsum").textContent = M.summary;

  // ---------- render ----------
  const fmt = (v, d = 2) => (v == null ? "–" : (+v).toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d }));
  const esc = t => String(t ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const WHO = { 1: "Chief Actuary · G1" };
  function renderGoals() {
    $("#goals").innerHTML = S.scorecard.map(g => {
      const unit = g.ORD === 2 ? "$" : "", pct = g.ORD === 2 ? "" : "%";
      return `<div class="g ${g.STATUS}" data-ord="${g.ORD}"><div class="who">${WHO[g.ORD]}</div><div class="m">${esc(g.METRIC)}</div>
        <div class="v">${unit}${fmt(g.VALUE)}${pct}</div><div class="t">target ${esc(g.TARGET)}</div>
        <div class="st ${g.STATUS}">${g.STATUS.replace("_", " ")}</div><div class="rs" title="${esc(g.REASON)}">${esc(g.REASON)}</div></div>`;
    }).join("");
    const svg = $("#mlrchart"), bb = svg.getBoundingClientRect(), W = Math.max(320, Math.round(bb.width) || 600), H = Math.max(120, Math.round(bb.height) || 170);
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    const h = S.mlr_history || [], lo = 84.5, hi = Math.max(89.5, ...h.map(p => +p.MLR + 0.4)), x = i => 30 + i * (W - 50) / Math.max(1, h.length - 1), y = v => H - 18 - (v - lo) / (hi - lo) * (H - 30);
    const band = `<rect x="30" width="${W - 50}" y="${y(87)}" height="${y(86) - y(87)}" fill="var(--ok)" opacity=".12"/>`;
    const lines = [[85, "var(--bad)", "floor 85"], [85.5, "var(--risk)", "85.5"], [87, "var(--ok)", "87"], [86, "var(--ok)", "86"]]
      .map(([v, c, t]) => `<line x1="30" x2="${W - 20}" y1="${y(v)}" y2="${y(v)}" stroke="${c}" stroke-dasharray="4 4" stroke-width="1"/><text x="2" y="${y(v) + 4}" font-size="10" fill="var(--mut)">${t}</text>`).join("");
    const pts = h.map((p, i) => `${x(i)},${y(+p.MLR)}`).join(" ");
    const dots = h.map((p, i) => `<circle cx="${x(i)}" cy="${y(+p.MLR)}" r="3.5" fill="var(--acc)"/><text x="${x(i)}" y="${H - 3}" font-size="10" text-anchor="middle" fill="var(--mut)">${String(p.MONTH).slice(2, 7)}</text><text x="${x(i)}" y="${y(+p.MLR) - 7}" font-size="10" text-anchor="middle" fill="var(--ink)">${(+p.MLR).toFixed(2)}</text>`).join("");
    $("#mlrchart").innerHTML = band + lines + `<polyline points="${pts}" fill="none" stroke="var(--acc)" stroke-width="2.5"/>` + dots;
  }
  function renderOptions() {
    $("#opttbl tbody").innerHTML = S.options.length ? S.options.map(o => `<tr><td>${o.OPTION_ID} ${esc(o.NAME)}</td><td class="n">${fmt(o.MLR_IMPACT_PTS)}</td>
      <td class="n">${fmt(o.LANDING_MLR_FORWARD)}%</td><td class="n">$${fmt(o.ANNUAL_SAVINGS_USD / 1e6, 1)}M</td>
      <td>${o.BELOW_FLOOR_FLAG ? '<span class="pill bad">below 85%</span>' : (+o.LANDING_MLR_FORWARD < 85.5 ? '<span class="pill risk">under 85.5</span>' : '<span class="pill ok">ok</span>')}</td><td>${o.STATUS}</td></tr>`).join("")
      : `<tr><td colspan="6" class="muted">No options yet: they are priced after the February close.</td></tr>`;
    $("#pipetbl tbody").innerHTML = S.pipeline.length ? S.pipeline.map(p => `<tr><td>${p.OPTION_ID}</td><td>${p.ACTION_STATUS || "–"}</td><td>${esc(p.DECIDED_BY || "–")}</td>
      <td>${p.POLICY_STATUS ? `<span class="pill ${p.POLICY_STATUS === "ACTIVE" ? "ok" : ""}">${p.POLICY_STATUS}</span>` : "–"}</td><td>${esc(p.ENABLED_BY_AGENT || "–")}</td><td>${p.OPTION_STATUS || "–"}</td></tr>`).join("")
      : `<tr><td colspan="6" class="muted">Nothing in Plan Operations yet.</td></tr>`;
  }
  function renderMonitor() {
    const m = S.monitor;
    $("#monempty").hidden = m.length > 0;
    $("#montbl tbody").innerHTML = m.map(r => `<tr><td>${String(r.SERVICE_MONTH).slice(0, 7)}</td><td class="n">${r.RAMP_MONTH}</td><td class="n">${Math.round(r.EXPECTED_RAMP_PCT * 100)}%</td>
      <td class="n">${r.REALIZED_RAMP_PCT == null ? "–" : Math.round(r.REALIZED_RAMP_PCT * 100) + "%"}</td><td class="n">$${fmt(r.EXPECTED_USD, 0)}</td><td class="n">$${fmt(r.REALIZED_USD, 0)}</td>
      <td><span class="pill ${r.STATUS === "on_plan" ? "ok" : "risk"}">${r.STATUS.replace("_", " ")}</span></td></tr>`).join("");
  }
  function renderEvents() {
    if (!S) return;
    const f = ($("#evfilter").value || "").toLowerCase();
    $("#events").innerHTML = S.events.filter(e => !f || (e.EVENT_TYPE + " " + e.DETAIL).toLowerCase().includes(f))
      .map(e => `<li><span class="ts">#${e.EVENT_ID} ${String(e.EVENT_TS).slice(11, 19)}</span><b>${e.EVENT_TYPE}</b> ${esc(e.DETAIL)}</li>`).join("");
  }
  function renderTracker() {
    $("#parts").innerHTML = Object.entries(S.parts).map(([k, p]) => `<div class="part" data-part="${k}"><div class="ph"><span>${PARTS[k]}</span>
      <span class="met ${p.met ? "yes" : ""}">${p.met ? "goal met" : "open"}</span></div>
      ${p.steps.map(s => `<div class="stp ${s.state}" data-step="${s.key}"><span class="d"></span>${esc(s.label)}</div>`).join("")}</div>`).join("");
    const F = S.facts, L = (k, t) => F[k] && F[k].url ? `<li><a href="${esc(F[k].url)}" target="_blank" rel="noopener">${t}${F[k].value && k !== "plan_ops_url" ? " · " + esc(F[k].value) : ""}</a></li>` : `<li class="off">${t}</li>`;
    $("#links").innerHTML = [L("slack_kickoff", "Slack · [Kickoff]"), L("slack_proposals", "Slack · goal proposals"), L("slack_plan", "Slack · CoS plan"),
      L("jira", "Jira data incident"), L("slack_dq_decision", "Slack · remediation [Decision]"), L("pr", "GitHub PR"), L("deploy_run", "Gated PROD deploy"),
      L("slack_options_decision", "Slack · options [Decision]"), L("plan_ops_url", "Plan Operations (UM)"), L("monitoring", "Monitoring post"), L("review_draft", "Next review update")].join("");
  }
  const LABEL = { play_meeting: "meeting", feed_resend: "resend", merge_pr: "merge PR", feb_close: "Feb close", fast_forward: "fast-forward", reset: "reset" };
  function renderButtons() {
    const ovr = $("#override").checked;
    $$(".act").forEach(b => {
      const c = b.dataset.cmd, run = S.pending.includes(c);
      b.disabled = run || !(S.gates[c] || (ovr && c !== "reset"));
      b.classList.toggle("running", run);
      if (c === "reset") b.disabled = run;
    });
    const h = $("#handoff"), run = S.pending.includes("play_meeting");
    h.disabled = run || !(S.gates.play_meeting || ovr); h.classList.toggle("running", run);
    h.textContent = run ? "Chief of Staff is reading the notes…" : (S.gates.play_meeting ? "Hand to Chief of Staff" : "Handed to Chief of Staff");
    // Approvals happen only in #demo-gd-chief-actuary: show the wait and a deep link, never an approve button.
    const pr = S.facts.slack_proposals, live = +((S.facts.goals_live || {}).value || 0) >= 1, w = $("#mnwait");
    w.hidden = !pr && !live;
    w.innerHTML = live ? '<span class="pill ok">Goal live</span> The Chief Actuary confirmed in #demo-gd-chief-actuary.'
      : `<span class="pill risk">Waiting for approval in #demo-gd-chief-actuary</span> ${pr && pr.url ? `<a href="${esc(pr.url)}" target="_blank" rel="noopener">Open the goal proposal</a>` : ""}`;
    $("#cmdlog").innerHTML = S.commands.map(c => `<li><span class="s ${c.STATUS}">${c.STATUS}</span><span>${LABEL[c.CMD] || c.CMD}</span><span class="r" title="${esc(c.RESULT)}">${esc(c.RESULT || "")}</span></li>`).join("");
  }
  function renderUp() {
    const w = S.waiting, el = $("#up");
    el.hidden = !w; if (!w) return;
    el.className = "up " + w.kind;
    $("#upk").textContent = { human: "Waiting on", bots: "", press: "", done: "" }[w.kind] || "";
    $("#upwho").textContent = w.who; $("#upwhat").textContent = (w.where ? `${w.what} · in ${w.where}` : w.what);
    const a = $("#upurl"); a.hidden = !w.url; if (w.url) a.href = w.url;
  }
  function render() {
    $("#simdate").textContent = `Sim ${S.sim.CURRENT_SIM_DATE} · data ${String(S.sim.DATA_MONTH).slice(0, 7)}`;
    const a = $("#agent"); a.textContent = S.agent.alive ? "Agent live" : "Agent offline"; a.className = "chip " + (S.agent.alive ? "ok" : "bad");
    renderGoals(); renderOptions(); renderMonitor(); renderEvents(); renderTracker(); renderButtons(); renderUp();
    if (follow) idx = stepIndex(S.current.part, S.current.step);
    renderNarr(); sync();
  }
  async function refresh() {
    try {
      const r = await fetch("/api/state", { cache: "no-store" });
      if (!r.ok) throw new Error((await r.json()).detail);
      S = await r.json(); render();
    } catch (e) { toast("Status unavailable: " + e.message, 4000); }
  }

  setTheme(localStorage.getItem("gd.theme") || "light");
  showTab(ss.getItem("gd.tab") || "meeting");
  renderNarr();
  refresh().then(() => $$(".pane").forEach(p => (p.scrollTop = +(ss.getItem("gd.scroll." + p.dataset.pane) || 0))));
  setInterval(refresh, 3000);
  window.gdConsole = { show: setIdx, state: () => S };
})();
