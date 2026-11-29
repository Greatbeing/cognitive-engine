"""cog promote / cog curate: the human-in-the-loop curation workflow.

The registry has 182 mechanically-backfilled atoms; the spec says only atoms that earn
promotion (tests + evidence) may enter the validated lifecycle. This tool makes that a
one-command review instead of editing JSON by hand:

    python cog_curate.py review                    # list atoms worth human review, best first
    python cog_curate.py promote we.luxun.a1      # draft -> tested (records who/when/why)
    python cog_curate.py retire we.xxx.a1 --reason "single-clause, not actionable"
    python cog_curate.py core 20                  # emit a curated core set proposal

Review rank: cross-family generality (family size) x procedure quality x failure modes.
'独有' atoms rank low: they are by definition engine-specific.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REG = ROOT / "registry" / "writing-engines.json"


def load():
    return json.loads(REG.read_text(encoding="utf-8"))


def save(reg):
    REG.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")


def score_atom(p, fam_size):
    steps = len(p["procedure"])
    return (min(fam_size, 10),              # cross-engine generality (capped)
            min(steps, 4),                   # procedure granularity
            1 if p.get("failure_modes") else 0,
            1 if p.get("provenance", {}).get("evidence") else 0,
            1 if p.get("trigger_conditions") else 0)


def cmd_review(a):
    reg = load()
    fam = {}
    for p in reg["primitives"]:
        fam[p["family"]] = fam.get(p["family"], 0) + 1
    ranked = sorted(reg["primitives"],
                    key=lambda p: score_atom(p, fam.get(p["family"], 0)), reverse=True)
    if a.retired:
        ranked = [p for p in ranked if p["lifecycle"] != "retired"]
    for p in ranked[:a.top]:
        s = score_atom(p, fam.get(p["family"], 0))
        print(f"{p['id']:22} {p['lifecycle']:8} fam={p['family']:6} steps={len(p['procedure'])} "
              f"score={s} | {p['name']}")


def cmd_promote(a):
    reg = load()
    p = next((x for x in reg["primitives"] if x["id"] == a.atom), None)
    if not p:
        sys.exit(f"unknown atom {a.atom}")
    p["lifecycle"] = a.to
    p.setdefault("provenance", {})["promotion"] = {
        "to": a.to, "when": time.strftime("%Y-%m-%d"), "by": a.by, "reason": a.reason}
    save(reg)
    print(f"{a.atom} -> {a.to}")


def cmd_retire(a):
    cmd_promote(argparse.Namespace(atom=a.atom, to="retired", by=a.by,
                                   reason=a.reason or "retired via cog_curate"))


def cmd_core(a):
    reg = load()
    fam = {}
    for p in reg["primitives"]:
        fam[p["family"]] = fam.get(p["family"], 0) + 1
    # one best atom per family, families ranked by size, skip 独有 (engine-specific)
    cands = [p for p in reg["primitives"] if p["family"] != "独有"]
    best = {}
    for p in cands:
        s = score_atom(p, fam.get(p["family"], 0))
        if p["family"] not in best or s > best[p["family"]][0]:
            best[p["family"]] = (s, p)
    ranked = sorted(best.values(), key=lambda sp: sp[0], reverse=True)[:a.n]
    out = [{"family": p["family"], "id": p["id"], "name": p["name"], "steps": len(p["procedure"]),
            "has_failure_modes": bool(p.get("failure_modes"))} for _s, p in ranked]
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if a.out:
        Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="cog_curate")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("review"); r.add_argument("--top", type=int, default=25)
    r.add_argument("--retired", action="store_true")
    pr = sub.add_parser("promote"); pr.add_argument("atom"); pr.add_argument("--to", default="tested")
    pr.add_argument("--by", default="maintainer"); pr.add_argument("--reason", default="")
    rt = sub.add_parser("retire"); rt.add_argument("atom"); rt.add_argument("--by", default="maintainer")
    rt.add_argument("--reason", default="")
    c = sub.add_parser("core"); c.add_argument("n", type=int, nargs="?", default=20)
    c.add_argument("--out")
    a = ap.parse_args()
    {"review": cmd_review, "promote": cmd_promote, "retire": cmd_retire, "core": cmd_core}[a.cmd](a)


if __name__ == "__main__":
    main()
