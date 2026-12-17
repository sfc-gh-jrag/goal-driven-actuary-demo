// Plan Operations app (goal-driven actuary demo v1.1).
// System of record: Snowflake Postgres GD_OPS_PG (schema ops). Runs on Snowflake App Runtime.
//  - /            UM Director work queue: accept or reject Chief Actuary recommendations.
//  - /mcp         MCP server for agents: recommend, read, and enable an ACCEPTED action.
//                 Accepting is human-only; no tool can do it.
//  - /api/*       JSON used by the queue UI.
const express = require("express");
const { readFileSync } = require("fs");
const path = require("path");
const { Pool } = require("pg");
const { McpServer } = require("@modelcontextprotocol/sdk/server/mcp.js");
const { StreamableHTTPServerTransport } = require("@modelcontextprotocol/sdk/server/streamableHttp.js");
const { z } = require("zod");

const PG_HOST = process.env.PG_HOST;
const PG_DB = process.env.PG_DATABASE || "postgres";

function creds(mount) {
  // Read fresh each time so a rotated secret takes effect without a redeploy.
  return {
    user: readFileSync(`/secrets/${mount}/username`, "utf8").trim(),
    password: readFileSync(`/secrets/${mount}/password`, "utf8").trim(),
  };
}

// Two connection modes:
//  - Postgres binding (serverless SAR preview): Snowflake injects GDOPS_HOST/PORT/SSLROOTCERT and
//    short-lived tokens for the app's execution role. No secret, EAI or ingress policy.
//  - EAI + password secret (managed compute): PG_HOST plus secrets mounted at /secrets/PG_APP, PG_ADMIN.
const BOUND = !!process.env.GDOPS_HOST;
function pgConfig(role) {
  if (BOUND) {
    return { host: process.env.GDOPS_HOST, port: Number(process.env.GDOPS_PORT), database: PG_DB,
      user: role === "admin" ? "snowflake_admin" : "application", password: "",
      ssl: { ca: readFileSync(process.env.GDOPS_SSLROOTCERT, "utf8"), rejectUnauthorized: true } };
  }
  const mount = role === "admin" ? "PG_ADMIN" : "PG_APP";
  return { host: PG_HOST, port: 5432, database: PG_DB, ssl: { rejectUnauthorized: false },
    user: creds(mount).user, password: () => creds(mount).password };
}
const appUser = () => (BOUND ? "application" : creds("PG_APP").user);

const pool = new Pool({ ...pgConfig("app"), max: 5 });

let bootstrapError = null;

async function bootstrap() {
  // Schema is owned by snowflake_admin; the app user gets DML only.
  const admin = new Pool({ ...pgConfig("admin"), max: 1 });
  try {
    await admin.query(readFileSync(path.join(__dirname, "sql", "01_ops_schema.sql"), "utf8"));
    const u = appUser();
    await admin.query(`GRANT USAGE ON SCHEMA ops TO ${u};
      GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA ops TO ${u};
      GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA ops TO ${u};`);
    bootstrapError = null;
  } catch (e) {
    bootstrapError = e.message;
    console.error("bootstrap failed:", e.message);
  } finally {
    await admin.end();
  }
}

async function audit(client, actor, actorType, tool, actionId, detail) {
  await client.query(
    "INSERT INTO ops.audit_log(actor, actor_type, tool_name, action_id, detail) VALUES ($1,$2,$3,$4,$5)",
    [actor, actorType, tool, actionId, detail]);
}

async function tx(fn) {
  const c = await pool.connect();
  try {
    await c.query("BEGIN");
    const r = await fn(c);
    await c.query("COMMIT");
    return r;
  } catch (e) {
    await c.query("ROLLBACK");
    throw e;
  } finally {
    c.release();
  }
}

// ---------- domain operations ----------

async function createRecommendedAction(a) {
  return tx(async (c) => {
    const dup = await c.query("SELECT * FROM ops.recommended_actions WHERE idempotency_key = $1", [a.idempotency_key]);
    if (dup.rows.length) return { created: false, action: dup.rows[0] };
    const id = "RA-" + new Date().toISOString().slice(0, 10).replace(/-/g, "") + "-" + a.option_id;
    const r = await c.query(
      `INSERT INTO ops.recommended_actions(action_id, option_id, title, action_type, owner_role, provider_system,
         claim_category, claim_subcategory, hcpcs_scope, expected_mlr_pts, landing_mlr_pct, annual_value_usd,
         reduction_pct, evidence, memo_url, jira_key, endorsed_by, endorsed_at, requested_effective_date,
         created_by_agent, idempotency_key)
       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13,$14,$15,$16,$17,now(),$18,$19,$20) RETURNING *`,
      [id, a.option_id, a.title, a.action_type, a.owner_role || "UM_DIRECTOR", a.provider_system || null,
       a.claim_category, a.claim_subcategory || null, a.hcpcs_scope || null, a.expected_mlr_pts, a.landing_mlr_pct ?? null,
       a.annual_value_usd ?? null, a.reduction_pct, a.evidence, a.memo_url || null, a.jira_key || null, a.endorsed_by,
       a.requested_effective_date || null, a.agent, a.idempotency_key]);
    await audit(c, a.agent, "AGENT", "create_recommended_action", id, `Queued for ${a.owner_role || "UM_DIRECTOR"}; endorsed by ${a.endorsed_by}`);
    return { created: true, action: r.rows[0] };
  });
}

