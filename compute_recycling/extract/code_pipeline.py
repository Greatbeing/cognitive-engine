"""One-command code-asset pipeline: scan -> sandbox validate -> IAS records + bundles.

    build_code_assets(repo, out_dir, owner="local", timeout=60)

Writes ``out_dir/code-assets.json`` (IAS v0.1; every record schema-validated) and
materialised self-contained bundles under ``out_dir/bundles/<id>/``. Assets that
fail their oracle are kept with ``lifecycle: retired`` and a ``negative_results``
entry — negative results are assets too.

Output is meant for a dedicated directory (default ``runs/code-assets/``); it is
not merged into the shipped ``assets/`` registry, whose counts are guarded by
``check-docs``.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from ..registry.store import validate
from ..validate.sandbox import apply_evidence, validate_code_asset
from .repo_scan import scan_repo


def build_code_assets(repo: str | Path, out_dir: str | Path, owner: str = "local", timeout: int = 60,
                      log=None) -> dict:
    repo = Path(repo).resolve()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    candidates = scan_repo(repo, owner=owner)
    if log:
        log(f"scan: {len(candidates)} code candidate(s) in {repo}")
    assets, bundles = [], out / "bundles"
    for i, asset in enumerate(candidates, 1):
        ev = validate_code_asset(asset, repo_root=repo, bundle_dir=bundles, timeout=timeout)
        apply_evidence(asset, ev)
        # the verified/self-healed file manifest travels with the asset (content-addressed view)
        asset["implementation"]["files"] = ev.get("files", [])
        if ev.get("bundle"):
            asset["implementation"]["bundle"] = f"bundles/{Path(ev['bundle']).name}"
        assets.append(asset)
        if log:
            log(f"  [{i}/{len(candidates)}] {asset['id']}: {asset['lifecycle']} "
                f"({ev['status']}, {ev.get('tests_run')} tests, {ev['duration_s']}s, healed {len(ev.get('healed', []))})")
    invalid = [(a["id"], errs) for a in assets if (errs := validate(a))]
    if invalid:
        raise ValueError(f"pipeline produced schema-invalid assets: {invalid[:3]}")
    passed = [a for a in assets if a["lifecycle"] == "tested"]
    doc = {"ias_version": "0.1", "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
           "source": str(repo), "assets": assets}
    path = out / "code-assets.json"
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    stats = {
        "candidates": len(candidates), "tested": len(passed),
        "retired": len(assets) - len(passed), "tests_pinned": sum((a["oracle"].get("n_tests") or 0) for a in passed),
        "loc": sum((a["implementation"].get("loc") or 0) for a in passed),
        "verify_tokens": 0,
        "verify_seconds": round(sum((a["validation"].get("last_result") or {}).get("duration_s", 0) for a in assets), 3),
        "evidence_path": str(path),
    }
    return {"assets": assets, "stats": stats, "out": str(out)}
