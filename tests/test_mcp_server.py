"""Offline tests for the MCP stdio server exposing verified code assets."""
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from compute_recycling.extract.code_pipeline import build_code_assets  # noqa: E402
from compute_recycling.mcp_server import CodeAssetStore, McpServer  # noqa: E402

MODULE = '''"""A tiny historical calculator module used to test code recycling."""
import json


def add(a, b):
    """Return the sum of two numbers."""
    return a + b


def clamp(x, lo, hi):
    """Clamp x into the closed interval [lo, hi]."""
    return max(lo, min(hi, x))


def total_from_fixture(path):
    """Read a+b from a JSON fixture and add them."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return add(data["a"], data["b"])
'''

TEST = '''import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import calc  # noqa: E402


class T(unittest.TestCase):
    def test_add(self):
        self.assertEqual(calc.add(2, 3), 5)

    def test_clamp(self):
        self.assertEqual(calc.clamp(10, 0, 5), 5)

    def test_fixture(self):
        data = json.load(open(os.path.join(ROOT, "fixture.json"), encoding="utf-8"))
        self.assertEqual(calc.total_from_fixture(os.path.join(ROOT, "fixture.json")), data["a"] + data["b"])


if __name__ == "__main__":
    unittest.main()
'''


class McpServerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.repo = self.base / "demo"
        (self.repo / "tests").mkdir(parents=True)
        (self.repo / ".git").mkdir()
        (self.repo / "calc.py").write_text(MODULE, encoding="utf-8")
        (self.repo / "tests" / "test_calc.py").write_text(TEST, encoding="utf-8")
        (self.repo / "fixture.json").write_text(json.dumps({"a": 4, "b": 6}), encoding="utf-8")
        (self.repo / "LICENSE").write_text("MIT License\n\nPermission is hereby granted, free of charge...\n", encoding="utf-8")
        self.out = self.base / "assets"
        res = build_code_assets(self.repo, self.out, owner="greatbeing", timeout=30)
        self.assertEqual(res["stats"]["tested"], 1)
        self.server = McpServer(self.out)
        self.asset = res["assets"][0]
        self.assertEqual(self.asset["lifecycle"], "tested")

    def tearDown(self):
        self.tmp.cleanup()

    def _call(self, req_id, name, arguments):
        msg = {"jsonrpc": "2.0", "id": req_id, "method": "tools/call",
               "params": {"name": name, "arguments": arguments}}
        return self.server.handle(msg)["result"]

    def test_initialize_list_and_stats(self):
        init = self.server.handle({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                   "params": {"protocolVersion": "2024-11-05"}})
        self.assertEqual(init["result"]["serverInfo"]["name"], "compute-recycling")
        self.assertIn("tools", init["result"]["capabilities"])
        self.assertIsNone(self.server.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        tools = self.server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        self.assertEqual([t["name"] for t in tools["result"]["tools"]],
                         ["recycle_search", "recycle_get", "recycle_verify", "recycle_stats"])
        st = self._call(3, "recycle_stats", {})
        data = json.loads(st["content"][0]["text"])
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["tested"], 1)
        self.assertEqual(data["tests_pinned"], 3)
        self.assertEqual(data["verify_tokens"], 0)
        bad = self.server.handle({"jsonrpc": "2.0", "id": 4, "method": "bogus/method"})
        self.assertEqual(bad["error"]["code"], -32601)

    def test_search_defaults_to_tested_and_matches_capability(self):
        res = self._call(1, "recycle_search", {"query": "clamp"})
        self.assertFalse(res["isError"])
        text = res["content"][0]["text"]
        self.assertIn("gh.greatbeing.demo.calc", text)
        self.assertIn("lifecycle=tested", text)
        # no term -> still returns tested assets (empty query)
        res2 = self._call(2, "recycle_search", {"query": "nonexistent-xyz"})
        self.assertIn("No asset matched", res2["content"][0]["text"])
        # retired filter excludes the tested asset
        res3 = self._call(3, "recycle_search", {"query": "clamp", "lifecycle": "retired"})
        self.assertIn("No asset matched", res3["content"][0]["text"])
        # lifecycle=all includes tested
        res4 = self._call(4, "recycle_search", {"query": "clamp", "lifecycle": "all"})
        self.assertIn("gh.greatbeing.demo.calc", res4["content"][0]["text"])
        bad_tool = self._call(5, "nope", {})
        self.assertTrue(bad_tool["isError"])

    def test_get_returns_full_ias_record(self):
        for ref in (self.asset["id"], "calc", "demo/calc.py"):
            res = self._call(1, "recycle_get", {"id": ref})
            self.assertFalse(res["isError"])
            rec = json.loads(res["content"][0]["text"])
            self.assertEqual(rec["id"], self.asset["id"])
            self.assertEqual(rec["kind"], "code")
            self.assertEqual(rec["oracle"]["n_tests"], 3)
            self.assertTrue(any("assertEqual" in p for i in rec["oracle"]["invariants"] for p in i["pins"]))
        missing = self._call(2, "recycle_get", {"id": "missing"})
        self.assertTrue(missing["isError"])

    def test_verify_passes_then_retires_on_failure_and_persists(self):
        res = self._call(1, "recycle_verify", {"id": self.asset["id"]})
        self.assertFalse(res["isError"])
        out = json.loads(res["content"][0]["text"])
        self.assertEqual(out["status"], "pass")
        self.assertEqual(out["lifecycle"], "tested")
        self.assertEqual(out["tokens"], 0)
        self.assertEqual(out["tests_run"], 3)
        # persisted to disk
        saved = json.loads((self.out / "code-assets.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["assets"][0]["validation"]["last_result"]["status"], "pass")
        # tamper with the oracle inside the bundle: next verify must retire the asset (kept as negative result)
        bundle = self.out / self.asset["implementation"]["bundle"]
        test_file = bundle / "tests" / "test_calc.py"
        test_file.write_text(test_file.read_text(encoding="utf-8").replace("self.assertEqual(calc.add(2, 3), 5)",
                                                                            "self.assertEqual(calc.add(2, 3), 6)"), encoding="utf-8")
        res2 = self._call(2, "recycle_verify", {"id": self.asset["id"]})
        self.assertTrue(res2["isError"])
        out2 = json.loads(res2["content"][0]["text"])
        self.assertEqual(out2["status"], "fail")
        self.assertEqual(out2["lifecycle"], "retired")
        saved = json.loads((self.out / "code-assets.json").read_text(encoding="utf-8"))
        a = saved["assets"][0]
        self.assertEqual(a["lifecycle"], "retired")
        self.assertTrue(a.get("negative_results"))
        # reloading a new server sees the retirement
        self.assertEqual(CodeAssetStore(self.out).assets[0]["lifecycle"], "retired")
        # missing asset returns an error tool result, not a crash
        missing = self._call(3, "recycle_verify", {"id": "missing"})
        self.assertTrue(missing["isError"])

    def test_stdio_roundtrip(self):
        inp = io.StringIO("\n".join([
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}),
            "not json at all",
            "",
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                        "params": {"name": "recycle_stats", "arguments": {}}}),
        ]) + "\n")
        out = io.StringIO()
        rc = self.server.run(inp, out)
        self.assertEqual(rc, 0)
        lines = [json.loads(l) for l in out.getvalue().splitlines() if l.strip()]
        self.assertEqual(len(lines), 3)
        self.assertIn("tools", lines[0]["result"])
        self.assertEqual(lines[1]["error"]["code"], -32700)
        self.assertIn('"tested": 1', lines[2]["result"]["content"][0]["text"])

    def test_missing_registry_raises_helpful_error(self):
        with self.assertRaises(FileNotFoundError):
            McpServer(self.base / "missing")


if __name__ == "__main__":
    unittest.main()
