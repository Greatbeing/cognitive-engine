"""CLI: python -m cognitive_engine <import|lint|route|bench|blind>"""
import argparse
import json
import sys
from pathlib import Path

from .registry import Registry, import_writing_engines
from .router import route, EvidenceStore
from .evaluation import load_we_tasks, load_task_file, run_benchmark, export_blind, CONDITIONS
from .docs_sync import check as check_docs
from .runtime import MockModel, OpenAICompatModel

DEFAULT_REG = "registry"


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="cognitive_engine")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("import"); a.add_argument("we_root"); a.add_argument("--out", default="registry/writing-engines.json")
    l = sub.add_parser("lint"); l.add_argument("--registry", default=DEFAULT_REG)
    r = sub.add_parser("route"); r.add_argument("objective"); r.add_argument("--registry", default=DEFAULT_REG)
    r.add_argument("--mode", default="composition")
    b = sub.add_parser("bench"); b.add_argument("we_root", nargs="?"); b.add_argument("--registry", default=DEFAULT_REG)
    b.add_argument("--out", default="runs/exp-001"); b.add_argument("--model", default="mock")
    b.add_argument("--trials", type=int, default=1); b.add_argument("--limit", type=int)
    b.add_argument("--conditions", default=",".join(CONDITIONS)); b.add_argument("--split", choices=["dev", "test"]); b.add_argument("--tasks")
    b.add_argument("--evidence", default=None, help="path to an EvidenceStore JSON: loads prior wins and records this run's outcomes (closes the experiment->routing loop)")
    b.add_argument("--freeze-evidence", action="store_true", help="route using loaded --evidence only; write this run's outcomes to a separate file (the run cannot influence its own routing)")
    x = sub.add_parser("blind"); x.add_argument("out")
    cd = sub.add_parser("check-docs"); cd.add_argument("--registry", default=DEFAULT_REG)
    lrn = sub.add_parser("learn"); lrn.add_argument("--tasks", required=True); lrn.add_argument("--registry", default=DEFAULT_REG)
    lrn.add_argument("--out", default="runs/learn"); lrn.add_argument("--model", default="mock")
    lrn.add_argument("--trials", type=int, default=1); lrn.add_argument("--limit", type=int)
    lrn.add_argument("--conditions", default=",".join(CONDITIONS)); lrn.add_argument("--split", choices=["dev", "test"])
    lrn.add_argument("--evidence", default=None, help="prior EvidenceStore to learn from (routing is frozen to it)")
    args = ap.parse_args(argv)

    if args.cmd == "import":
        reg = import_writing_engines(args.we_root)
        reg.dump(args.out)
        errs = reg.lint()
        avg = sum(p["completeness"] for p in reg.primitives.values()) / len(reg)
        print(f"imported {len(reg)} primitives, {len(reg.families())} families, "
              f"{len(errs)} invalid, mean completeness {avg:.2f} -> {args.out}")
        return 1 if errs else 0
    if args.cmd == "lint":
        errs = Registry.load(args.registry).lint()
        for pid, e in errs.items():
            print(pid, e)
        print("OK" if not errs else f"{len(errs)} invalid")
        return 1 if errs else 0
    if args.cmd == "route":
        print(json.dumps(route(args.objective, Registry.load(args.registry), mode=args.mode), ensure_ascii=False, indent=1))
        return 0
    if args.cmd == "bench":
        if not args.tasks and not args.we_root:
            print("bench: provide --tasks FILE or a writing-engines root", file=sys.stderr)
            return 2
        reg = Registry.load(args.registry)
        tasks = [t for t in (load_task_file(args.tasks) if args.tasks else load_we_tasks(args.we_root)) if not args.split or t["split"] == args.split][: args.limit]
        model = MockModel() if args.model == "mock" else OpenAICompatModel(args.model)
        ev = EvidenceStore(args.evidence) if args.evidence else EvidenceStore(f"{args.out}/evidence.json")
        record_store = EvidenceStore(f"{args.out}/evidence.json") if args.freeze_evidence else ev
        rep = run_benchmark(tasks, reg, model, args.out, args.conditions.split(","), args.trials, ev, record_store)
        print(json.dumps(rep, ensure_ascii=False, indent=1))
        return 0
    if args.cmd == "learn":
        return cmd_learn(args)
    if args.cmd == "blind":
        print(export_blind(args.out))
        return 0
    if args.cmd == "check-docs":
        ok, lines = check_docs(args.registry)
        print("\n".join(lines))
        print("IN SYNC" if ok else "DRIFT DETECTED")
        return 0 if ok else 1


def cmd_learn(a):
    """Run a task set, accumulate evidence, and report which tasks' routing changed."""
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    reg = Registry.load(a.registry)
    tasks = [t for t in load_task_file(a.tasks) if not a.split or t.get("split") == a.split][: a.limit]
    model = MockModel() if a.model == "mock" else OpenAICompatModel(a.model)
    # routing is frozen to the prior evidence; this run's own outcomes go to a separate store
    prior = EvidenceStore(a.evidence) if a.evidence else EvidenceStore()
    record_store = EvidenceStore(str(out / "evidence.json"))
    rep = run_benchmark(tasks, reg, model, out, a.conditions.split(","), a.trials,
                        evidence=prior, record_store=record_store)
    lines = ["# learn: routing delta after this run", ""]
    changed = 0
    for t in tasks:
        before = route(t, reg, evidence=prior, mode="composition", min_lifecycle="tested")["plan"]
        after = route(t, reg, evidence=record_store, mode="composition", min_lifecycle="tested")["plan"]
        bp = [s["primitive"] for s in before]; ap = [s["primitive"] for s in after]
        if bp != ap:
            changed += 1
            lines.append(f"- {t['id']}: {bp} -> {ap}")
    lines.append("")
    lines.append(f"{changed}/{len(tasks)} tasks changed routing after this run "
                 f"(prior cells: {sum(len(v) for v in prior.stats.values())}, "
                 f"learned cells: {sum(len(v) for v in record_store.stats.values())}).")
    (out / "LEARN.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
