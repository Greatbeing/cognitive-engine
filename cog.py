"""cog: one-command audit for a task file + condition set.

Typical use (the whole point of the repo):

    python cog.py run eval/tasks/exp-004.json --condition strong
    python cog.py run eval/tasks/exp-004.json --condition composition --trials 3
    python cog.py compare runs/exp-004 runs/other-run

`run` executes one condition (or several, comma-separated) on a task set and writes
traces + scores next to the runs of the other conditions, so `compare` can pair them.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from cognitive_engine.evaluation import (  # noqa: E402
    load_task_file, score_output, summarize, render_report, usage_tokens, objective_violations,
    record_run_evidence)
from cognitive_engine.registry import Registry  # noqa: E402
from cognitive_engine.router import route, EvidenceStore  # noqa: E402
from cognitive_engine.runtime import OpenAICompatModel, MockModel, execute  # noqa: E402


def cmd_run(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tasks = [t for t in load_task_file(a.tasks) if not a.split or t.get("split") == a.split]
    if a.limit:
        tasks = tasks[:a.limit]
    reg = Registry.load(ROOT / "registry")
    pool = getattr(a, "pool", None) or None  # tested | all | None(=router default)
    model = MockModel() if a.model == "mock" else OpenAICompatModel(a.model)
    ev = EvidenceStore(a.evidence) if a.evidence else EvidenceStore(str(out / "evidence.json"))
    record_store = EvidenceStore(str(out / "evidence.json")) if a.freeze_evidence else ev
    rows = []
    scores_path = out / "scores.json"
    if scores_path.exists():
        rows = json.loads(scores_path.read_text(encoding="utf-8"))
    for task in tasks:
        for cond in a.conditions.split(","):
            plan = None
            tc = None
            if cond in ("single", "composition"):
                d = route(task, reg, mode=cond, log_path=out / "routing.jsonl",
                          min_lifecycle=("tested" if pool == "tested" else None) if pool else None,
                          evidence=ev)
                plan = d["plan"] if d["status"] == "selected" else None
                tc = d["features"]["task_class"] if d["status"] == "selected" else None
            for trial in range(a.trials):
                rec = execute(model, task, cond, out / "traces.jsonl",
                              verify=(cond == "composition"),
                              repair=(lambda t, x: objective_violations(t, x, repair=True)) if cond == "composition" else None,
                              registry=reg, plan=plan)
                s = score_output(task, rec["output"], rec["error"])
                rows.append({"task": task["id"], "condition": cond, "effective": cond,
                             "trial": trial, "tokens": usage_tokens(rec["usage"]), **s})
                if record_store is not None and tc:
                    record_run_evidence(record_store, tc, plan, cond, s, task_id=task.get("id"))
        print(task["id"], "done", flush=True)
    scores_path.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    rep = summarize(rows)
    (out / "REPORT.md").write_text(render_report(rep), encoding="utf-8")
    print(json.dumps({k: v["task_success_rate"] for k, v in rep["conditions"].items()},
                     ensure_ascii=False))


def cmd_compare(a):
    rows = []
    for d in a.runs:
        p = Path(d) / "scores.json"
        rows += json.loads(p.read_text(encoding="utf-8"))
    rep = summarize(rows)
    txt = render_report(rep)
    print(txt)
    if a.out:
        Path(a.out).write_text(txt, encoding="utf-8")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="cog")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("tasks")
    r.add_argument("--condition", dest="conditions", default="baseline,strong,strong_long,single,composition")
    r.add_argument("--out", default="runs/cog")
    r.add_argument("--model", default="mock")
    r.add_argument("--trials", type=int, default=1)
    r.add_argument("--split")
    r.add_argument("--limit", type=int)
    r.add_argument("--pool", choices=["tested", "all"], help="routing pool; default = router default (tested)")
    r.add_argument("--evidence", default=None, help="path to an EvidenceStore JSON: load prior wins and record this run's outcomes")
    r.add_argument("--freeze-evidence", action="store_true", help="route using loaded --evidence only; write this run's outcomes to a separate file")
    r.set_defaults(fn=cmd_run)
    c = sub.add_parser("compare")
    c.add_argument("runs", nargs="+")
    c.add_argument("--out")
    c.set_defaults(fn=cmd_compare)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
