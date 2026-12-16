"""Extractor adapter #1: writing-engines atoms -> IAS assets.

First recycling source. Generic repo scanning lands in repo_scan.py (stage 2);
this adapter proves the extraction contract on a real, controlled source.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from ..registry.store import Registry, completeness

# ------------------------------------------------------------ importer: writing-engines atoms -> primitives
FIELD_RE = re.compile(r"\*\*(族|定义|原文证据|白话示范|常见错误|触发|何时用|适用|操作|步骤)\*\*[：:]\s*(.+?)(?=\n\*\*[^*]+\*\*[：:]|\n#|\n---|\Z)", re.S)


def _section(text: str, heading: str) -> str:
    h = heading.strip()
    i = text.find(h)
    if i < 0:
        return ""
    level = len(h) - len(h.lstrip("#"))
    rest = text[i + len(h):]
    m = re.search(r"\n#{1,%d}[ \d]" % max(level, 1), rest)
    return rest[: m.start()] if m else rest


def _table_fields(text: str, num: str, name: str) -> dict:
    """Fallback for table-format atom files: | n | name | definition | example | family | and
    misuse rows | n name | error | fix |."""
    out = {}
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 4 and cells[0] == num and cells[1] == name and "定义" not in out:
            out["定义"] = cells[2]
            out["白话示范"] = cells[3]
        elif len(cells) >= 3 and cells[0] == f"{num} {name}" and "常见错误" not in out:
            out["常见错误"] = cells[1] + "——" + cells[2]
    return out


def _split_steps(definition: str) -> list[str]:
    parts = [s.strip(" 。；;") for s in re.split(r"[。；;]|→|->", definition) if s.strip(" 。；;")]
    return parts or [definition.strip()]


def import_writing_engines(we_root: str | Path) -> Registry:
    we_root = Path(we_root)
    atoms = json.loads((we_root / "atoms" / "index.json").read_text(encoding="utf-8"))
    reg = Registry()
    cache: dict[str, str] = {}
    for a in atoms:
        f = a["file"]
        if f not in cache:
            fp = we_root / f
            cache[f] = fp.read_text(encoding="utf-8") if fp.exists() else ""
        fields = {k: " ".join(v.split()) for k, v in FIELD_RE.findall(_section(cache[f], a["heading"]))}
        if not fields.get("定义"):
            fields.update(_table_fields(cache[f], a["id"].split(".")[1], a["name"].strip()))
        definition = fields.get("定义") or a["name"]
        engine, num = a["id"].split(".")
        prim = {
            "ias_version": "0.1",
            "id": f"we.{engine}.a{num}",
            "name": a["name"].strip(),
            "version": "0.1.0",
            "purpose": definition,
            "family": a["family"],
            "kind": "skill",
            "domain": "writing",
            "tags": [a["engine"], f"family:{a['family']}", "origin:domain"],
            "capability": {"summary": definition},
            "implementation": {"type": "prompt", "ref": f"{f}#{a['heading'].strip()}"},
            "procedure": _split_steps(definition),
            "failure_modes": [fields["常见错误"]] if fields.get("常见错误") else [],
            "examples": [fields["白话示范"]] if fields.get("白话示范") else [],
            "lifecycle": "draft",
            "provenance": {"source": "writing-engines", "source_ref": f"{f}#{a['heading'].strip()}",
                           "license": "MIT", "evidence": fields.get("原文证据", "")},
        }
        trig = fields.get("触发") or fields.get("何时用") or fields.get("适用")
        if trig:
            prim["trigger_conditions"] = [trig]
            prim["capability"]["trigger_conditions"] = [trig]
        prim["completeness"] = completeness(prim)
        reg.add(prim)
    return reg
