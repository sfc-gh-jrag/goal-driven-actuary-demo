#!/usr/bin/env python3
"""Minimal MCP client for the demo scripts (Jira / Slack through the Snowhouse AI gateway).

Reuses the OAuth tokens SnowBots keeps (and refreshes) in ~/.snowflake/bots/mcp-oauth.json.
Tokens are read at call time and never printed.

  gd_mcp.py <server> <tool> '<json args>'     server = atlassian | slack
"""
import json
import threading, os, sys, time, urllib.request

STORE = os.path.expanduser("~/.snowflake/bots/mcp-oauth.json")
SUFFIX = {"atlassian": "/default/atlassian/mcp", "slack": "/default/slack/mcp"}


CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".demo_state", "mcp_tokens.json")


def _j(x):
    return json.loads(x) if isinstance(x, str) else x


def _refresh(c):
    # Refresh with the stored refresh token into our own cache. The gateway does not rotate refresh tokens
    # (checked 2026-12-17), so SnowBots' copy stays valid; its store is never written.
    import urllib.parse
    ci, ds = _j(c["clientInformation"]), _j(c["discoveryState"])
    body = urllib.parse.urlencode({"grant_type": "refresh_token", "refresh_token": c["tokens"]["refresh_token"],
                                   "client_id": ci["client_id"], "resource": ds["resourceMetadata"]["resource"]}).encode()
    req = urllib.request.Request(ds["authorizationServerMetadata"]["token_endpoint"], data=body,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            t = json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"ERROR MCP token refresh failed (HTTP {e.code}): reconnect the connector in SnowBots")
    return t["access_token"], time.time() + int(t.get("expires_in", 600))


_TOKEN_LOCK = threading.Lock()  # the reset calls Jira/Drive from several threads: one refresh, one cache write at a time


def _token(server):
    with _TOKEN_LOCK:
        return _token_locked(server)


def _token_locked(server):
    for c in json.load(open(STORE))["connectors"].values():
        if c.get("serverUrl", "").endswith(SUFFIX[server]) and "tokens" in c:
            url = c["serverUrl"]
            if int(c.get("expiresAt", 0)) / 1000 > time.time() + 30:
                return url, c["tokens"]["access_token"]
            cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
            if cache.get(url, {}).get("exp", 0) > time.time() + 30:
                return url, cache[url]["tok"]
            tok, exp = _refresh(c)
            os.makedirs(os.path.dirname(CACHE), exist_ok=True)
            old = os.umask(0o077)
            try:
                cache[url] = {"tok": tok, "exp": exp}
                json.dump(cache, open(CACHE, "w"))
            finally:
                os.umask(old)
            return url, tok
    raise SystemExit(f"ERROR no {server} MCP connector in {STORE}: connect it in SnowBots")


def _post(url, tok, body, sid=None):
    h = {"Authorization": "Bearer " + tok, "Content-Type": "application/json",
         "Accept": "application/json, text/event-stream"}
    if sid:
        h["Mcp-Session-Id"] = sid
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=h)
    with urllib.request.urlopen(req, timeout=90) as r:
        raw, sid2 = r.read().decode(), r.headers.get("Mcp-Session-Id") or sid
    if raw.lstrip().startswith("{"):
        return json.loads(raw), sid2
    msgs = [json.loads(l[5:]) for l in raw.splitlines() if l.startswith("data:") and l[5:].strip()]
    return (msgs[-1] if msgs else {}), sid2


def call(server, tool, args):
    url, tok = _token(server)
    _, sid = _post(url, tok, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "gd-demo", "version": "1"}}})
    try:
        _post(url, tok, {"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    except Exception:
        pass
    r, _ = _post(url, tok, {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                            "params": {"name": tool, "arguments": args}}, sid)
    if "error" in r:
        raise SystemExit("ERROR " + json.dumps(r["error"])[:500])
    res = r.get("result", {})
    text = "\n".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
    if res.get("isError"):
        raise SystemExit("ERROR " + text[:500])
    return text


if __name__ == "__main__":
    print(call(sys.argv[1], sys.argv[2], json.loads(sys.argv[3] if len(sys.argv) > 3 else "{}")))
