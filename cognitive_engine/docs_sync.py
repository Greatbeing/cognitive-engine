"""Doc/registry drift guard.

The project's credibility claim is "we measure honestly". A registry whose
documented counts (README, STATS.json) disagree with the actual registry
undermines that. This module derives the canonical numbers from the registry
itself (the source of truth) and reports whether the docs agree. It never
hardcodes expected counts, so the only thing that can drift out of sync is the
docs -- which is exactly what CI should catch.

Usage:
    from cognitive_engine.docs_sync import check
    ok, lines = check()          # True when README + STATS match the registry
CLI:
    python -m cognitive_engine check-docs
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .registry import Registry

ROOT = Path(__file__).resolve().parent.parent


def _count_file(path: Path) -> int:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return len(data)
    if isinstance(data, dict) and "primitives" in data:
        return len(data["primitives"])
    # assume a dict-of-atoms collection
    return len(data)


def canonical(registry_dir) -> dict:
    """Compute the source-of-truth counts from the live registry."""
    reg = Registry.load(registry_dir)
    lc: dict[str, int] = {}
    for p in reg.primitives.values():
        k = p.get("lifecycle", "(none)")
        lc[k] = lc.get(k, 0) + 1
    return {
        "total": len(reg.primitives),
        "domain": _count_file(Path(registry_dir) / "writing-engines.json"),
        "general": _count_file(Path(registry_dir) / "general.json"),
        "core": _count_file(Path(registry_dir) / "core-proposal.json"),
        "families": len({p.get("family") for p in reg.primitives.values() if p.get("family")}),
        "tested": lc.get("tested", 0),
        "draft": lc.get("draft", 0),
        "retired": lc.get("retired", 0),
        "tested_families": len({p.get("family") for p in reg.primitives.values()
                                if p.get("lifecycle") == "tested" and p.get("family")}),
    }


def check(registry_dir=ROOT / "registry") -> tuple[bool, list[str]]:
    c = canonical(registry_dir)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    stats = json.loads((ROOT / "STATS.json").read_text(encoding="utf-8"))
    lines: list[str] = []
    ok = True

    def expect(label, got, want):
        nonlocal ok
        match = got == want
        ok = ok and match
        lines.append(f"{'PASS' if match else 'FAIL'} {label}: doc={got} registry={want}")

    m = re.search(r"validate the primitive registry \("
                  r"(\d+) primitives: (\d+) domain \+ (\d+) general, (\d+) families", readme)
    if m:
        expect("README total", int(m.group(1)), c["total"])
        expect("README domain", int(m.group(2)), c["domain"])
        expect("README general", int(m.group(3)), c["general"])
        expect("README families", int(m.group(4)), c["families"])
    else:
        ok = False
        lines.append("FAIL README lint line: pattern not found")

    m = re.search(r"(\d+) domain atoms imported from writing-engines", readme)
    if m:
        expect("README we-import", int(m.group(1)), c["domain"])

    m = re.search(r"curated (\d+)-atom proposed core", readme)
    if m:
        expect("README core-proposal", int(m.group(1)), c["core"])

    m = re.search(r"\*\*(\d+) tested\*\* atoms \(.*?\), (\d+) draft, (\d+) retired", readme, re.S)
    if m:
        expect("README tested", int(m.group(1)), c["tested"])
        expect("README draft", int(m.group(2)), c["draft"])
        expect("README retired", int(m.group(3)), c["retired"])

    for k in ("tested", "draft", "retired", "general", "tested_families"):
        if k in stats:
            expect(f"STATS {k}", stats[k], c[k])

    return ok, lines
