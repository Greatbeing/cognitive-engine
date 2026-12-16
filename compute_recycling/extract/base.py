"""Extractor adapter contract.

An extractor turns a historical project into candidate IAS assets:
scan(source) -> list of candidate asset dicts (lifecycle=candidate or
draft), each carrying provenance (source, source_ref, source_version,
license). Extraction never promotes: validation and curation decide
grades. Quality filter (from CONTRIBUTING): >=2 procedure steps,
trigger conditions, failure modes, testable output — assets that
cannot meet it stay candidates, they are not silently upgraded.
"""
from __future__ import annotations

from pathlib import Path
from typing import Protocol


class Extractor(Protocol):
    name: str

    def scan(self, source: str | Path) -> list[dict]:
        """Return candidate IAS asset dicts extracted from source."""
        ...
