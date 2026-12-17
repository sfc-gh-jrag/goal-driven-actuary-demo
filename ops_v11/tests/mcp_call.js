// Call one Plan Operations MCP tool. Usage: SF_TOKEN_FILE=... BASE=... node mcp_call.js <tool> '<json args>'
const { readFileSync } = require("fs");
const path = require("path");
const sdk = (p) => require(path.join(__dirname, "../app/node_modules/@modelcontextprotocol/sdk/dist/cjs", p));
const { Client } = sdk("client/index.js");
const { StreamableHTTPClientTransport } = sdk("client/streamableHttp.js");
(async () => {
  const H = { Authorization: `Snowflake Token="${readFileSync(process.env.SF_TOKEN_FILE, "utf8").trim()}"` };
  const c = new Client({ name: "gd-cli", version: "1" });
  await c.connect(new StreamableHTTPClientTransport(new URL(`${process.env.BASE}/mcp`), { requestInit: { headers: H } }));
  const r = await c.callTool({ name: process.argv[2], arguments: JSON.parse(process.argv[3] || "{}") });
  console.log((r.isError ? "ERROR " : "") + r.content[0].text);
  await c.close();
})().catch((e) => { console.error("ERROR", e.message); process.exit(1); });
