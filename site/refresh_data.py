"""Refresh the site's committed data snapshot from real `cr code-build` outputs.

Usage (from the repository root):

    cr code-build ../geointel        --owner greatbeing --out runs/code-assets-geointel
    cr code-build ../stockintel      --owner greatbeing --out runs/code-assets-stockintel
    cr code-build ../modellens-repo  --owner greatbeing --out runs/code-assets-modellens
    python site/refresh_data.py runs/code-assets-geointel/code-assets.json \
        runs/code-assets-stockintel/code-assets.json runs/code-assets-modellens/code-assets.json

The script rewrites the asset list and statistics in `site/data/site-data.json` from the
upstream `code-assets.json` schema (kind=code, oracle.tests, validation.last_result) and
preserves the existing `measurements` block (experiment records kept under
`site/data/experiments/`). No absolute local paths are copied into the snapshot.
Then run `python site/build.py` to regenerate `site/index.html`.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def clip(s: str, n: int) -> str:
    s = (s or "").strip()
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def convert(assets_docs: list[dict]) -> tuple[list[dict], dict]:
    assets = []
    for doc in assets_docs:
        for a in doc.get("assets") or []:
            impl = a.get("implementation") or {}
            oracle = a.get("oracle") or {}
            prov = a.get("provenance") or {}
            lr = (a.get("validation") or {}).get("last_result") or {}
            lc = a.get("lifecycle", "candidate")
            if lc == "tested":
                disp = "verified"
            elif lc == "retired":
                disp = "retired"
            else:
                disp = lc
            inv = []
            for i in (oracle.get("invariants") or [])[:6]:
                inv.append({"test": i.get("test", ""), "doc": clip(i.get("doc", ""), 160),
                            "pins": [clip(p, 220) for p in (i.get("pins") or [])[:3]]})
            neg = a.get("negative_results") or []
            repo = prov.get("repo", "")
            module = impl.get("ref", "")
            assets.append({
                "id": a.get("id", ""), "title": f"{repo}/{module}", "repo": repo, "module": module,
                "summary": clip(a.get("purpose") or (a.get("capability") or {}).get("summary") or "", 240),
                "loc": impl.get("loc") or 0, "tests": oracle.get("n_tests") or 0,
                "invariants": inv, "inv_count": len(oracle.get("invariants") or []),
                "license": prov.get("license") or "—", "license_ok": bool(prov.get("license_reuse_ok", True)),
                "commit": (prov.get("commit") or "")[:10],
                "duration": lr.get("duration_s") or 0, "ran_at": (a.get("validation") or {}).get("last_run") or "",
                "lifecycle": disp, "n_files": len(impl.get("files") or []),
                "healed": lr.get("healed") or [],
                "test_rel": oracle.get("test", ""), "path": module,
                "negative": clip(neg[-1].get("reason", ""), 120) if neg else "",
                "public": [e.get("name", "") for e in (impl.get("entrypoints") or [])][:8],
            })
    assets.sort(key=lambda x: (0 if x["lifecycle"] == "verified" else 1, -x["tests"], x["title"]))
    tested = [a for a in assets if a["lifecycle"] == "verified"]
    retired = [a for a in assets if a["lifecycle"] != "verified"]
    all_pins = sum(len(i.get("pins") or []) for doc in assets_docs for a in doc.get("assets") or []
                   for i in (a.get("oracle") or {}).get("invariants") or [])
    all_tests = sum((a.get("oracle") or {}).get("n_tests") or 0 for doc in assets_docs for a in doc.get("assets") or []
                    if a.get("lifecycle") == "tested")
    all_loc = sum((a.get("implementation") or {}).get("loc") or 0 for doc in assets_docs for a in doc.get("assets") or []
                  if a.get("lifecycle") == "tested")
    secs = sum(((a.get("validation") or {}).get("last_result") or {}).get("duration_s") or 0
               for doc in assets_docs for a in doc.get("assets") or [])
    stats = {
        "total": len(assets), "verified": len(tested), "retired": len(retired),
        "by_lifecycle": {"verified": len(tested), "retired": len(retired)},
        "total_loc": sum(a["loc"] for a in assets), "verified_loc": all_loc, "total_tests": all_tests,
        "pins": all_pins, "repos": len({a["repo"] for a in assets}), "repos_with_verified": len({a["repo"] for a in tested}),
        "verify_tokens": 0, "verify_seconds_total": round(secs, 3), "reuse_tokens": 0,
    }
    return assets, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("code_assets", nargs="+", help="paths to code-assets.json produced by cr code-build")
    ap.add_argument("--site-data", default=str(HERE / "data" / "site-data.json"))
    a = ap.parse_args()
    path = Path(a.site_data)
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    docs = [json.loads(Path(p).read_text(encoding="utf-8")) for p in a.code_assets]
    assets, stats = convert(docs)
    data = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "stats": stats,
        "assets": assets,
        "measurements": old.get("measurements", {"arms": [], "recycle": []}),
        "scan": {"n_repos": stats["repos"], "n_candidates": stats["total"], "source": "cr code-build"},
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"refreshed {path}: {stats['verified']}/{stats['total']} verified, {stats['total_tests']} tests, "
          f"{stats['verified_loc']} lines, {stats['pins']} invariant pins, {stats['verify_seconds_total']}s")


if __name__ == "__main__":
    main()
