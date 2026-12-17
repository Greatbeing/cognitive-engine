"""cr — the single Compute Recycling CLI.

    cr list|validate|extract|code-build|code-bench|mcp|curate|route|bench|learn|blind|diff|measure|check-docs

Replaces the former cog.py / cog_curate.py / cog_diff.py entry points.
"""
import argparse
import json
import sys
import time
from pathlib import Path

from .registry.store import Registry
from .registry.select import route
from .registry.evidence import EvidenceStore
from .extract.writing_engines import import_writing_engines
from .validate.evaluation import load_we_tasks, load_task_file, run_benchmark, export_blind, CONDITIONS
from .validate.runtime import MockModel, OpenAICompatModel
from .docs_sync import check as check_docs

DEFAULT_REG = "assets"


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="cr", description="Compute Recycling · 算力回收")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("import"); a.add_argument("we_root"); a.add_argument("--out", default="assets/writing-engines.json")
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
    ls = sub.add_parser("list", help="list registry assets"); ls.add_argument("--registry", default=DEFAULT_REG)
    ls.add_argument("--lifecycle"); ls.add_argument("--family")
    va = sub.add_parser("validate", help="IAS-validate registry assets"); va.add_argument("--registry", default=DEFAULT_REG)
    ex = sub.add_parser("extract", help="extract candidate assets from a source")
    ex.add_argument("source"); ex.add_argument("--adapter", default="writing-engines",
                    choices=["writing-engines", "inventory", "code"]); ex.add_argument("--out")
    ex.add_argument("--owner", default="local", help="namespace for code asset ids (adapter=code)")
    cb = sub.add_parser("code-build", help="scan a repository, verify code assets in a sandbox, write IAS records + bundles")
    cb.add_argument("repo"); cb.add_argument("--out", default="runs/code-assets")
    cb.add_argument("--owner", default="local"); cb.add_argument("--timeout", type=int, default=60)
    kb = sub.add_parser("code-bench", help="measure A1/A2 rebuild cost vs C recycled reuse on tested code assets")
    kb.add_argument("assets_dir", help="directory containing code-assets.json + bundles/ (output of cr code-build)")
    kb.add_argument("--model", required=True, help="consumer model name (OpenAI-compatible chat completions)")
    kb.add_argument("--out", default="runs/code-bench"); kb.add_argument("--trials", type=int, default=2)
    kb.add_argument("--rounds", type=int, default=3); kb.add_argument("--assets", default=None,
                                                                     help="comma-separated ids/names to limit the benchmark")
    kb.add_argument("--base-url", default=None); kb.add_argument("--api-key", default=None)
    kb.add_argument("--temperature", type=float, default=0.2); kb.add_argument("--max-tokens", type=int, default=6000)
    kb.add_argument("--timeout", type=int, default=90, help="per-oracle-run timeout in seconds")
    kb.add_argument("--resume", action="store_true", help="continue an interrupted run with the same model")
    mc = sub.add_parser("mcp", help="run an MCP stdio server over a cr code-build output directory")
    mc.add_argument("assets_dir", nargs="?", default="runs/code-assets",
                    help="directory containing code-assets.json + bundles/ (default: runs/code-assets)")
    cu = sub.add_parser("curate", help="human-in-the-loop curation")
    cu.add_argument("action", choices=["review", "promote", "retire", "core"])
    cu.add_argument("atom", nargs="?"); cu.add_argument("--top", type=int, default=25)
    cu.add_argument("--to", default="tested"); cu.add_argument("--by", default="maintainer")
    cu.add_argument("--reason", default=""); cu.add_argument("--out")
    df = sub.add_parser("diff", help="compare two runs task-by-task (drift)")
    df.add_argument("run_a"); df.add_argument("run_b")
    ms = sub.add_parser("measure", help="recycling-rate summary from A/B/C rows JSON")
    ms.add_argument("rows")
    args = ap.parse_args(argv)

    if args.cmd == "list":
        reg = Registry.load(args.registry)
        for p in reg.primitives.values():
            if args.lifecycle and p["lifecycle"] != args.lifecycle: continue
            if args.family and p.get("family") != args.family: continue
            print(f"{p['id']:28} {p['lifecycle']:9} {p.get('family',''):10} {p['name']}")
        return 0
    if args.cmd == "validate":
        errs = Registry.load(args.registry).lint()
        for pid, e in errs.items(): print(pid, e)
        print("OK" if not errs else f"{len(errs)} invalid")
        return 1 if errs else 0
    if args.cmd == "extract":
        if args.adapter == "inventory":
            from .extract.repo_scan import inventory
            print(json.dumps(inventory(args.source), ensure_ascii=False, indent=1)); return 0
        if args.adapter == "code":
            from .extract.repo_scan import scan_repo
            assets = scan_repo(args.source, owner=args.owner)
            if args.out:
                Path(args.out).parent.mkdir(parents=True, exist_ok=True)
                Path(args.out).write_text(json.dumps({"ias_version": "0.1", "assets": assets}, ensure_ascii=False, indent=1), encoding="utf-8")
                print(f"extracted {len(assets)} code candidate(s) -> {args.out}")
            else:
                print(json.dumps({"ias_version": "0.1", "assets": assets}, ensure_ascii=False, indent=1))
            return 0
        reg = import_writing_engines(args.source)
        if args.out: reg.dump(args.out)
        print(f"extracted {len(reg)} candidate assets, {len(reg.lint())} invalid")
        return 0
    if args.cmd == "code-build":
        from .extract.code_pipeline import build_code_assets
        res = build_code_assets(args.repo, args.out, owner=args.owner, timeout=args.timeout, log=print)
        print(json.dumps(res["stats"], ensure_ascii=False, indent=1))
        return 0
    if args.cmd == "code-bench":
        from .measure.code_rebuild import CodeBenchModel, render_code_bench, run_code_bench
        assets_dir = Path(args.assets_dir)
        if not (assets_dir / "code-assets.json").exists():
            print(f"code-bench: {assets_dir / 'code-assets.json'} not found — run `cr code-build` first", file=sys.stderr)
            return 2
        model = CodeBenchModel(args.model, base_url=args.base_url, api_key=args.api_key,
                               temperature=args.temperature, max_tokens=args.max_tokens)
        doc = run_code_bench(assets_dir, model, args.out, trials=args.trials, rounds=args.rounds,
                             asset_filter=args.assets.split(",") if args.assets else None,
                             resume=args.resume, timeout=args.timeout, log=print)
        print(render_code_bench(doc))
        print(f"written {Path(args.out) / 'bench-results.json'} and {Path(args.out) / 'REPORT.md'}")
        return 0
    if args.cmd == "mcp":
        from .mcp_server import run_stdio
        try:
            return run_stdio(args.assets_dir)
        except (FileNotFoundError, ValueError) as e:
            print(f"mcp: {e}", file=sys.stderr)
            return 2
    if args.cmd == "curate":
        return cmd_curate(args)
    if args.cmd == "diff":
        return cmd_diff(args)
    if args.cmd == "measure":
        from .measure.recycling_rate import summarize_run
        from .measure.report import render
        rows = json.loads(Path(args.rows).read_text(encoding="utf-8"))
        print(render(summarize_run(rows))); return 0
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


