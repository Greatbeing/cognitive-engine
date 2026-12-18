"""Render a recycling-rate summary as Markdown (dual denominators)."""
from __future__ import annotations


def render(summary: dict) -> str:
    lines = ["# Recycling rate report", "",
             "| condition | n | success | mean cost | negative transfer |",
             "|---|---|---|---|---|"]
    for cond, s in summary.items():
        if isinstance(s, dict) and s.get("n"):
            lines.append(f"| {cond} | {s['n']} | {s['success_rate']} | "
                         f"{s['mean_cost']} | {s['negative_transfer_rate']} |")
    if "recycling_rate_compute" in summary:
        lines += ["", f"Recycling rate, compute denominator "
                      f"(1 - C_cost/A_cost): **{summary['recycling_rate_compute']}**",
                  f"Quality non-inferior: {summary['quality_noninferior']}"]
    if "recycling_rate_human" in summary:
        lines += [f"Recycling rate, human-hours denominator "
                  f"({summary['human_hours_saved']}h saved / "
                  f"{summary['human_hours_invested']}h invested): "
                  f"**{summary['recycling_rate_human']}**"]
    if "conversion_rate_human_per_compute" in summary:
        lines += [f"Conversion (human per compute): "
                  f"{summary['conversion_rate_human_per_compute']}"]
    if summary.get("pending_verification_rows"):
        lines += [f"Pending-verification rows excluded from numerator "
                  f"(0 survived generations): {summary['pending_verification_rows']}"]
    if not summary.get("measurement_valid", True):
        lines += ["", "**Not claimed:** " + summary.get("invalid_reason", "invalid measurement")]
    elif "recycling_rate_compute" not in summary and "recycling_rate_human" not in summary:
        lines += ["", "No A/C pair yet -- no recycling rate is claimed."]
    return "\n".join(lines) + "\n"
