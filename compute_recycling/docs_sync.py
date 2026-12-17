"""Doc/registry drift guard.

The project's credibility claim is "we measure honestly". A registry whose
documented counts (README, STATS.json) disagree with the actual registry
undermines that. This module derives the canonical numbers from the registry
itself (the source of truth) and reports whether the docs agree. It never
hardcodes expected counts, so the only thing that can drift out of sync is the
docs -- which is exactly what CI should catch.

Usage:
    from compute_recycling.docs_sync import check
    ok, lines = check()          # True when README + STATS match the registry
CLI:
    cr check-docs
"""
from __future__ import annotations

import ast
import json
import re
from pathlib import Path

from .registry.store import Registry

ROOT = Path(__file__).resolve().parent.parent


def _count_tests(path: Path) -> int:
    """Count test functions in a test file via AST (strings/comments are not tests)."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except Exception:
        return len(re.findall(r"def test_", path.read_text(encoding="utf-8")))
    return sum(1 for n in ast.walk(tree)
               if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_"))


def _count_file(path: Path) -> int:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return len(data)
    if isinstance(data, dict) and ("assets" in data or "primitives" in data):
        return len(data.get("assets") or data["primitives"])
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
        "families": len({p.get("family") for p in reg.primitives.values() if p.get("family")}),
        "tested": lc.get("tested", 0),
        "draft": lc.get("draft", 0),
        "retired": lc.get("retired", 0),
        "tested_families": len({p.get("family") for p in reg.primitives.values()
                                if p.get("lifecycle") == "tested" and p.get("family")}),
        "tested_family_names": sorted({p.get("family") for p in reg.primitives.values()
                                       if p.get("lifecycle") == "tested" and p.get("family")}),
    }


def check(registry_dir=ROOT / "assets") -> tuple[bool, list[str]]:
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

    m = re.search(r"Current registry: (\d+) assets \((\d+) writing-engines atoms \+ (\d+) general",
                  readme)
    if m:
        expect("README total", int(m.group(1)), c["total"])
        expect("README domain", int(m.group(2)), c["domain"])
        expect("README general", int(m.group(3)), c["general"])
    else:
        ok = False
        lines.append("FAIL README registry line: pattern not found")

    m = re.search(r"(\d+) families, \*\*(\d+) tested\*\* atoms, (\d+) draft,\s*(\d+) retired",
                  readme)
    if m:
        expect("README families", int(m.group(1)), c["families"])
        expect("README tested", int(m.group(2)), c["tested"])
        expect("README draft", int(m.group(3)), c["draft"])
        expect("README retired", int(m.group(4)), c["retired"])
    else:
        ok = False
        lines.append("FAIL README lifecycle line: pattern not found")

    m = re.search(r"Tested families \((\d+)\): (.+?)\.\n", readme, re.S)
    if m:
        expect("README tested_families", int(m.group(1)), c["tested_families"])
        listed = [x.strip() for x in m.group(2).replace("\n", "").split("、") if x.strip()]
        match = sorted(listed) == c["tested_family_names"]
        ok = ok and match
        lines.append(f"{'PASS' if match else 'FAIL'} README tested family names: "
                     f"doc={sorted(listed)} registry={c['tested_family_names']}")
    else:
        ok = False
        lines.append("FAIL README tested families: pattern not found")

    m = re.search(r"tests/\s+(\d+) unit tests", readme)
    if m:
        actual = sum(_count_tests(p) for p in sorted((ROOT / "tests").glob("test_*.py")))
        expect("README test count", int(m.group(1)), actual)

    manifesto = (ROOT / "COMPUTE-RECYCLING.md").read_text(encoding="utf-8")
    m = re.search(r"(\d+) tested / (\d+) draft / (\d+) retired", manifesto)
    if m:
        expect("MANIFESTO tested", int(m.group(1)), c["tested"])
        expect("MANIFESTO draft", int(m.group(2)), c["draft"])
        expect("MANIFESTO retired", int(m.group(3)), c["retired"])

    for k in ("tested", "draft", "retired", "general", "tested_families"):
        if k in stats:
            expect(f"STATS {k}", stats[k], c[k])

    return ok, lines
