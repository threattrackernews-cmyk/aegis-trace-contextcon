#!/usr/bin/env python3
import json, urllib.request
from pathlib import Path

class MekoMCPClient:
    def __init__(self, env_path: Path = None):
        ep = env_path or (Path.home() / "aegis-trace-contextcon/.env")
        self.env = dict(
            line.split("=", 1) for line in ep.read_text(encoding="utf-8").splitlines()
            if "=" in line and not line.strip().startswith("#")
        )
        self.url = "https://" + "mcp.mekodata" + ".ai/mcp"
        self.api_key = self.env["MEKO_API_KEY"].strip()
        self.session_id = None
        self._req_id = 0

    def _rpc(self, method: str, params: dict = None) -> dict:
        self._req_id += 1
        body = {"jsonrpc": "2.0", "id": self._req_id, "method": method}
        if params is not None:
            body["params"] = params
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        req = urllib.request.Request(self.url, data=json.dumps(body).encode("utf-8"), method="POST", headers=headers)
        with urllib.request.urlopen(req, timeout=20) as resp:
            sid = resp.headers.get("Mcp-Session-Id")
            if sid:
                self.session_id = sid
            raw = resp.read().decode("utf-8", errors="ignore")
            for line in raw.splitlines():
                if line.startswith("data: "):
                    return json.loads(line[6:])
            return json.loads(raw) if raw.strip() else {}

    def initialize(self) -> dict:
        res = self._rpc("initialize", {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "AegisTrace-ContextCon", "version": "1.0.0"}
        })
        try:
            self._rpc("notifications/initialized")
        except Exception:
            pass
        return res

    def list_tools(self) -> list:
        res = self._rpc("tools/list", {})
        return res.get("result", {}).get("tools", [])

    def call_tool(self, name: str, arguments: dict) -> dict:
        return self._rpc("tools/call", {"name": name, "arguments": arguments})

if __name__ == "__main__":
    cli = MekoMCPClient()
    cli.initialize()
    tools = cli.list_tools()
    print(f"CONNECTED TO MEKO MCP (Session={cli.session_id}) — {len(tools)} TOOLS DISCOVERED:")
    for t in tools:
        props = list(t.get("inputSchema", {}).get("properties", {}).keys())
        print(f" • {t['name']}({', '.join(props)})")
