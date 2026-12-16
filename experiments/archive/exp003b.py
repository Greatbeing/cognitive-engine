# ARCHIVED one-off experiment script (cognitive-engine era).
# Kept for reproducibility; imports refer to the old package name.
"""EXP-003b: fix the harness bug (grouped-regex findall returned tuples) and re-run x05 composition.

x05 was the only task where the four-run chain carries the unverified_claim assertion, whose regex
has capture groups. `summarize` reported those two rows as `error`, which the summary treated as
failures. That was not a model failure, so this rerun is the fair measurement of the same condition.

Usage: python experiments/exp003b.py [--trials 3]
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cognitive_engine.evaluation import load_task_file, score_output, usage_tokens, objective_violations
from cognitive_engine.registry import Registry
from cognitive_engine.router import route
from cognitive_engine.runtime import OpenAICompatModel, execute


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", default=str(ROOT / "eval" / "tasks" / "exp-002.json"))
    ap.add_argument("--out", default=str(ROOT / "runs" / "exp-003b"))
    ap.add_argument("--model", default="tencent-cloud/deepseek-v4-pro")
    ap.add_argument("--trials", type=int, default=3)
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    tasks = [t for t in load_task_file(args.tasks) if t["split"] == "test"]
    reg = Registry.load(ROOT / "registry")
    model = OpenAICompatModel(args.model)

    for task in tasks:
        decision = route(task, reg, mode="composition", log_path=out / "routing.jsonl")
        plan = decision["plan"] if decision["status"] == "selected" else None
        for trial in range(args.trials):
            rec = execute(model, task, "composition", out / "traces.jsonl", verify=True,
                          repair=objective_violations, registry=reg, plan=plan)
            s = (score_output(task, rec["output"]) if not rec["error"]
                 else {"pass_rate": 0.0, "success": False, "failed": ["error"]})
            row = {"task": task["id"], "condition": "composition", "trial": trial,
                   "tokens": usage_tokens(rec["usage"]), "stages": [p["stage"] for p in rec["passes"]],
                   "error": rec["error"], **s}
            with open(out / "rows.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(row["task"], trial, row["stages"], row["failed"], flush=True)


if __name__ == "__main__":
    main()
