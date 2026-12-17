"""Stage 2 tests: A1/A2/C code-asset recycling measurement (offline, fake models)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from compute_recycling.extract.code_pipeline import build_code_assets  # noqa: E402
from compute_recycling.measure.code_rebuild import (  # noqa: E402
    render_code_bench, run_code_bench, run_rebuild_trial, run_recycle_trial, summarize_code_bench)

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


class GoodModel:
    name = "fake-good"

    def complete(self, system, user):
        return {"text": "```python\n" + MODULE + "\n```", "usage": {"total_tokens": 120}, "latency_s": 0.05}


class RepairingModel:
    name = "fake-repair"

    def __init__(self):
        self.calls = 0

    def complete(self, system, user):
        self.calls += 1
        if self.calls == 1:
            return {"text": "def add(a, b):\n    return 0\n", "usage": {"total_tokens": 50}, "latency_s": 0.02}
        return {"text": MODULE, "usage": {"total_tokens": 70}, "latency_s": 0.03}


class SmartModel:
    """Fails without the oracle, succeeds first-shot when the test suite is in the prompt."""
    name = "fake-smart"

    def complete(self, system, user):
        if "existing test suite" in user:
            return {"text": MODULE, "usage": {"total_tokens": 120}, "latency_s": 0.05}
        return {"text": "def broken(:\n", "usage": {"total_tokens": 80}, "latency_s": 0.02}


class CodeBenchTests(unittest.TestCase):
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
        self.res = build_code_assets(self.repo, self.out, owner="greatbeing", timeout=30)
        self.assertEqual(self.res["stats"]["tested"], 1)
        self.asset = self.res["assets"][0]
        self.bundle = self.out / self.asset["implementation"]["bundle"]

    def tearDown(self):
        self.tmp.cleanup()

    def test_recycle_trial_runs_oracle_for_zero_tokens(self):
        r = run_recycle_trial(self.asset, self.bundle, trial=0, timeout=30)
        self.assertEqual(r["condition"], "C")
        self.assertTrue(r["pass_within_rounds"])
        self.assertEqual(r["tokens"], 0)
        self.assertEqual(r["rounds_used"], 1)
        self.assertEqual(r["attempts"][0]["status"], "pass")
        self.assertGreaterEqual(r["verify_s"], 0)

    def test_rebuild_passes_first_shot_and_strips_fences(self):
        r = run_rebuild_trial(self.asset, self.bundle, GoodModel(), "A1", rounds=3, work_dir=self.base / "work", timeout=30)
        self.assertTrue(r["first_shot_pass"])
        self.assertTrue(r["pass_within_rounds"])
        self.assertEqual(r["rounds_used"], 1)
        self.assertEqual(r["tokens"], 120)
        self.assertEqual(r["condition"], "A1")

    def test_rebuild_repairs_after_failure_and_bills_every_round(self):
        r = run_rebuild_trial(self.asset, self.bundle, RepairingModel(), "A2", rounds=3, work_dir=self.base / "work", timeout=30)
        self.assertFalse(r["first_shot_pass"])
        self.assertTrue(r["pass_within_rounds"])
        self.assertEqual(r["rounds_used"], 2)
        self.assertEqual(r["tokens"], 120)
        self.assertEqual([a["status"] for a in r["attempts"]], ["fail", "pass"])

    def test_exhausted_rounds_fail_as_content_failure(self):
        class AlwaysBroken:
            name = "always-broken"

            def complete(self, system, user):
                return {"text": "def broken(:\n", "usage": {"total_tokens": 50}, "latency_s": 0.01}

        r = run_rebuild_trial(self.asset, self.bundle, AlwaysBroken(), "A1", rounds=2, work_dir=self.base / "work", timeout=30)
        self.assertFalse(r["pass_within_rounds"])
        self.assertEqual(r["rounds_used"], 2)
        self.assertEqual(r["tokens"], 100)
        self.assertTrue(all("error" not in a for a in r["attempts"]))

    def test_code_bench_produces_summary_delta_and_report(self):
        bench_out = self.base / "bench"
        doc = run_code_bench(self.out, SmartModel(), bench_out, trials=1, rounds=1, timeout=30)
        results = doc["results"]
        self.assertEqual(len(results), 3)  # A1, A2, C for one asset
        by = {r["condition"]: r for r in results}
        self.assertFalse(by["A1"]["pass_within_rounds"])
        self.assertTrue(by["A2"]["pass_within_rounds"])
        self.assertTrue(by["C"]["pass_within_rounds"])
        s = doc["summary"]
        self.assertEqual(s["conditions"]["A1"]["within_rounds_rate"], 0.0)
        self.assertIsNone(s["conditions"]["A1"]["expected_tokens_per_success"])
        self.assertEqual(s["conditions"]["A2"]["expected_tokens_per_success"], 120)
        self.assertEqual(s["conditions"]["C"]["expected_tokens_per_success"], 0)
        self.assertEqual(s["delta_vs_A2"]["tokens_saved_per_reuse"], 120)
        self.assertIn("no break-even N*", s["note"])
        self.assertTrue((bench_out / "bench-results.json").exists())
        report = (bench_out / "REPORT.md").read_text(encoding="utf-8")
        self.assertIn("A2 · rebuild from interface + oracle", report)
        self.assertIn("Delta vs A2", report)
        self.assertIn("expected tokens / success", report)
        # render is stable and standalone
        text = render_code_bench(doc)
        self.assertIn("C · recycle original asset", text)

    def test_summary_handles_only_c(self):
        rows = [{"condition": "C", "pass_within_rounds": True, "first_shot_pass": True, "tokens": 0,
                 "gen_s": 0, "verify_s": 0.2, "attempts": [{"status": "pass"}]}]
        s = summarize_code_bench(rows, model_name="m")
        self.assertIn("C", s["conditions"])
        self.assertNotIn("delta_vs_A2", s)
        self.assertEqual(s["conditions"]["C"]["expected_seconds_per_success"], 0.2)


if __name__ == "__main__":
    unittest.main()
