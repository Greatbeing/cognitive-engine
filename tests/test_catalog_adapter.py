import json
import os
import tempfile
import unittest
from pathlib import Path

from cognitive_engine.catalog_adapter import (
    CatalogError,
    candidates_from_manifests,
    load_catalog_records,
    manifest_to_candidate,
    route_with_catalog,
)
from cognitive_engine.registry import Registry


def manifest(cid="tool.report-summary", **overrides):
    value = {
        "schema_version": "1.0",
        "id": cid,
        "name": "Report summarizer",
        "kind": "tool",
        "description": "Summarize a report and extract its key findings.",
        "summary": "Summarize report content.",
        "tags": ["summarize", "report"],
        "use_cases": ["summarize report"],
        "inputs": [{"name": "report", "description": "Source report"}],
        "outputs": [{"name": "summary", "description": "Structured summary"}],
        "source": {
            "repository": "example/report-tools",
            "path": "src/summarize.py",
            "commit_sha": "a" * 40,
            "blob_sha": "b" * 40,
            "url": "https://github.com/example/report-tools/blob/" + "a" * 40 + "/src/summarize.py",
            "license": "MIT",
            "license_status": "review_required",
        },
        "lifecycle": "parsed",
        "maturity": "stable",
        "verification": {"status": "verified"},
        "content_hash": "c" * 64,
    }
    value.update(overrides)
    return value


class CatalogAdapterTests(unittest.TestCase):
    def test_maps_manifest_and_preserves_immutable_provenance(self):
        task = {"id": "t1", "objective": "summarize report"}
        candidate = manifest_to_candidate(
            manifest(), task,
            license_decisions={"tool.report-summary": "approved"},
            security_decisions={"tool.report-summary": "approved"},
            compatibility_decisions={"tool.report-summary": "compatible"},
        )
        self.assertEqual(candidate["fit_score"], 1.0)
        self.assertEqual(candidate["license_status"], "approved")
        self.assertEqual(candidate["provenance"]["commit_sha"], "a" * 40)
        self.assertEqual(candidate["provenance"]["blob_sha"], "b" * 40)

    def test_unknown_trust_and_compatibility_fail_closed(self):
        candidate = manifest_to_candidate(
            manifest(), {"objective": "summarize report"}
        )
        self.assertEqual(candidate["license_status"], "review_required")
        self.assertEqual(candidate["security_status"], "review_required")
        self.assertEqual(candidate["compatibility"], "unknown")

    def test_fit_score_supports_chinese_task_and_manifest_text(self):
        record = manifest(
            name="报告摘要工具",
            description="总结报告内容并提取关键发现。",
            summary="总结报告",
            tags=["报告摘要", "总结"],
            use_cases=["总结报告"],
        )
        candidate = manifest_to_candidate(record, {"objective": "总结报告"})
        self.assertEqual(candidate["fit_score"], 1.0)

    def test_rejects_mutable_or_incomplete_source_provenance(self):
        bad = manifest()
        bad["source"]["commit_sha"] = "main"
        with self.assertRaises(CatalogError):
            manifest_to_candidate(bad, {"objective": "summarize report"})

    def test_loads_phase_one_catalog_envelope(self):
        payload = {"schema_version": "1.0", "source_snapshots": {}, "report": {}, "records": [manifest()]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "catalog.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            records = load_catalog_records(path)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["id"], "tool.report-summary")

    def test_rejects_duplicate_catalog_ids(self):
        payload = {"schema_version": "1.0", "records": [manifest(), manifest()]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "catalog.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(CatalogError):
                load_catalog_records(path)

    def test_routes_catalog_manifest_and_returns_source_trace(self):
        record = manifest()
        result = route_with_catalog(
            {"id": "t2", "objective": "summarize report"},
            Registry(),
            [record],
            license_decisions={record["id"]: "approved"},
            security_decisions={record["id"]: "approved"},
            compatibility_decisions={record["id"]: "compatible"},
        )
        self.assertEqual(result["strategy_source"], "external_capability")
        self.assertEqual(result["plan"][0]["primitive"], record["id"])
        self.assertEqual(result["plan"][0]["provenance"]["repository"], "example/report-tools")
        self.assertFalse(result["execution_authorized"])

    @unittest.skipUnless(os.environ.get("AKB_CATALOG_PATH"), "real AKB snapshot not configured")
    def test_real_phase_one_snapshot_loads_and_routes_fail_closed(self):
        records = load_catalog_records(os.environ["AKB_CATALOG_PATH"])
        self.assertEqual(len(records), 231)
        task = {"id": "real-akb-snapshot", "objective": records[0]["name"]}
        candidates = candidates_from_manifests(records, task)
        self.assertEqual(len(candidates), 231)
        self.assertTrue(all(len(item["provenance"]["commit_sha"]) == 40 for item in candidates))
        result = route_with_catalog(task, Registry(), records)
        self.assertEqual(result["catalog_candidate_count"], 231)
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(result["status"], "abstain")
        self.assertEqual(result["reuse_decision"]["action"], "defer")

    def test_catalog_candidates_are_not_executed_or_auto_trusted(self):
        record = manifest()
        result = route_with_catalog(
            {"id": "t3", "objective": "summarize report"},
            Registry(),
            [record],
        )
        self.assertEqual(result["status"], "abstain")
        self.assertEqual(result["strategy_source"], "human_review")
        self.assertFalse(result["execution_authorized"])


if __name__ == "__main__":
    unittest.main()
