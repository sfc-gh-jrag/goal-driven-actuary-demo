// Cancel in-flight turns of the six GD_ demo bots through the SnowBots AHP websocket (same call as the UI's Stop button).
//   node ops/cancel_bot_turns.mjs [--dry-run]
// Prints one JSON line: {"checked": n, "busy": [...], "cancelled": [...], "errors": [...]}
const BASE = process.env.SNOWBOTS_URL || "http://localhost:8787";
const BOTS = ["gd-demo-chief-of-staff", "gd-data-quality-lineage", "gd-trend-analyst", "gd-reserving", "gd-finops", "gd-fixit-engineer"];
const DRY = process.argv.includes("--dry-run");
const RECENT_MS = 6 * 3600 * 1000; // only chats touched in the last 6 h can still be running

const chats = new Map();
for (const bot of BOTS) {
  const r = await fetch(`${BASE}/sessions?botId=${bot}`);
  for (const s of ((await r.json()).sessions || []).filter((x) => x.personaId === bot)) {
    if (s.chatUri && (s.lastAt || 0) > Date.now() - RECENT_MS) chats.set(s.chatUri, { bot, title: (s.title || "").slice(0, 60) });
  }
}

const ws = new WebSocket(BASE.replace(/^http/, "ws") + "/ahp");
let next = 1;
const pending = new Map();
ws.onmessage = (ev) => {
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) { const p = pending.get(m.id); pending.delete(m.id); m.error ? p.reject(new Error(m.error.message || JSON.stringify(m.error))) : p.resolve(m.result); }
};
const request = (method, params) => new Promise((resolve, reject) => {
  const id = next++;
  pending.set(id, { resolve, reject });
  ws.send(JSON.stringify({ jsonrpc: "2.0", id, method, params }));
  setTimeout(() => pending.delete(id) && reject(new Error(method + " timed out")), 15000);
});
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = () => rej(new Error("cannot open " + BASE + "/ahp")); });

const out = { checked: chats.size, busy: [], cancelled: [], errors: [] };
try {
  await request("initialize", { channel: "ahp-root://", clientId: "gd-demo-reset-" + Date.now(), protocolVersions: ["0.7.0"] });
  for (const [chatUri, info] of chats) {
    try {
      const st = await request("getChatStatus", { channel: chatUri });
      if (!(st && st.busy && st.turnId)) continue;
      out.busy.push({ ...info, turnId: st.turnId });
      if (!DRY) { await request("cancelTurn", { channel: chatUri, turnId: st.turnId }); out.cancelled.push(info.bot + ": " + info.title); }
    } catch (e) { out.errors.push(info.bot + ": " + e.message); }
  }
} catch (e) { out.errors.push(e.message); }
console.log(JSON.stringify(out));
ws.close();
process.exit(0);
