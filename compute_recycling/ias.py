"""IAS (Intelligence Asset Standard) v0.1 — validation entry point.

The schema lives in schema/ias.schema.json; this module is the stable
import surface so callers do not depend on registry internals.
Required fields are only what real assets can already supply;
evidence-backed fields are optional and tracked via completeness.
See docs/IAS.md.
"""
from __future__ import annotations

from .registry.store import validate, completeness, contract_parts, survival_generations, SCHEMA_PATH

IAS_VERSION = "0.1"
__all__ = ["validate", "completeness", "contract_parts", "survival_generations", "SCHEMA_PATH", "IAS_VERSION"]
