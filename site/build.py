"""Build the Compute Recycling promotional site (inside the main repository).

By default this is fully self-contained: it reads the committed snapshot
``data/site-data.json`` (metadata + assertion snippets only, no source copies) and
injects it into ``src/index.html`` together with the CSS/JS to produce the single-file
``index.html`` served by GitHub Pages. No network, no third-party dependencies.

    python site/build.py                         # rebuild index.html from the committed snapshot
    python site/build.py --from-mvp PATH         # refresh the snapshot from a local
                                                 # compute-recycling-mvp/data directory, then build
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


def site_data(mvp: Path) -> dict:
    reg = json.loads((mvp / "data" / "registry.json").read_text(encoding="utf-8"))
    meas_path = mvp / "data" / "measurements.json"
    meas = json.loads(meas_path.read_text(encoding="utf-8")) if meas_path.exists() else {"arms": [], "recycle": []}
    assets = []
    for a in reg["assets"]:
        lr = a["verification"]["last_result"]
        inv = []
        for i in a["interface"].get("invariants", [])[:6]:
            inv.append({"test": i["test"], "doc": clip(i.get("doc", ""), 160),
                        "pins": [clip(p, 220) for p in (i.get("pins") or [])[:3]]})
        neg = a.get("negative_results") or []
        assets.append({
            "id": a["id"], "title": a["title"], "repo": a["repo"], "module": a["module_rel"],
            "summary": clip(a.get("summary", ""), 240),
            "loc": a["body"]["loc"], "tests": a["verification"].get("n_tests") or 0,
            "invariants": inv, "inv_count": len(a["interface"].get("invariants", [])),
            "license": a["provenance"].get("license") or "—",
            "commit": (a["provenance"].get("commit") or "")[:10],
            "duration": lr.get("duration_s") or 0,
            "ran_at": lr.get("ran_at") or "",
            "lifecycle": a["lifecycle"], "n_files": len(a.get("files", [])),
            "healed": a["verification"].get("healed", []),
            "test_rel": a.get("test_rel", ""), "path": a["provenance"].get("path", ""),
            "negative": clip(neg[-1].get("reason", ""), 120) if neg else "",
            "public": [e["name"] for e in a["interface"].get("entrypoints", [])][:8],
        })
    # sort: verified first, most tests first, then title
    assets.sort(key=lambda x: (0 if x["lifecycle"] == "verified" else 1, -x["tests"], x["title"]))
    pins = sum(len(i["pins"]) for a in assets for i in a["invariants"])
    stats = dict(reg["stats"])
    stats["pins_sample"] = pins
    stats["healed_max"] = max((len(a["healed"]) for a in assets), default=0)
    stats["healed_asset"] = max(assets, key=lambda a: len(a["healed"]))["title"] if assets else ""
    return {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "stats": stats,
        "assets": assets,
        "measurements": {"arms": meas.get("arms", []), "recycle": meas.get("recycle", [])},
        "scan": reg.get("scan", {}),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-mvp", default=None,
                    help="refresh data/site-data.json from a local reference-implementation directory "
                         "(the directory that contains data/registry.json and data/measurements.json)")
    ap.add_argument("--data", default=str(HERE / "data" / "site-data.json"))
    ap.add_argument("--template", default=str(HERE / "src" / "index.html"))
    ap.add_argument("--out", default=str(HERE / "index.html"))
    a = ap.parse_args()
    data_path = Path(a.data)
    if a.from_mvp:
        data = site_data(Path(a.from_mvp).resolve())
        data_path.parent.mkdir(parents=True, exist_ok=True)
        data_path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"refreshed {data_path}")
    else:
        if not data_path.exists():
            raise SystemExit(f"missing {data_path}; run with --from-mvp PATH once to create it")
        data = json.loads(data_path.read_text(encoding="utf-8"))
    html = Path(a.template).read_text(encoding="utf-8")
    src = Path(a.template).parent
    html = html.replace("/*__SITE_CSS__*/", (src / "style.css").read_text(encoding="utf-8"))
    html = html.replace("/*__SITE_JS__*/", (src / "app.js").read_text(encoding="utf-8"))
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    if "__CR_SITE_DATA__" not in html:
        raise SystemExit("template is missing __CR_SITE_DATA__")
    out = Path(a.out)
    out.write_text(html.replace("__CR_SITE_DATA__", blob), encoding="utf-8")
    s = data["stats"]
    print(f"built {out} ({out.stat().st_size // 1024} KB) — snapshot {data.get('generated_at', '?')} · "
          f"{s['verified']}/{s['total']} verified assets, "
          f"{s['total_tests']} tests, {len(data['assets'])} cards")


if __name__ == "__main__":
    main()
