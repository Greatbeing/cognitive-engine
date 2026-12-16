# ARCHIVED one-off experiment script (cognitive-engine era).
# Kept for reproducibility; imports refer to the old package name.
"""Distribute model calls across workers. EXP-004 is IO-bound: 20-60s per call while the
process idles. This is the pre-registered parallelism for future runs (results are keyed
by (task, condition, trial), so completion order does not affect the report)."""
import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cognitive_engine.evaluation import (  # noqa: E402
    load_task_file, score_output, summarize, render_report, usage_tokens, objective_violations)
from cognitive_engine.registry import Registry  # noqa: E402
from cognitive_engine.router import route  # noqa: E402
from cognitive_engine.runtime import OpenAICompatModel, MockModel, execute  # noqa: E402

CONDITIONS = ["baseline", "strong", "strong_long", "single", "composition"]


def repair_oracle(task: dict, text: str) -> list[str]:
    from experiments.exp004 import repair_oracle as r
    return r(task, text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", default=str(ROOT / "eval" / "tasks" / "exp-004.json"))
    ap.add_argument("--out", default=str(ROOT / "runs" / "exp-004p"))
    ap.add_argument("--model", default="tencent-cloud/deepseek-v4-pro")
    ap.add_argument("--trials", type=int, default=3)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    tasks = [t for t in load_task_file(args.tasks) if t.get("split") == "test"]
    reg = Registry.load(ROOT / "registry")
    model = OpenAICompatModel(args.model)
    rows, traces = [], []

    def job(task, cond, trial):
        plan = None
        if cond in ("single", "composition"):
            d = route(task, reg, mode=cond)
            plan = d["plan"] if d["status"] == "selected" else None
        rec = execute(model, task, cond, None, verify=(cond == "composition"),
                      repair=(repair_oracle if cond == "composition" else None),
                      registry=reg, plan=plan)
        s = (score_output(task, rec["output"]) if not rec["error"]
             else {"pass_rate": 0.0, "success": False, "failed": ["error"]})
        return {"task": task["id"], "condition": cond, "effective": cond, "trial": trial,
                "tokens": usage_tokens(rec["usage"]), **s}, rec

    jobs = [(t, c, n) for t in tasks for c in CONDITIONS for n in range(args.trials)]
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        for row, rec in ex.map(lambda j: job(*j), jobs):
            rows.append(row)
            traces.append(rec)
            print(f"{len(rows)}/{len(jobs)}", row["task"], row["condition"], row["trial"], flush=True)

    with open(out / "traces.jsonl", "w", encoding="utf-8") as f:
        for rec in traces:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    (out / "scores.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    rep = summarize(rows)
    (out / "REPORT.md").write_text(render_report(rep), encoding="utf-8")
    print(json.dumps({k: v["task_success_rate"] for k, v in rep["conditions"].items()},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
