"""Generic repository scanner — stage 2.

Planned: input any GitHub repo -> candidate capability list
(rules + LLM assist, human confirmation), with license/provenance
collection and duplicate detection. Until then this module only
inventories a local checkout so the CLI surface exists and is honest
about what it does not yet do.
"""
from __future__ import annotations

from pathlib import Path

SKIP = {".git", "__pycache__", "node_modules", ".venv"}


def inventory(root: str | Path) -> dict:
    root = Path(root)
    files = [p for p in root.rglob("*") if p.is_file()
             and not any(part in SKIP for part in p.parts)]
    by_ext: dict[str, int] = {}
    for p in files:
        by_ext[p.suffix or "(none)"] = by_ext.get(p.suffix or "(none)", 0) + 1
    return {"root": str(root), "files": len(files), "by_extension": by_ext,
            "status": "inventory only; capability extraction is stage 2"}