async function decide(actionId, decision, user, note) {
  return tx(async (c) => {
    const r = await c.query("SELECT status FROM ops.recommended_actions WHERE action_id = $1 FOR UPDATE", [actionId]);
    if (!r.rows.length) throw new Error("No such action");
    if (r.rows[0].status !== "QUEUED") throw new Error(`Action is ${r.rows[0].status}, not QUEUED`);
    const u = await c.query(
      `UPDATE ops.recommended_actions SET status=$2, decided_by=$3, decided_at=now(), decision_note=$4, updated_at=now()
       WHERE action_id=$1 RETURNING *`, [actionId, decision, user, note || null]);
    await audit(c, user, "HUMAN", decision === "ACCEPTED" ? "accept" : "reject", actionId, note || "");
    return u.rows[0];
  });
}

async function activatePolicy(actionId, agent, effectiveDate) {
  return tx(async (c) => {
    const r = await c.query("SELECT * FROM ops.recommended_actions WHERE action_id = $1 FOR UPDATE", [actionId]);
    if (!r.rows.length) throw new Error("No such action");
    const a = r.rows[0];
    if (a.status === "ENABLED") {
      const p = await c.query("SELECT * FROM ops.um_policies WHERE action_id = $1", [actionId]);
      return { already_enabled: true, policy: p.rows[0] };
    }
    if (a.status !== "ACCEPTED") {
      // Logged on the pool, outside this transaction, so the refusal survives the rollback.
      await audit(pool, agent, "AGENT", "activate_policy", actionId, `REFUSED: status ${a.status}; needs human acceptance`);
      throw new Error(`Refused: action is ${a.status}. Only an ACCEPTED action can be enabled; acceptance is a human decision.`);
    }
    const pid = "UMP-" + a.option_id + "-" + Date.now().toString(36).toUpperCase();
    const eff = effectiveDate || a.requested_effective_date || new Date().toISOString().slice(0, 10);
    const p = await c.query(
      `INSERT INTO ops.um_policies(policy_id, action_id, option_id, policy_name, provider_system, claim_category,
         claim_subcategory, hcpcs_scope, reduction_pct, effective_date, approved_by, enabled_by_agent)
       VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12) RETURNING *`,
      [pid, a.action_id, a.option_id, a.title, a.provider_system, a.claim_category, a.claim_subcategory, a.hcpcs_scope,
       a.reduction_pct, eff, a.decided_by, agent]);
    await c.query("UPDATE ops.recommended_actions SET status='ENABLED', updated_at=now() WHERE action_id=$1", [actionId]);
    await audit(c, agent, "AGENT", "activate_policy", actionId, `Policy ${pid} ACTIVE from ${eff}; approved by ${a.decided_by}`);
    return { already_enabled: false, policy: p.rows[0] };
  });
}

const q = async (sql, params) => (await pool.query(sql, params)).rows;

// ---------- MCP ----------

