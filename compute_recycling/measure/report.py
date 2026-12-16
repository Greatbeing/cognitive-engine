"""Render a recycling-rate summary as Markdown."""
from __future__ import annotations


def render(summary: dict) -> str:
    lines = ["# Recycling rate report", "",
             "| condition | n | success | mean cost | negative transfer |",
             "|---|---|---|---|---|"]
    for cond, s in summary.items():
        if isinstance(s, dict) and s.get("n"):
            lines.append(f"| {cond} | {s['n']} | {s['success_rate']} | "
                         f"{s['mean_cost']} | {s['negative_transfer_rate']} |")
    if "recycling_rate" in summary:
        lines += ["", f"Recycling rate (1 - C_cost/A_cost): **{summary['recycling_rate']}**",
                  f"Quality non-inferior: {summary['quality_noninferior']}"]
    else:
        lines += ["", "No A/C pair yet — no recycling rate is claimed."]
    return "\n".join(lines) + "\n"
