#!/usr/bin/env python3
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
DEFAULT_MCP_URL = "https://" + "mcp.mekodata" + ".ai/mcp"


def _strip_quotes(val: str) -> str:
    v = val.strip()
    if len(v) >= 2 and ((v[0] == '"' and v[-1] == '"') or (v[0] == "'" and v[-1] == "'")):
        return v[1:-1].strip()
    return v


def _parse_tool_json(res: dict):
    result = res.get("result", res) if isinstance(res, dict) else {}
    content = result.get("content") if isinstance(result, dict) else None
    if isinstance(content, list) and content:
        txt = content[0].get("text", "")
        if isinstance(txt, str) and txt.strip():
            try:
                return json.loads(txt)
            except Exception:
                return {"raw_text": txt}
    return result


class MekoMCPClient:
    def __init__(self, env_path: Path = None):
        self.env_path = Path(env_path) if env_path else (BASE / ".env")
        self.env = {}
        if self.env_path.exists():
            for line in self.env_path.read_text(encoding="utf-8").splitlines():
                if "=" in line and not line.strip().startswith("#"):
                    k, v = line.split("=", 1)
                    self.env[k.strip()] = _strip_quotes(v)
        for key in (
            "MEKO_API_KEY",
            "MEKO_MCP_URL",
            "MEKO_RAW_DATAPACK",
            "MEKO_CONFIRMED_DATAPACK",
            "MEKO_CONV_ID",
            "MEKO_RAW_ID",
            "MEKO_CONFIRMED_ID",
        ):
            if not self.env.get(key) and os.environ.get(key):
                self.env[key] = _strip_quotes(os.environ[key])

        raw_url = self.env.get("MEKO_MCP_URL", "").strip()
        if raw_url and "/mcp" in raw_url:
            self.url = raw_url
        else:
            self.url = DEFAULT_MCP_URL

        self.api_key = self.env.get("MEKO_API_KEY", "").strip()
        if not self.api_key or self.api_key == "your_meko_api_key_here":
            raise RuntimeError(
                f"Missing or placeholder MEKO_API_KEY. Copy .env.example to {self.env_path} and set your Meko API key."
            )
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
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                sid = resp.headers.get("Mcp-Session-Id")
                if sid:
                    self.session_id = sid
                raw = resp.read().decode("utf-8", errors="ignore")
                for line in raw.splitlines():
                    if line.startswith("data: "):
                        return json.loads(line[6:])
                return json.loads(raw) if raw.strip() else {}
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="ignore")[:300]
            raise RuntimeError(f"Meko MCP HTTP {e.code}: {detail or e.reason}") from e
        except urllib.error.URLError as e:
            raise RuntimeError(f"Meko MCP network error: {e.reason}") from e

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

    def ensure_workspace(self, persist: bool = True) -> tuple[str, str, str]:
        """Return (conv_id, raw_id, conf_id), auto-bootstrapping Meko workspace if IDs aren't in .env."""
        conv_id = self.env.get("MEKO_CONV_ID", "").strip()
        raw_id = self.env.get("MEKO_RAW_ID", "").strip()
        conf_id = self.env.get("MEKO_CONFIRMED_ID", "").strip()
        if conv_id and raw_id and conf_id:
            return conv_id, raw_id, conf_id

        added = {}
        if not conv_id:
            res = self.call_tool("conversation_create", {
                "agent_id": "AegisTrace-Coordinator",
                "title": "AegisTrace ContextCon Multi-Agent Swarm",
            })
            parsed = _parse_tool_json(res)
            conv_id = (parsed.get("conversation_id") or parsed.get("id") or "") if isinstance(parsed, dict) else ""
            if not conv_id:
                raise RuntimeError(f"Failed to create Meko conversation: {parsed}")
            self.env["MEKO_CONV_ID"] = conv_id
            added["MEKO_CONV_ID"] = conv_id

        raw_name = self.env.get("MEKO_RAW_DATAPACK", "aegistrace-raw-signals")
        conf_name = self.env.get("MEKO_CONFIRMED_DATAPACK", "aegistrace-confirmed-patterns")

        if not (raw_id and conf_id):
            dp_res = self.call_tool("datapack_list", {"conversation_id": conv_id, "limit": 50})
            dp_parsed = _parse_tool_json(dp_res)
            dp_items = dp_parsed if isinstance(dp_parsed, list) else (dp_parsed.get("datapacks", []) if isinstance(dp_parsed, dict) else [])
            by_name = {
                (item.get("datapack_name") or item.get("name")): (item.get("datapack_id") or item.get("id"))
                for item in dp_items
                if isinstance(item, dict)
            }
            if not raw_id:
                raw_id = by_name.get(raw_name, "")
                if not raw_id:
                    created = _parse_tool_json(self.call_tool("datapack_create", {
                        "name": raw_name,
                        "conversation_id": conv_id,
                        "description": "AegisTrace raw multi-channel security telemetry signals",
                    }))
                    raw_id = (created.get("datapack_id") or created.get("id") or "") if isinstance(created, dict) else ""
                if not raw_id:
                    raise RuntimeError(f"Failed to resolve/create raw datapack '{raw_name}'")
                self.env["MEKO_RAW_ID"] = raw_id
                added["MEKO_RAW_ID"] = raw_id

            if not conf_id:
                conf_id = by_name.get(conf_name, "")
                if not conf_id:
                    created = _parse_tool_json(self.call_tool("datapack_create", {
                        "name": conf_name,
                        "conversation_id": conv_id,
                        "description": "AegisTrace confirmed ATO attack patterns, subnets, and decision traces",
                    }))
                    conf_id = (created.get("datapack_id") or created.get("id") or "") if isinstance(created, dict) else ""
                if not conf_id:
                    raise RuntimeError(f"Failed to resolve/create confirmed datapack '{conf_name}'")
                self.env["MEKO_CONFIRMED_ID"] = conf_id
                added["MEKO_CONFIRMED_ID"] = conf_id

        if persist and added and self.env_path.exists():
            try:
                existing = self.env_path.read_text(encoding="utf-8")
                prefix = "" if (not existing or existing.endswith("\n")) else "\n"
                lines = "".join(f"{k}={v}\n" for k, v in added.items())
                self.env_path.write_text(existing + prefix + lines, encoding="utf-8")
            except Exception:
                pass

        return conv_id, raw_id, conf_id


if __name__ == "__main__":
    cli = MekoMCPClient()
    cli.initialize()
    tools = cli.list_tools()
    print(f"CONNECTED TO MEKO MCP (Session={cli.session_id}) — {len(tools)} TOOLS DISCOVERED:")
    for t in tools:
        props = list(t.get("inputSchema", {}).get("properties", {}).keys())
        print(f" • {t['name']}({', '.join(props)})")