# ------------------------------------------------------------ curate (ex cog_curate.py)
def _curate_path():
    return Path(DEFAULT_REG) / "writing-engines.json"


def _score_atom(p, fam_size):
    return (min(fam_size, 10), min(len(p["procedure"]), 4),
            1 if p.get("failure_modes") else 0,
            1 if p.get("provenance", {}).get("evidence") else 0,
            1 if p.get("trigger_conditions") else 0)


def cmd_curate(a):
    path = _curate_path()
    reg = json.loads(path.read_text(encoding="utf-8"))
    assets = reg.get("assets") or reg.get("primitives")
    fam = {}
    for p in assets:
        fam[p["family"]] = fam.get(p["family"], 0) + 1
    if a.action == "review":
        ranked = sorted(assets, key=lambda p: _score_atom(p, fam.get(p["family"], 0)), reverse=True)
        for p in ranked[:a.top]:
            print(f"{p['id']:22} {p['lifecycle']:8} fam={p['family']:6} "
                  f"steps={len(p['procedure'])} score={_score_atom(p, fam.get(p['family'],0))} | {p['name']}")
        return 0
    if a.action in ("promote", "retire"):
        p = next((x for x in assets if x["id"] == a.atom), None)
        if not p:
            print(f"unknown asset {a.atom}", file=sys.stderr); return 2
        to = "retired" if a.action == "retire" else a.to
        p["lifecycle"] = to
        p.setdefault("provenance", {})["promotion"] = {
            "to": to, "when": time.strftime("%Y-%m-%d"), "by": a.by,
            "reason": a.reason or ("retired via cr curate" if to == "retired" else "")}
        path.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{a.atom} -> {to}"); return 0
    if a.action == "core":
        best = {}
        for p in assets:
            if p["family"] == "独有": continue
            s = _score_atom(p, fam.get(p["family"], 0))
            if p["family"] not in best or s > best[p["family"]][0]:
                best[p["family"]] = (s, p)
        n = int(a.atom) if a.atom and a.atom.isdigit() else 20
        ranked = sorted(best.values(), key=lambda sp: sp[0], reverse=True)[:n]
        out = [{"family": p["family"], "id": p["id"], "name": p["name"],
                "steps": len(p["procedure"]),
                "has_failure_modes": bool(p.get("failure_modes"))} for _s, p in ranked]
        print(json.dumps(out, ensure_ascii=False, indent=1))
        if a.out:
            Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        return 0
    return 2


# ------------------------------------------------------------ diff (ex cog_diff.py)
def _load_run(run):
    run = Path(run)
    p = run / "scores.json"
    if not p.exists():
        rows = [json.loads(l) for l in (run / "rows.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    else:
        rows = json.loads(p.read_text(encoding="utf-8"))
    by = {}
    for r in rows:
        by.setdefault((r["task"], r["condition"]), []).append(r)
    return {k: sum(x["pass_rate"] or 0 for x in v) / len(v) for k, v in by.items()}


def cmd_diff(a):
    A, B = _load_run(a.run_a), _load_run(a.run_b)
    keys = sorted(set(A) & set(B))
    if not keys:
        print("no overlapping (task, condition) rows", file=sys.stderr); return 2
    print(f"{'task':5} {'condition':13} {'A':>6} {'B':>6} {'delta':>7}")
    for t, c in keys:
        da, db = A[(t, c)], B[(t, c)]
        flag = "  <-- flipped" if (da >= 0.999) != (db >= 0.999) else ""
        print(f"{t:5} {c:13} {da:6.3f} {db:6.3f} {db - da:+7.3f}{flag}")
    return 0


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