function buildMcp() {
  const s = new McpServer({ name: "plan-operations", version: "1.1.0" });
  const json = (o) => ({ content: [{ type: "text", text: JSON.stringify(o, null, 2) }] });
  const err = (e) => ({ isError: true, content: [{ type: "text", text: e.message }] });

  s.tool("list_provider_contracts", "Provider contracts in force (rate basis, escalator, term).", {},
    async () => json(await q("SELECT * FROM ops.provider_contracts ORDER BY contract_id")));

  s.tool("create_recommended_action",
    "Queue a Chief Actuary-endorsed recommendation for the operational leader. Idempotent on idempotency_key. Does not change operations.",
    {
      option_id: z.string(), title: z.string(),
      action_type: z.enum(["SITE_OF_CARE_POLICY", "PRIOR_AUTH_RULE", "CONTRACT_AMENDMENT"]),
      owner_role: z.enum(["UM_DIRECTOR", "NETWORK_VP"]).optional(),
      provider_system: z.string().optional(), claim_category: z.string(), claim_subcategory: z.string().optional(),
      hcpcs_scope: z.string().optional(), expected_mlr_pts: z.number(), landing_mlr_pct: z.number().optional(),
      annual_value_usd: z.number().optional(), reduction_pct: z.number(), evidence: z.string(),
      memo_url: z.string().optional(), jira_key: z.string().optional(), endorsed_by: z.string(),
      requested_effective_date: z.string().optional(), agent: z.string(), idempotency_key: z.string(),
    },
    async (a) => { try { return json(await createRecommendedAction(a)); } catch (e) { return err(e); } });

  s.tool("get_action_status", "Status of one recommended action, or all when action_id is omitted.",
    { action_id: z.string().optional() },
    async ({ action_id }) => json(action_id
      ? await q("SELECT * FROM ops.recommended_actions WHERE action_id=$1", [action_id])
      : await q("SELECT * FROM ops.recommended_actions ORDER BY created_at DESC")));

  s.tool("activate_policy",
    "Enable the UM policy for an action the operational leader has ACCEPTED. Refused for any other status.",
    { action_id: z.string(), agent: z.string(), effective_date: z.string().optional() },
    async ({ action_id, agent, effective_date }) => {
      try { return json(await activatePolicy(action_id, agent, effective_date)); } catch (e) { return err(e); }
    });

  s.tool("list_active_policies", "UM policies currently ACTIVE in operations.", {},
    async () => json(await q("SELECT * FROM ops.um_policies WHERE policy_status='ACTIVE' ORDER BY enabled_at")));

  s.tool("get_audit_log", "Most recent audit events.", { limit: z.number().optional() },
    async ({ limit }) => json(await q("SELECT * FROM ops.audit_log ORDER BY audit_id DESC LIMIT $1", [limit || 25])));
  return s;
}

// ---------- HTTP ----------

const app = express();
app.use(express.json({ limit: "1mb" }));

const currentUser = (req) => req.headers["sf-context-current-user"] || "unknown-user";

app.post("/mcp", async (req, res) => {
  // Stateless: a fresh server and transport per request.
  const server = buildMcp();
  const transport = new StreamableHTTPServerTransport({ sessionIdGenerator: undefined });
  res.on("close", () => { transport.close(); server.close(); });
  try {
    await server.connect(transport);
    await transport.handleRequest(req, res, req.body);
  } catch (e) {
    if (!res.headersSent) res.status(500).json({ jsonrpc: "2.0", error: { code: -32603, message: e.message }, id: null });
  }
});
app.get("/mcp", (req, res) => res.status(405).json({ error: "Use POST" }));

app.get("/healthz", (req, res) => res.json({ ok: !bootstrapError, bootstrapError, mode: BOUND ? "postgres_binding" : "eai_secret" }));
app.get("/api/me", (req, res) => res.json({ user: currentUser(req) }));
app.get("/api/actions", async (req, res, next) => {
  try { res.json(await q("SELECT * FROM ops.recommended_actions ORDER BY created_at DESC")); } catch (e) { next(e); }
});
app.get("/api/policies", async (req, res, next) => {
  try { res.json(await q("SELECT * FROM ops.um_policies ORDER BY enabled_at DESC")); } catch (e) { next(e); }
});
app.get("/api/contracts", async (req, res, next) => {
  try { res.json(await q("SELECT * FROM ops.provider_contracts ORDER BY contract_id")); } catch (e) { next(e); }
});
app.get("/api/audit", async (req, res, next) => {
  try { res.json(await q("SELECT * FROM ops.audit_log ORDER BY audit_id DESC LIMIT 50")); } catch (e) { next(e); }
});
app.post("/api/actions/:id/decision", async (req, res) => {
  const d = req.body?.decision;
  if (!["ACCEPTED", "REJECTED"].includes(d)) return res.status(400).json({ error: "decision must be ACCEPTED or REJECTED" });
  try { res.json(await decide(req.params.id, d, currentUser(req), req.body?.note)); }
  catch (e) { res.status(409).json({ error: e.message }); }
});
// Demo reset: clears recommendations, policies and audit (contracts kept).
app.post("/api/demo/reset", async (req, res, next) => {
  try {
    // The app user has no DELETE grant; reset runs as the Postgres admin.
    const admin = new Pool({ ...pgConfig("admin"), max: 1 });
    try {
      await admin.query("BEGIN; DELETE FROM ops.um_policies; DELETE FROM ops.recommended_actions; DELETE FROM ops.audit_log; COMMIT;");
    } finally { await admin.end(); }
    await audit(pool, currentUser(req), "HUMAN", "demo_reset", null, "Demo reset to Day 0");
    res.json({ ok: true });
  } catch (e) { next(e); }
});
app.use(express.static(path.join(__dirname, "public")));
app.use((e, req, res, next) => res.status(500).json({ error: e.message }));

const port = Number(process.env.PORT ?? 8080);
const hostname = process.env.HOSTNAME ?? "0.0.0.0";
bootstrap().finally(() => app.listen(port, hostname, () => console.log(`plan-operations on ${hostname}:${port}`)));
