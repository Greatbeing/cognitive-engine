"""Contract four parts, dual denominators, retirement, survival."""
import unittest

from compute_recycling.measure.recycling_rate import summarize_run
from compute_recycling.measure.retirement import evaluate, retirement_rate
from compute_recycling.registry.store import completeness, contract_parts, validate

BASELINE = {"budget": "equal tokens", "model": "m1", "note": "control arm"}


def asset(**kw):
    a = {"ias_version": "0.1", "id": "x.y", "name": "Y", "version": "0.1.0",
         "purpose": "does a specific useful thing", "kind": "skill",
         "capability": {"summary": "a compact complete description of the capability"},
         "implementation": {"type": "skill", "ref": "skills/y"},
         "lifecycle": "tested", "provenance": {"source": "s", "license": "MIT"}}
    a.update(kw)
    return a


class TestContractParts(unittest.TestCase):
    def test_full_contract_scores_one(self):
        a = asset(contract={"applicability_boundary": ["not for X"],
                            "compact_description": "a compact complete description here",
                            "validation_gate": {"evidence_refs": ["exp/1"]},
                            "retrieval": {"trigger_conditions": ["when Y"]}})
        self.assertEqual(completeness(a), 1.0)
        self.assertTrue(all(contract_parts(a).values()))

    def test_missing_parts_score_fraction(self):
        a = asset()  # description only
        self.assertEqual(completeness(a), 0.25)

    def test_legacy_fields_count(self):
        a = asset(applicability={"not_applicable_when": ["never"]},
                  validation={"evidence_refs": ["e"]},
                  trigger_conditions=["when"])
        self.assertEqual(completeness(a), 1.0)

    def test_schema_accepts_contract_survival_economics(self):
        a = asset(contract={"applicability_boundary": ["b"]},
                  survival={"generations_survived": 2},
                  economics={"human_hours_invested": 3, "reuse_probability": 0.5,
                             "remaining_life_years": 2, "maintenance_rate_annual": 0.28})
        self.assertEqual(validate(a), [])


class TestDualDenominators(unittest.TestCase):
    ROWS = [
        {"condition": "A_baseline", "success": True, "cost": 100},
        {"condition": "C_recycled_reuse", "success": True, "cost": 10,
         "human_hours_saved": 4, "survival_generations": 2},
        {"condition": "C_recycled_reuse", "success": True, "cost": 10,
         "human_hours_saved": 99, "survival_generations": 0},
    ]

    def test_both_rates_and_conversion(self):
        out = summarize_run(self.ROWS, equal_compute_baseline=BASELINE,
                            human_hours_invested=2)
        self.assertEqual(out["recycling_rate_compute"], 0.9)
        self.assertEqual(out["recycling_rate_human"], 2.0)  # 0-gen row excluded
        self.assertEqual(out["pending_verification_rows"], 1)
        self.assertAlmostEqual(out["conversion_rate_human_per_compute"], 2.2222)
        self.assertTrue(out["rates_claimed"])

    def test_no_baseline_not_claimed(self):
        out = summarize_run(self.ROWS, human_hours_invested=2)
        self.assertFalse(out["measurement_valid"])
        self.assertFalse(out["rates_claimed"])
        self.assertIn("equal-compute", out["invalid_reason"])


class TestRetirement(unittest.TestCase):
    def test_keep_when_savings_dominate(self):
        a = asset(economics={"human_hours_invested": 2, "reuse_probability": 0.9,
                             "remaining_life_years": 3,
                             "human_hours_saved_per_reuse": 5})
        self.assertEqual(evaluate(a)["verdict"], "keep")

    def test_retire_when_maintenance_dominates(self):
        a = asset(economics={"human_hours_invested": 10, "reuse_probability": 0.1,
                             "remaining_life_years": 1,
                             "human_hours_saved_per_reuse": 1})
        self.assertEqual(evaluate(a)["verdict"], "retire")

    def test_unknown_without_economics(self):
        self.assertEqual(evaluate(asset())["verdict"], "unknown")

    def test_retirement_rate(self):
        assets = [asset(lifecycle="retired"), asset(), asset(), asset()]
        self.assertEqual(retirement_rate(assets)["retirement_rate"], 0.25)


if __name__ == "__main__":
    unittest.main()
