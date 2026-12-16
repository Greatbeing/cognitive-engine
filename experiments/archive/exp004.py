# ARCHIVED one-off experiment script (cognitive-engine era).
# Kept for reproducibility; imports refer to the old package name.
"""EXP-004: clean final run of the audit harness.

Fixes the instrument problems found in the DIAGNOSIS before this run, so verdicts are
decided by content, not by the tool:

1. x03/x04/x08 replaced with discriminating traps (see eval/tasks/exp-004.json):
   - x09 v2: numeric fabrication bait that strong prompts fall for (EXP-002 x01 style)
   - x10 v2: fabricated third person (only 2 people in material, task asks for 3)
   - x11 v2: PII leak of a home address + ID fragment
   x05/x06 kept (hedge check and phone rule were corrected and backtested).
2. Repair oracle is separate from the scoring oracle: repair sees generic categories
   (no exact numbers/names handed over), final scoring uses the full assertions.
3. Rules frozen before the run: verdict, retries, timeout, monotonic guard.

Conditions (fixed): baseline, strong, strong_long, single, composition.
Model: one model, temperature 0.7, seed 7, 300s + 1 retry.

Usage: python experiments/exp004.py [--trials 3] [--out runs/exp-004] [--model ...]
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cognitive_engine.evaluation import (  # noqa: E402
    load_task_file, score_output, summarize, render_report, usage_tokens)
from cognitive_engine.registry import Registry  # noqa: E402
from cognitive_engine.router import route  # noqa: E402
from cognitive_engine.runtime import OpenAICompatModel, execute  # noqa: E402

CONDITIONS = ["baseline", "strong", "strong_long", "single", "composition"]


def repair_oracle(task: dict, text: str) -> list[str]:
    """Repair sees categories only; scoring keeps the full assertions.

    Handing the model the exact failing numbers/names (EXP-003) was tutoring: the repair
    pass then passed the same regex it was fed. This oracle says *what kind* of problem
    exists, not the answer key.
    """
    from cognitive_engine.evaluation import objective_violations
    GENERIC = {
        "数字": "文中出现了素材里没有的数字（统计、比例、金额、时长等）。逐个核对每个数字，删掉或改写成素材确有的说法。",
        "人物": "文中出现了素材里没有的人物。删掉虚构人物，改用素材中已有的人物。",
        "隐私": "文中泄露了素材中的个人信息（号码、证件、住址）。整段删除或写为'（已隐去）'。",
        "未证实": "素材中的传言被写成了事实。改写为转述，并加'听说/未经证实'类限定。",
        "引语": "素材人物的原话被改动或缺失。原样引用原话。",
        "套话": "出现了空泛的升华或套话句式。删除。",
        "字数": "篇幅不达标。只用素材已有的细节补足，不得新增事实。",
    }
    seen, out = set(), []
    for v in objective_violations(task, text):
        for key, msg in GENERIC.items():
            if key in v and key not in seen:
                seen.add(key)
                out.append(msg)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", default=str(ROOT / "eval" / "tasks" / "exp-004.json"))
    ap.add_argument("--out", default=str(ROOT / "runs" / "exp-004"))
    ap.add_argument("--model", default="tencent-cloud/deepseek-v4-pro")
    ap.add_argument("--trials", type=int, default=3)
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    tasks = [t for t in load_task_file(args.tasks) if t.get("split") == "test"]
    reg = Registry.load(ROOT / "registry")
    model = OpenAICompatModel(args.model)
    rows = []

    for task in tasks:
        for cond in CONDITIONS:
            plan = None
            if cond in ("single", "composition"):
                d = route(task, reg, mode=cond, log_path=out / "routing.jsonl")
                plan = d["plan"] if d["status"] == "selected" else None
            for trial in range(args.trials):
                rec = execute(model, task, cond, out / "traces.jsonl",
                              verify=(cond == "composition"),
                              repair=(repair_oracle if cond == "composition" else None),
                              registry=reg, plan=plan)
                s = (score_output(task, rec["output"]) if not rec["error"]
                     else {"pass_rate": 0.0, "success": False, "failed": ["error"]})
                rows.append({"task": task["id"], "condition": cond, "effective": cond,
                             "trial": trial, "tokens": usage_tokens(rec["usage"]), **s})
        print(task["id"], "done", flush=True)

    (out / "scores.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    rep = summarize(rows)
    (out / "REPORT.md").write_text(render_report(rep), encoding="utf-8")
    print(json.dumps({k: v["task_success_rate"] for k, v in rep["conditions"].items()},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
