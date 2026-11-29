"""cog diff: compare two runs task-by-task. Answers 'did model upgrade change which
strategies work' - the drift monitor from eval/REVIEW.md, in its smallest form."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def load(run: Path) -> dict:
    p = run / "scores.json"
    if not p.exists():  # exp003-style runs keep rows in rows.jsonl
        p = run / "rows.jsonl"
        rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    else:
        rows = json.loads(p.read_text(encoding="utf-8"))
    by = {}
    for r in rows:
        key = (r["task"], r["condition"])
        by.setdefault(key, []).append(r)
    return {k: sum(x["pass_rate"] or 0 for x in v) / len(v) for k, v in by.items()}


def main():
    ap = argparse.ArgumentParser(prog="cog-diff")
    ap.add_argument("run_a")
    ap.add_argument("run_b")
    a = ap.parse_args()
    A, B = load(Path(a.run_a)), load(Path(a.run_b))
    keys = sorted(set(A) & set(B))
    if not keys:
        sys.exit("no overlapping (task, condition) rows")
    print(f"{'task':5} {'condition':13} {'A':>6} {'B':>6} {'delta':>7}")
    for t, c in keys:
        da, db = A[(t, c)], B[(t, c)]
        flag = "  <-- flipped" if (da >= 0.999) != (db >= 0.999) else ""
        print(f"{t:5} {c:13} {da:6.3f} {db:6.3f} {db - da:+7.3f}{flag}")


if __name__ == "__main__":
    main()
