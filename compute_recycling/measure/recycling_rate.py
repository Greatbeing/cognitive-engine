"""Recycling-rate measurement (engine 4), dual-denominator edition.

Definition: docs/RECYCLING-RATE.md. Three conditions on the same
tasks/model/budget -- A from zero, B raw reuse, C recycled (IAS)
reuse. Negative transfer is always reported alongside the rate.

Dual denominators (2026-12-18 compute-economics research): the
compute denominator (avoided compute / historical compute) is for
narrative; it depreciates ~13x/year and its denominator is sunk.
The human-hours denominator (review-free reuse hours saved /
recycling hours invested) is for pricing and acceptance; it does
not depreciate. Both are reported together with their conversion
rate. A measurement without an equal-compute baseline is flagged
invalid and its rates are not claimed: library-learning gains have
been shown to vanish or reverse under equal-compute control.

Survival rule: reuse rows whose asset survived 0 model/API
generations are pending-verification and excluded from the
numerator (counted separately, never silently dropped).
"""
from __future__ import annotations

CONDITIONS = ("A_baseline", "B_raw_reuse", "C_recycled_reuse")


def _countable(row: dict) -> bool:
    gens = row.get("survival_generations")
    return gens is None or gens >= 1


def summarize_run(rows: list[dict], *, equal_compute_baseline: dict | None = None,
                  human_hours_invested: float | None = None) -> dict:
    """rows: {condition, success, cost, negative_transfer,
    human_hours_saved?, human_hours_invested?, survival_generations?,
    equal_compute_baseline?} per task.

    equal_compute_baseline: {budget, model, note} describing the
    equal-compute control arm; may also be carried on any row.
    Mandatory for a claimed rate.
    """
    baseline = equal_compute_baseline or next(
        (r["equal_compute_baseline"] for r in rows if r.get("equal_compute_baseline")), None)
    out: dict = {"equal_compute_baseline": baseline,
                 "measurement_valid": baseline is not None}
    if baseline is None:
        out["invalid_reason"] = ("no equal-compute baseline recorded; "
                                 "rates computed but not claimed")
    for cond in CONDITIONS:
        rs = [r for r in rows if r.get("condition") == cond]
        if not rs:
            out[cond] = {"n": 0}
            continue
        out[cond] = {
            "n": len(rs),
            "success_rate": round(sum(bool(r["success"]) for r in rs) / len(rs), 4),
            "mean_cost": round(sum(r.get("cost", 0) for r in rs) / len(rs), 4),
            "negative_transfer_rate": round(
                sum(bool(r.get("negative_transfer")) for r in rs) / len(rs), 4),
        }
    a, c = out.get("A_baseline", {}), out.get("C_recycled_reuse", {})
    if a.get("n") and c.get("n") and a.get("mean_cost"):
        out["recycling_rate_compute"] = round(1 - c["mean_cost"] / a["mean_cost"], 4)
        out["recycling_rate"] = out["recycling_rate_compute"]  # back-compat alias
        out["quality_noninferior"] = c["success_rate"] >= a["success_rate"]
    c_rows = [r for r in rows if r.get("condition") == "C_recycled_reuse"]
    countable = [r for r in c_rows if _countable(r)]
    out["pending_verification_rows"] = len(c_rows) - len(countable)
    saved = sum(r.get("human_hours_saved", 0) for r in countable)
    invested = human_hours_invested
    if invested is None:
        invested = sum(r.get("human_hours_invested", 0) for r in rows) or None
    if saved and invested:
        out["human_hours_saved"] = round(saved, 4)
        out["human_hours_invested"] = round(invested, 4)
        out["recycling_rate_human"] = round(saved / invested, 4)
    if out.get("recycling_rate_compute") and out.get("recycling_rate_human"):
        out["conversion_rate_human_per_compute"] = round(
            out["recycling_rate_human"] / out["recycling_rate_compute"], 4)
    out["rates_claimed"] = bool(out["measurement_valid"] and
                                ("recycling_rate_compute" in out or
                                 "recycling_rate_human" in out))
    return out
