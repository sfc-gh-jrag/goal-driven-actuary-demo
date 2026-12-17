// MCP lifecycle test against the deployed Plan Operations app.
// Usage: SF_TOKEN_FILE=/tmp/pat BASE=https://<app> node mcp_e2e.js
const { readFileSync } = require("fs");
const path = require("path");
const sdk = (p) => require(path.join(__dirname, "../app/node_modules/@modelcontextprotocol/sdk/dist/cjs", p));
const { Client } = sdk("client/index.js");
const { StreamableHTTPClientTransport } = sdk("client/streamableHttp.js");
const BASE = process.env.BASE, TOKEN = readFileSync(process.env.SF_TOKEN_FILE, "utf8").trim();
const H = { Authorization: `Snowflake Token="${TOKEN}"` };
let fails = 0;
const check = (name, ok, extra = "") => { console.log(`${ok ? "PASS" : "FAIL"} ${name} ${extra}`); if (!ok) fails++; };
const parse = (r) => { try { return JSON.parse(r.content[0].text); } catch { return r.content?.[0]?.text; } };

(async () => {
  await fetch(`${BASE}/api/demo/reset`, { method: "POST", headers: H });
  const c = new Client({ name: "gd-e2e", version: "1" });
  await c.connect(new StreamableHTTPClientTransport(new URL(`${BASE}/mcp`), { requestInit: { headers: H } }));
  const tools = (await c.listTools()).tools.map((t) => t.name);
  check("tools listed", tools.includes("create_recommended_action") && tools.includes("activate_policy") && !tools.some((t) => /accept/.test(t)), tools.join(","));
  const args = { option_id: "OPT-1", title: "Site-of-care steering: Lakeside OP infusion to home/ambulatory infusion",
    action_type: "SITE_OF_CARE_POLICY", owner_role: "UM_DIRECTOR", provider_system: "Lakeside Health",
    claim_category: "OUTPATIENT", claim_subcategory: "INFUSION", hcpcs_scope: "J-codes (infusion drugs)",
    expected_mlr_pts: 3.01, landing_mlr_pct: 86.5, annual_value_usd: 150500000, reduction_pct: 0.8966,
    evidence: "Lakeside OP infusion unit cost up 31% QoQ; drives most of the 89.51% forward MLR gap to the 87.0% target.",
    endorsed_by: "Chief Actuary", agent: "Chief Actuary Bot", idempotency_key: "e2e-OPT-1", requested_effective_date: "2027-01-01" };
  const r1 = parse(await c.callTool({ name: "create_recommended_action", arguments: args }));
  check("create queues action", r1.created && r1.action.status === "QUEUED", r1.action?.action_id);
  const r2 = parse(await c.callTool({ name: "create_recommended_action", arguments: args }));
  check("create is idempotent", r2.created === false && r2.action.action_id === r1.action.action_id);
  const id = r1.action.action_id;
  const r3 = await c.callTool({ name: "activate_policy", arguments: { action_id: id, agent: "Ops Bot" } });
  check("activate refused before human accept", r3.isError && /Refused/.test(r3.content[0].text));
  const d = await fetch(`${BASE}/api/actions/${id}/decision`, { method: "POST", headers: { ...H, "Content-Type": "application/json" }, body: JSON.stringify({ decision: "ACCEPTED", note: "E2E accept" }) });
  const dj = await d.json();
  check("human accept via app", d.ok && dj.status === "ACCEPTED" && dj.decided_by, dj.decided_by);
  const r4 = parse(await c.callTool({ name: "activate_policy", arguments: { action_id: id, agent: "Ops Bot" } }));
  check("activate after accept", r4.policy?.policy_status === "ACTIVE", r4.policy?.policy_id);
  const r5 = parse(await c.callTool({ name: "activate_policy", arguments: { action_id: id, agent: "Ops Bot" } }));
  check("activate idempotent", r5.already_enabled === true);
  const pol = parse(await c.callTool({ name: "list_active_policies", arguments: {} }));
  check("policy listed", pol.length === 1 && pol[0].option_id === "OPT-1");
  const au = parse(await c.callTool({ name: "get_audit_log", arguments: { limit: 20 } }));
  check("audit trail", au.some((e) => e.actor_type === "HUMAN" && e.tool_name === "accept") && au.some((e) => /REFUSED/.test(e.detail || "")), `${au.length} events`);
  await c.close();
  console.log(fails ? `${fails} FAILED` : "ALL PASS");
  process.exit(fails ? 1 : 0);
})().catch((e) => { console.error("FAIL fatal", e.message); process.exit(1); });
