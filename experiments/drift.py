"""Cross-model drift study (ROUND-6): run the same frozen task set on a second model and
compare condition behavior with `cr diff`. This is the first real dataset for the drift
monitor - the product step from eval/REVIEW.md.

Model selection: deepseek-v4-pro (EXP-004 model) vs qwen3.8-flash (different vendor,
different family, cheap/fast). Same tasks, same conditions, 2 trials (budget).

Usage: python experiments/drift.py [--trials 2] [--workers 6]
"""
import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from compute_recycling.validate.evaluation import (  # noqa: E402
    load_task_file, score_output, summarize, render_report, usage_tokens, objective_violations)
from compute_recycling.registry.store import Registry  # noqa: E402
from compute_recycling.registry.select import route  # noqa: E402
from compute_recycling.validate.runtime import OpenAICompatModel, execute  # noqa: E402

CONDITIONS = ["baseline", "strong", "strong_long", "single", "composition"]


def run_model(model_id: str, trials: int, workers: int, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    tasks = [t for t in load_task_file(ROOT / "eval" / "tasks" / "exp-004.json") if t.get("split") == "test"]
    reg = Registry.load(ROOT / "registry")
    model = OpenAICompatModel(model_id)

    def job(task, cond, trial):
        plan = None
        if cond in ("single", "composition"):
            d = route(task, reg, mode=cond)
            plan = d["plan"] if d["status"] == "selected" else None
        rec = execute(model, task, cond, None, verify=(cond == "composition"),
                      repair=(objective_violations if cond == "composition" else None),
                      registry=reg, plan=plan)
        s = (score_output(task, rec["output"], rec.get("error")) if not rec["error"]
             else {"pass_rate": None, "success": False, "failed": [], "failure_class": "harness_other"})
        row = {"task": task["id"], "condition": cond, "effective": cond, "trial": trial,
               "tokens": usage_tokens(rec["usage"]), **s}
        return row, rec

    jobs = [(t, c, n) for t in tasks for c in CONDITIONS for n in range(trials)]
    rows, traces = [], []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for row, rec in ex.map(lambda j: job(*j), jobs):
            rows.append(row)
            traces.append(rec)
            print(f"{model_id} {len(rows)}/{len(jobs)}", row["task"], row["condition"], flush=True)
    with open(out / "traces.jsonl", "w", encoding="utf-8") as f:
        for rec in traces:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    (out / "scores.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    rep = summarize(rows)
    (out / "REPORT.md").write_text(render_report(rep), encoding="utf-8")
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=2)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--model-b", default="auto/qwen3.8-flash")
    args = ap.parse_args()

    a_dir, b_dir = ROOT / "runs" / "drift-a", ROOT / "runs" / "drift-b"
    print("=== model A: tencent-cloud/deepseek-v4-pro ===", flush=True)
    rep_a = run_model("tencent-cloud/deepseek-v4-pro", args.trials, args.workers, a_dir)
    print("=== model B:", args.model_b, "===", flush=True)
    rep_b = run_model(args.model_b, args.trials, args.workers, b_dir)

    diff = subprocess.run([sys.executable, "-m", "compute_recycling", "diff", str(a_dir), str(b_dir)],
                          capture_output=True, text=True, encoding="utf-8")
    (ROOT / "runs" / "drift-report.txt").write_text(diff.stdout, encoding="utf-8")
    print(diff.stdout)


if __name__ == "__main__":
    main()
