"""Retirement economics: when keeping an asset costs more than it saves.

Criterion (2026-12-18 compute-economics research): recycling pays
when recycling cost (validation + contract hours) is below
remaining life x maintenance-debt interest x reuse probability.
Maintenance debt interest is empirically 23-33% of human hours per
year. Retirement is a first-class outcome: an unexercised option
abandoned in time saves the interest. The retirement rate is
reported alongside the recycling rate so the metric cannot reward
hoarding (a ruler that only counts retention manufactures retention).
"""
from __future__ import annotations

DEFAULT_MAINTENANCE_RATE = 0.28  # midpoint of the 23-33%/yr empirical band


def evaluate(asset: dict) -> dict:
    """Judge one asset from its economics block. Missing inputs are
    reported as unknown, never defaulted into a verdict."""
    eco = asset.get("economics") or {}
    invested = eco.get("human_hours_invested")
    prob = eco.get("reuse_probability")
    life = eco.get("remaining_life_years")
    rate = eco.get("maintenance_rate_annual", DEFAULT_MAINTENANCE_RATE)
    saved_per_reuse = eco.get("human_hours_saved_per_reuse")
    out = {"id": asset.get("id"), "maintenance_rate_annual": rate}
    if invested is None or prob is None or life is None:
        out["verdict"] = "unknown"
        out["reason"] = "economics incomplete (need human_hours_invested, reuse_probability, remaining_life_years)"
        return out
    # Expected avoided cost over remaining life, in human hours.
    # Without a per-reuse saving estimate, value the asset at its
    # invested hours (the revalidation it spares a reuser).
    unit = saved_per_reuse if saved_per_reuse is not None else invested
    expected_saved = prob * unit * life
    maintenance = rate * invested * life
    out.update({"expected_saved_hours": round(expected_saved, 4),
                "maintenance_hours": round(maintenance, 4),
                "net_hours": round(expected_saved - maintenance - invested, 4)})
    out["verdict"] = "keep" if out["net_hours"] > 0 else "retire"
    out["reason"] = ("expected review-free savings exceed maintenance "
                     "interest plus recycling cost" if out["verdict"] == "keep"
                     else "maintenance interest plus recycling cost exceed "
                          "expected review-free savings")
    return out


def retirement_rate(assets: list[dict]) -> dict:
    total = len(assets)
    retired = sum(1 for a in assets if a.get("lifecycle") == "retired")
    return {"total": total, "retired": retired,
            "retirement_rate": round(retired / total, 4) if total else None}
