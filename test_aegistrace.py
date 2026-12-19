#!/usr/bin/env python3
"""Automated verification suite for AegisTrace (pure stdlib, zero external deps)."""
import json
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import agent_swarm
import dashboard
import dataset_generator
import meko_client


class FakeMekoClient:
    def __init__(self, env_path=None):
        self.env = {
            "MEKO_API_KEY": "mk_test_key",
            "MEKO_RAW_DATAPACK": "aegistrace-raw-signals",
            "MEKO_CONFIRMED_DATAPACK": "aegistrace-confirmed-patterns",
        }
        self.calls = []

    def initialize(self):
        return {"ok": True}

    def ensure_workspace(self, persist=True):
        return "conv-test-1", "dp-raw-1", "dp-conf-1"

    def call_tool(self, name, arguments):
        self.calls.append((name, arguments))
        if name == "context_search":
            return {"result": {"content": [{"type": "text", "text": json.dumps({"results": {"memory": []}, "tokens_saved": 1200})}]}}
        return {"result": {"content": [{"type": "text", "text": json.dumps({"ok": True})}]}}


class TestAegisTrace(unittest.TestCase):
    def test_relative_paths_and_env_quote_stripping(self):
        with tempfile.TemporaryDirectory() as td:
            env_f = Path(td) / ".env"
            env_f.write_text('MEKO_API_KEY="mk_quoted_123"\nMEKO_MCP_URL="https://mcp.mekodata.ai/mcp"\n', encoding="utf-8")
            cli = meko_client.MekoMCPClient(env_path=env_f)
            self.assertEqual(cli.api_key, "mk_quoted_123")
            self.assertEqual(cli.url, "https://mcp.mekodata.ai/mcp")

    def test_placeholder_api_key_raises_clear_error(self):
        with tempfile.TemporaryDirectory() as td:
            env_f = Path(td) / ".env"
            env_f.write_text("MEKO_API_KEY=your_meko_api_key_here\n", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                meko_client.MekoMCPClient(env_path=env_f)

    def test_workspace_auto_bootstrap_with_api_key_only(self):
        with tempfile.TemporaryDirectory() as td:
            env_f = Path(td) / ".env"
            env_f.write_text("MEKO_API_KEY=mk_fresh_judge\n", encoding="utf-8")
            cli = meko_client.MekoMCPClient(env_path=env_f)

            def fake_call(name, args):
                if name == "conversation_create":
                    return {"result": {"content": [{"type": "text", "text": json.dumps({"conversation_id": "conv-auto-99"})}]}}
                if name == "datapack_list":
                    return {"result": {"content": [{"type": "text", "text": "[]"}]}}
                if name == "datapack_create":
                    did = "dp-raw-99" if "raw" in args["name"] else "dp-conf-99"
                    return {"result": {"content": [{"type": "text", "text": json.dumps({"datapack_id": did})}]}}
                raise AssertionError(f"Unexpected tool: {name}")

            with mock.patch.object(cli, "call_tool", side_effect=fake_call):
                conv_id, raw_id, conf_id = cli.ensure_workspace(persist=True)
            self.assertEqual((conv_id, raw_id, conf_id), ("conv-auto-99", "dp-raw-99", "dp-conf-99"))
            saved = env_f.read_text(encoding="utf-8")
            self.assertIn("MEKO_CONV_ID=conv-auto-99", saved)
            self.assertIn("MEKO_RAW_ID=dp-raw-99", saved)
            self.assertIn("MEKO_CONFIRMED_ID=dp-conf-99", saved)

    def test_simulation_accuracy_and_token_savings(self):
        data = json.loads(agent_swarm.DATA_P.read_text(encoding="utf-8"))
        events = data["events"]
        base = agent_swarm.run_baseline_siloed(events)
        with mock.patch.object(agent_swarm, "MekoMCPClient", FakeMekoClient):
            meko = agent_swarm.run_meko_swarm(events)
        self.assertEqual(base["attacks_caught_before_takeover"], 0)
        self.assertEqual(meko["attacks_caught_before_takeover"], 12)
        self.assertEqual(meko["false_positives"], 0)
        self.assertEqual(meko["total_loss_prevented_usd"], 58200.0)
        savings = round((1.0 - (meko["total_tokens_used"] / base["total_tokens_used"])) * 100, 1)
        self.assertEqual(savings, 91.1)

    def test_dashboard_http_edge_cases(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), dashboard.Handler)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            # 1. /favicon.ico returns 204 cleanly (not empty dropped socket)
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/favicon.ico") as r:
                self.assertEqual(r.status, 204)

            # 2. Unknown route returns 404 JSON
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/does-not-exist")
            self.assertEqual(ctx.exception.code, 404)

            # 3. Missing ?q= on /api/search returns 400 JSON
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/search")
            self.assertEqual(ctx.exception.code, 400)

            # 4. Malformed JSON on /api/ingest returns 400 JSON
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/ingest",
                data=b"{not-json",
                method="POST",
                headers={"Content-Type": "application/json"},
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req)
            self.assertEqual(ctx.exception.code, 400)

            # 5. Relocated path check: dataset_generator writes relative to __file__
            self.assertEqual(agent_swarm.BASE, Path(agent_swarm.__file__).resolve().parent)
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
