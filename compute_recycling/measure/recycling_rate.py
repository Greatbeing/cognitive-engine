"""Recycling-rate measurement (engine ④).

Definition: docs/RECYCLING-RATE.md. Three conditions on the same
tasks/model/budget — A from zero, B raw reuse, C recycled (IAS)
reuse. C must beat A on full lifecycle cost at non-inferior quality,
and beat B to prove extraction+validation adds value. Negative
transfer is always reported alongside the rate.

Stage 1 ships the accounting structure; the first real A/B/C run is
stage 2 and its numbers will be published with negative results.
"""
from __future__ import annotations

CONDITIONS = ("A_baseline", "B_raw_reuse", "C_recycled_reuse")


def summarize_run(rows: list[dict]) -> dict:
    """rows: {condition, success, cost, negative_transfer} per task."""
    out: dict = {}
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
        out["recycling_rate"] = round(1 - c["mean_cost"] / a["mean_cost"], 4)
        out["quality_noninferior"] = c["success_rate"] >= a["success_rate"]
    return out
