"""Build the Compute Recycling promotional site (inside the main repository).

The site is fully self-contained and reproducible from files committed in this repository:
``data/site-data.json`` is a snapshot of metadata and assertion snippets (no source copies).
This script inlines that snapshot with the CSS, JS and HTML template into the single-file
``index.html`` served by GitHub Pages. No network, no third-party dependencies.

    python site/build.py
    python site/build.py --out site/index.html
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser(description="Build the self-contained site/index.html from the committed snapshot.")
    ap.add_argument("--data", default=str(HERE / "data" / "site-data.json"))
    ap.add_argument("--template", default=str(HERE / "src" / "index.html"))
    ap.add_argument("--out", default=str(HERE / "index.html"))
    a = ap.parse_args()

    data_path = Path(a.data)
    if not data_path.exists():
        raise SystemExit(f"missing {data_path}")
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
          f"{s['verified']}/{s['total']} verified assets, {s['total_tests']} tests, {len(data['assets'])} cards")


if __name__ == "__main__":
    main()
