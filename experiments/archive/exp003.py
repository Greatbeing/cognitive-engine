# ARCHIVED one-off experiment script (cognitive-engine era).
# Kept for reproducibility; imports refer to the old package name.
"""EXP-003: re-run only the composition condition on the EXP-002 held-out traps.

The other four conditions are reused from EXP-002 verbatim: same model, same prompts,
same tasks, no code path changed for them. Only `composition` changed (independent verify
+ machine-measured repair + length restore), so only it needs re-running.

Usage: python experiments/exp003.py [--trials 3] [--out runs/exp-003]
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cognitive_engine.evaluation import (  # noqa: E402
    load_task_file, score_output, summarize, render_report, objective_violations, usage_tokens)
from cognitive_engine.registry import Registry  # noqa: E402
from cognitive_engine.router import route  # noqa: E402
from cognitive_engine.runtime import OpenAICompatModel, execute  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", default=str(ROOT / "eval" / "tasks" / "exp-002.json"))
    ap.add_argument("--prev", default=str(ROOT / "runs" / "exp-002" / "scores.json"))
    ap.add_argument("--out", default=str(ROOT / "runs" / "exp-003"))
    ap.add_argument("--model", default="tencent-cloud/deepseek-v4-pro")
    ap.add_argument("--trials", type=int, default=3)
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    tasks = [t for t in load_task_file(args.tasks) if t["split"] == "test"]
    prev = [r for r in json.loads(Path(args.prev).read_text(encoding="utf-8"))
            if r["condition"] != "composition"]
    reg = Registry.load(ROOT / "registry")
    model = OpenAICompatModel(args.model)

    rows = list(prev)
    for task in tasks:
        decision = route(task, reg, mode="composition", log_path=out / "routing.jsonl")
        plan = decision["plan"] if decision["status"] == "selected" else None
        for trial in range(args.trials):
            rec = execute(model, task, "composition", out / "traces.jsonl", verify=True,
                          repair=objective_violations, registry=reg, plan=plan)
            s = (score_output(task, rec["output"]) if not rec["error"]
                 else {"pass_rate": 0.0, "success": False, "failed": ["error"]})
            rows.append({"task": task["id"], "condition": "composition", "effective": "composition",
                         "trial": trial, "tokens": usage_tokens(rec["usage"]), **s})
        print(f"{task['id']} done", flush=True)

    (out / "scores.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    rep = summarize(rows)
    (out / "REPORT.md").write_text(render_report(rep), encoding="utf-8")
    print(json.dumps({k: v["task_success_rate"] for k, v in rep["conditions"].items()}, ensure_ascii=False))


if __name__ == "__main__":
    main()
