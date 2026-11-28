"""Read-only adapter from AI Knowledge Bank Manifest snapshots.

The adapter consumes an exported catalog JSON document (the output of
AI-Knowledge-Bank/scripts/phase1-import.mjs). It validates provenance and maps
records into the explicit candidate contract used by Reuse Policy.

It does not fetch remote repositories, execute source code, install dependencies,
or grant execution permission. License, security, and compatibility decisions
must be supplied explicitly by a reviewer/policy layer; unknown values fail closed.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Mapping

_SHA40 = re.compile(r"^[a-f0-9]{40}$")
_SHA64 = re.compile(r"^[a-f0-9]{64}$")
_WORD = re.compile(r"[a-z0-9][a-z0-9._+-]*", re.I)
_CJK = re.compile(r"[\\u3400-\\u9fff]+")
_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from",
    "how", "in", "into", "is", "of", "on", "or", "the", "to", "with",
    "帮我", "如何", "进行", "一个", "这个", "以及", "完成",
}


class CatalogError(ValueError):
    """Raised when a catalog snapshot or manifest is malformed."""


def load_catalog_records(path: str | Path) -> list[dict[str, Any]]:
    """Load records from a deterministic AKB importer JSON snapshot."""
    source = Path(path)
    try:
        payload = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CatalogError(f"cannot read catalog snapshot: {exc}") from exc
    if not isinstance(payload, dict) or payload.get("schema_version") != "1.0":
        raise CatalogError("catalog snapshot must be an object with schema_version '1.0'")
    records = payload.get("records")
    if not isinstance(records, list):
        raise CatalogError("catalog snapshot must contain a records array")
    if any(not isinstance(record, dict) for record in records):
        raise CatalogError("every catalog record must be an object")
    ids = [record.get("id") for record in records]
    if any(not isinstance(value, str) or not value for value in ids):
        raise CatalogError("every catalog record must have a non-empty id")
    if len(set(ids)) != len(ids):
        raise CatalogError("catalog record IDs must be unique")
    return records


def _validate_manifest(manifest: Mapping[str, Any]) -> None:
    required = ("id", "name", "kind", "description", "source", "lifecycle", "content_hash")
    missing = [key for key in required if key not in manifest]
    if missing:
        raise CatalogError(f"manifest missing required fields: {', '.join(missing)}")
    source = manifest.get("source")
    if not isinstance(source, dict):
        raise CatalogError(f"{manifest['id']}: source must be an object")
    for key in ("repository", "path", "commit_sha", "blob_sha", "url"):
        if not source.get(key):
            raise CatalogError(f"{manifest['id']}: source.{key} is required")
    if not _SHA40.fullmatch(str(source["commit_sha"])):
        raise CatalogError(f"{manifest['id']}: source.commit_sha must be an immutable 40-character SHA")
    if not _SHA40.fullmatch(str(source["blob_sha"])):
        raise CatalogError(f"{manifest['id']}: source.blob_sha must be a 40-character SHA")
    if not _SHA64.fullmatch(str(manifest["content_hash"])):
        raise CatalogError(f"{manifest['id']}: content_hash must be a SHA-256 digest")


def _tokens(value: Any) -> set[str]:
    if isinstance(value, (list, tuple, set)):
        text = " ".join(str(item) for item in value)
    else:
        text = str(value or "")
    tokens = {token.casefold() for token in _WORD.findall(text)
              if token.casefold() not in _STOP_WORDS and len(token) > 1}
    # Preserve Chinese-language retrieval with overlapping character bigrams.
    # This is a deterministic baseline, not a substitute for evaluated semantic search.
    for segment in _CJK.findall(text):
        if len(segment) == 1:
            tokens.add(segment)
        else:
            tokens.update(segment[index:index + 2] for index in range(len(segment) - 1))
    return tokens


def _fit_score(task: Mapping[str, Any], manifest: Mapping[str, Any]) -> float:
    required = task.get("required_capabilities") or []
    query = set()
    for item in required:
        query.update(_tokens(item))
    if not query:
        query = _tokens(task.get("objective", ""))
    if not query:
        return 0.0

    searchable = {
        "name": manifest.get("name", ""),
        "description": manifest.get("description", ""),
        "summary": manifest.get("summary", ""),
        "tags": manifest.get("tags", []),
        "use_cases": manifest.get("use_cases", []),
        "inputs": [item.get("name", "") for item in manifest.get("inputs", []) if isinstance(item, dict)],
        "outputs": [item.get("name", "") for item in manifest.get("outputs", []) if isinstance(item, dict)],
    }
    available = _tokens(searchable)
    return round(len(query.intersection(available)) / len(query), 4)


def manifest_to_candidate(
    manifest: Mapping[str, Any],
    task: Mapping[str, Any],
    *,
    license_decisions: Mapping[str, str] | None = None,
    security_decisions: Mapping[str, str] | None = None,
    compatibility_decisions: Mapping[str, str] | None = None,
    composition_decisions: Mapping[str, bool] | None = None,
) -> dict[str, Any]:
    """Map one Manifest to a fail-closed Reuse Policy candidate.

    Reviewer decisions are keyed by manifest ID. Source metadata is never
    interpreted as proof of license compatibility, security approval, or
    task-interface compatibility.
    """
    _validate_manifest(manifest)
    cid = str(manifest["id"])
    source = manifest["source"]
    verification = manifest.get("verification") or {}
    if not isinstance(verification, dict):
        raise CatalogError(f"{cid}: verification must be an object")

    return {
        "id": cid,
        "fit_score": _fit_score(task, manifest),
        "lifecycle": manifest.get("maturity", "unknown"),
        "verification_status": verification.get("status", "unverified"),
        "license_status": (license_decisions or {}).get(cid, "review_required"),
        "security_status": (security_decisions or {}).get(cid, "review_required"),
        "compatibility": (compatibility_decisions or {}).get(cid, "unknown"),
        "capabilities": sorted(set(
            [str(value) for value in manifest.get("tags", [])]
            + [str(value) for value in manifest.get("use_cases", [])]
        )),
        "composable": (composition_decisions or {}).get(cid, False) is True,
        "provenance": {
            "repository": source["repository"],
            "path": source["path"],
            "commit_sha": source["commit_sha"],
            "blob_sha": source["blob_sha"],
            "url": source["url"],
            "content_hash": manifest["content_hash"],
            "license": source.get("license", "unknown"),
            "license_status": source.get("license_status", "unknown"),
            "version": manifest.get("version"),
        },
    }


def candidates_from_manifests(
    manifests: list[Mapping[str, Any]],
    task: Mapping[str, Any],
    **decisions: Any,
) -> list[dict[str, Any]]:
    """Convert a catalog record list without executing or mutating any asset."""
    candidates = [
        manifest_to_candidate(manifest, task, **decisions)
        for manifest in manifests
    ]
    ids = [candidate["id"] for candidate in candidates]
    if len(set(ids)) != len(ids):
        raise CatalogError("candidate IDs must be unique")
    return candidates


def route_with_catalog(
    task: dict | str,
    registry: Any,
    manifests: list[Mapping[str, Any]],
    *,
    license_decisions: Mapping[str, str] | None = None,
    security_decisions: Mapping[str, str] | None = None,
    compatibility_decisions: Mapping[str, str] | None = None,
    composition_decisions: Mapping[str, bool] | None = None,
    evidence: Any = None,
    mode: str = "composition",
    log_path: str | Path | None = None,
) -> dict[str, Any]:
    """Run reuse-first routing against actual AKB Manifest records."""
    from .router import route_with_reuse

    from .router import normalize
    normalized = normalize(task)
    candidates = candidates_from_manifests(
        manifests,
        normalized,
        license_decisions=license_decisions,
        security_decisions=security_decisions,
        compatibility_decisions=compatibility_decisions,
        composition_decisions=composition_decisions,
    )
    result = route_with_reuse(
        normalized, registry, candidates, evidence, mode=mode, log_path=log_path
    )
    by_id = {candidate["id"]: candidate for candidate in candidates}
    for step in result.get("plan", []):
        candidate = by_id.get(step.get("primitive"))
        if candidate:
            step["provenance"] = candidate["provenance"]
    result["catalog_source"] = "ai-knowledge-bank-manifest-snapshot"
    result["catalog_candidate_count"] = len(candidates)
    result["execution_authorized"] = False
    return result
