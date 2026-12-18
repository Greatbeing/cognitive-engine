"""Asset registry store: load, validate (IAS), index."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "schema" / "ias.schema.json"
OPTIONAL_SPEC_FIELDS = ["trigger_conditions", "preconditions", "inputs", "outputs", "postconditions",
                        "evaluation", "failure_modes", "resource_profile", "safety_constraints", "transfer"]


# ------------------------------------------------------------ validation (minimal JSON-Schema subset)
def _check(value, schema, path, errors):
    if "const" in schema and value != schema["const"]:
        errors.append(f"{path}: expected {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {value!r} not in {schema['enum']}")
    t = schema.get("type")
    types = {"object": dict, "array": list, "string": str, "number": (int, float), "integer": int, "boolean": bool}
    if t and not isinstance(value, types[t]):
        errors.append(f"{path}: expected {t}")
        return
    if t == "string":
        if len(value) < schema.get("minLength", 0):
            errors.append(f"{path}: too short")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{path}: {value!r} !~ {schema['pattern']}")
    if t in ("number", "integer"):
        if value < schema.get("minimum", float("-inf")) or value > schema.get("maximum", float("inf")):
            errors.append(f"{path}: out of range")
    if t == "array":
        if len(value) < schema.get("minItems", 0):
            errors.append(f"{path}: needs >= {schema['minItems']} items")
        for i, v in enumerate(value):
            _check(v, schema.get("items", {}), f"{path}[{i}]", errors)
    if t == "object":
        for r in schema.get("required", []):
            if r not in value:
                errors.append(f"{path}.{r}: required")
        props = schema.get("properties", {})
        for k, v in value.items():
            if k in props:
                _check(v, props[k], f"{path}.{k}", errors)
            elif isinstance(schema.get("additionalProperties"), dict):
                _check(v, schema["additionalProperties"], f"{path}.{k}", errors)


def validate(prim: dict, schema: dict | None = None) -> list[str]:
    schema = schema or json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    errors: list[str] = []
    _check(prim, schema, "$", errors)
    return errors


def contract_parts(prim: dict) -> dict:
    """The four contract parts (2026-12-18 mechanism-and-contract
    research): applicability boundary, compact complete description,
    intake validation gate, selective retrieval. Missing any one,
    the recycling rate can go below zero. Accepts both the explicit
    `contract` block and the legacy fields that already carried
    each part."""
    contract = prim.get("contract") or {}
    applicability = prim.get("applicability") or {}
    capability = prim.get("capability") or {}
    validation = prim.get("validation") or {}
    boundary = bool(contract.get("applicability_boundary")
                    or applicability.get("not_applicable_when")
                    or applicability.get("preconditions")
                    or prim.get("preconditions"))
    summary = contract.get("compact_description") or capability.get("summary") or ""
    description = bool(summary and prim.get("purpose")
                       and prim["purpose"] != prim.get("name")
                       and len(summary) >= 20)
    gate = contract.get("validation_gate") or {}
    validation_gate = bool(gate.get("evidence_refs") or validation.get("evidence_refs")
                           or prim.get("reviewed"))
    retrieval = contract.get("retrieval") or {}
    selective = bool(retrieval.get("trigger_conditions")
                     or prim.get("trigger_conditions")
                     or capability.get("trigger_conditions"))
    return {"applicability_boundary": boundary,
            "compact_description": description,
            "validation_gate": validation_gate,
            "selective_retrieval": selective}


def completeness(prim: dict) -> float:
    """Contract completeness: fraction of the four parts present.
    (Replaces the old optional-field fill rate, which rewarded
    volume over contract quality.)"""
    parts = contract_parts(prim)
    return round(sum(parts.values()) / len(parts), 2)


def survival_generations(prim: dict):
    """Model/API generations survived; None when unrecorded.
    0 = pending verification, excluded from rate numerators."""
    survival = prim.get("survival") or {}
    return survival.get("generations_survived")


# ------------------------------------------------------------ registry
@dataclass
class Registry:
    primitives: dict[str, dict] = field(default_factory=dict)

    @classmethod
    def load(cls, path: str | Path, *, skip_duplicates: bool = False) -> "Registry":
        path = Path(path)
        files = sorted(path.rglob("*.json")) if path.is_dir() else [path]
        reg = cls()
        for f in files:
            if f.name == "STATS.json":  # artifact, not a registry
                continue
            data = json.loads(f.read_text(encoding="utf-8"))
            prims = data if isinstance(data, list) else data.get("assets") or data.get("primitives")
            if prims is None:  # a stats/artifact file, not a primitive collection
                continue
            for p in prims:
                try:
                    reg.add(p)
                except ValueError:
                    if not skip_duplicates:
                        raise
        return reg

    def add(self, prim: dict) -> None:
        if prim["id"] in self.primitives:
            raise ValueError(f"duplicate id {prim['id']}")
        self.primitives[prim["id"]] = prim

    def get(self, pid: str) -> dict:
        return self.primitives[pid]

    def __len__(self):
        return len(self.primitives)

    def lint(self) -> dict[str, list[str]]:
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        return {pid: e for pid, p in self.primitives.items() if (e := validate(p, schema))}

    def families(self) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for pid, p in self.primitives.items():
            out.setdefault(p["family"], []).append(pid)
        return out

    def search(self, *, family=None, tag=None, domain=None, kind=None, min_lifecycle=None):
        order = ["proposed", "draft", "tested", "validated", "stable"]
        for p in self.primitives.values():
            if family and p["family"] != family: continue
            if tag and tag not in p.get("tags", []): continue
            if domain and p.get("domain") != domain: continue
            if kind and p.get("kind") != kind: continue
            if min_lifecycle and (p["lifecycle"] not in order or order.index(p["lifecycle"]) < order.index(min_lifecycle)): continue
            yield p

    def dump(self, path: str | Path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps({"ias_version": "0.1", "assets": list(self.primitives.values())},
                                         ensure_ascii=False, indent=1), encoding="utf-8")
