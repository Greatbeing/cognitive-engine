"""Stage 2 tests: code-asset discovery, sandbox validation, and the one-command pipeline."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from compute_recycling.extract.repo_scan import inventory, scan_repo  # noqa: E402
from compute_recycling.extract.code_pipeline import build_code_assets  # noqa: E402
from compute_recycling.registry.store import validate  # noqa: E402
from compute_recycling.validate.sandbox import apply_evidence, validate_code_asset  # noqa: E402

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
        """addition stays addition"""
        self.assertEqual(calc.add(2, 3), 5)

    def test_clamp(self):
        self.assertEqual(calc.clamp(10, 0, 5), 5)

    def test_fixture(self):
        data = json.load(open(os.path.join(ROOT, "fixture.json"), encoding="utf-8"))
        self.assertEqual(calc.total_from_fixture(os.path.join(ROOT, "fixture.json")), data["a"] + data["b"])


if __name__ == "__main__":
    unittest.main()
'''


class CodeRecyclingTests(unittest.TestCase):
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

    def tearDown(self):
        self.tmp.cleanup()

    def test_scan_repo_yields_schema_valid_ias_candidates(self):
        self.assertEqual(inventory(self.repo)["files"], 4)
        assets = scan_repo(self.repo, owner="greatbeing")
        self.assertEqual(len(assets), 1)
        a = assets[0]
        self.assertEqual(validate(a), [])
        self.assertEqual(a["kind"], "code")
        self.assertEqual(a["lifecycle"], "candidate")
        self.assertEqual(a["id"], "gh.greatbeing.demo.calc")
        self.assertEqual(a["implementation"]["type"], "code")
        self.assertEqual(a["implementation"]["ref"], "calc.py")
        self.assertEqual(a["oracle"]["test"], "tests/test_calc.py")
        self.assertEqual(a["oracle"]["n_tests"], 3)
        self.assertEqual(a["provenance"]["license"], "MIT")
        self.assertTrue(a["provenance"]["license_reuse_ok"])
        # invariants are pulled from unittest-style assertions, not just docstrings
        pins = [p for i in a["oracle"]["invariants"] for p in i["pins"]]
        self.assertTrue(any("assertEqual" in p for p in pins))

    def test_validate_self_heals_fixture_and_promotes_to_tested(self):
        asset = scan_repo(self.repo, owner="greatbeing")[0]
        bundles = self.base / "bundles"
        ev = validate_code_asset(asset, repo_root=self.repo, bundle_dir=bundles, timeout=30)
        self.assertEqual(ev["status"], "pass", ev.get("output_tail"))
        self.assertEqual(ev["tokens"], 0)
        self.assertEqual(ev["tests_run"], 3)
        self.assertIn("fixture.json", ev["healed"])
        roles = {f["path"]: f["role"] for f in ev["files"]}
        self.assertEqual(roles["calc.py"], "module")
        self.assertEqual(roles["tests/test_calc.py"], "test")
        self.assertEqual(roles["fixture.json"], "fixture")
        apply_evidence(asset, ev)
        self.assertEqual(asset["lifecycle"], "tested")
        self.assertEqual(asset["validation"]["last_result"]["status"], "pass")
        self.assertIsNone(ev.get("error"))

    def test_revalidation_from_bundle_detects_tampering(self):
        asset = scan_repo(self.repo, owner="greatbeing")[0]
        bundles = self.base / "bundles"
        ev = validate_code_asset(asset, repo_root=self.repo, bundle_dir=bundles, timeout=30)
        self.assertEqual(ev["status"], "pass")
        # re-run without the repo: the stored bundle is self-contained
        again = validate_code_asset(asset, bundle_dir=bundles, timeout=30)
        self.assertEqual(again["status"], "pass")
        # tamper with the module inside the bundle -> integrity failure before any test runs
        bundle = Path(ev["bundle"])
        body = bundle / "calc.py"
        original = body.read_text(encoding="utf-8")
        body.write_text(original + "\n# tampered\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            validate_code_asset(asset, bundle_dir=bundles, timeout=30)
        body.write_text(original, encoding="utf-8")

    def test_failing_oracle_retires_asset_and_keeps_negative_result(self):
        asset = scan_repo(self.repo, owner="greatbeing")[0]
        (self.repo / "tests" / "test_calc.py").write_text(TEST.replace("self.assertEqual(calc.add(2, 3), 5)", "self.assertEqual(calc.add(2, 3), 6)"), encoding="utf-8")
        ev = validate_code_asset(asset, repo_root=self.repo, timeout=30)
        self.assertEqual(ev["status"], "fail")
        self.assertEqual(ev["tests_run"], 3)
        apply_evidence(asset, ev)
        self.assertEqual(asset["lifecycle"], "retired")
        self.assertEqual(asset["negative_results"][-1]["reason"], "fail")

    def test_build_code_assets_writes_schema_valid_records_and_bundles(self):
        out = self.base / "out"
        res = build_code_assets(self.repo, out, owner="greatbeing", timeout=30)
        self.assertEqual(res["stats"]["candidates"], 1)
        self.assertEqual(res["stats"]["tested"], 1)
        self.assertEqual(res["stats"]["retired"], 0)
        self.assertEqual(res["stats"]["verify_tokens"], 0)
        doc = json.loads((out / "code-assets.json").read_text(encoding="utf-8"))
        self.assertEqual(len(doc["assets"]), 1)
        a = doc["assets"][0]
        self.assertEqual(validate(a), [])
        self.assertEqual(a["lifecycle"], "tested")
        self.assertTrue(a["implementation"]["bundle"].startswith("bundles/"))
        bundle = out / a["implementation"]["bundle"]
        self.assertTrue((bundle / "calc.py").exists())
        self.assertTrue((bundle / "fixture.json").exists())
        self.assertTrue((bundle / "tests" / "test_calc.py").exists())

    def test_no_oracle_module_is_not_a_candidate(self):
        (self.repo / "tests" / "test_calc.py").unlink()
        self.assertEqual(scan_repo(self.repo, owner="greatbeing"), [])


if __name__ == "__main__":
    unittest.main()
