"""Code-asset recycling measurement — the A1 / A2 / C protocol.

For each tested code asset (``cr code-build`` output with bundles):

* **C  recycled reuse** — run the asset's own oracle on the stored bundle. Tokens: 0.
* **A1 rebuild from interface** — ask a model to reimplement the module from its public
  interface + documentation only, then run the asset's original oracle.
* **A2 rebuild from interface + oracle** — same, but the original test suite is included
  in the prompt. Still scored by the original oracle.

A rebuild is allowed up to ``rounds`` attempts; failures are fed back as test output and
every token is accounted for. Success = the original oracle passes. The difference between
A1 and A2 is the information carried by the tests rather than the code. The expected cost
of one successful rebuild is total cost / number of successes (failed attempts included).

This is a *measurement* module: it never promotes, retires or edits assets.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import time
import urllib.request
from pathlib import Path

from ..validate.sandbox import _now, run_oracle

CONDITIONS = ("A1", "A2", "C")
SYS_REBUILD = ("You are a senior engineer reimplementing a Python module from scratch so that an existing "
               "test suite passes. Output ONLY the complete file content of the module: no markdown fences, "
               "no commentary. The module may import only the Python standard library and files that already "
               "exist in the working directory. Keep every public name and signature exactly as given.")


class CodeBenchModel:
    """Minimal OpenAI-compatible chat client with measured latency and token usage."""

    def __init__(self, name: str, base_url: str | None = None, api_key: str | None = None,
                 temperature: float = 0.2, timeout: int = 240, max_tokens: int = 6000):
        self.name = name
        self.base = (base_url or os.environ.get("CR_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        self.key = api_key or os.environ.get("CR_API_KEY") or ""
        self.temperature, self.timeout, self.max_tokens = temperature, timeout, max_tokens

    def complete(self, system: str, user: str) -> dict:
        body = json.dumps({"model": self.name, "temperature": self.temperature, "max_tokens": self.max_tokens,
                           "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}).encode()
        req = urllib.request.Request(f"{self.base}/chat/completions", data=body,
                                     headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.key}"})
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            d = json.loads(r.read())
        msg = d["choices"][0].get("message", {})
        return {"text": msg.get("content") or "", "usage": d.get("usage", {}),
                "latency_s": round(time.time() - t0, 2)}


def strip_fences(text: str) -> str:
    t = (text or "").strip()
    m = re.search(r"```(?:python|py)?\s*\n(.*?)```", t, re.S)
    return ((m.group(1) if m else t).strip()) + "\n"


def _tokens(usage: dict | None) -> int:
    u = usage or {}
    if isinstance(u.get("total_tokens"), int):
        return u["total_tokens"]
    return sum(v for k, v in u.items() if isinstance(v, int) and k != "latency_s")


def interface_prompt(asset: dict) -> str:
    impl = asset.get("implementation") or {}
    entries = impl.get("entrypoints") or []
    iface = "\n\n".join(
        f"{e.get('signature', 'def ' + e.get('name', '?') + '(…)')}"
        + (f"\n    \"\"\"{(e.get('doc') or '').strip()}\"\"\"" if e.get("doc") else "")
        for e in entries)
    deps = impl.get("local_dependencies") or []
    dep_note = ("\nLocal helper files already present in the working directory: " + ", ".join(deps) + ".") if deps else ""
    return (f"File to write: {impl.get('ref')}\n\n"
            f"Module description:\n{asset.get('purpose') or (asset.get('capability') or {}).get('summary') or ''}\n\n"
            f"Public interface that must exist with exactly these signatures:\n{iface}{dep_note}\n\n"
            f"Write the complete {impl.get('ref')}.")


def rebuild_prompt(asset: dict, condition: str, test_source: str = "") -> str:
    p = interface_prompt(asset)
    if condition == "A2":
        p += ("\n\nThe module must pass this existing test suite, verbatim:\n\n```python\n" + test_source + "\n```")
    return p


def repair_prompt(asset: dict, current_src: str, failure: str) -> str:
    return (f"File: {asset['implementation']['ref']}\n\nYour current implementation:\n```python\n{current_src}\n```\n\n"
            f"Running the existing test suite against it produces:\n```\n{failure}\n```\n\n"
            f"Fix the module so the suite passes. Output ONLY the complete corrected file content.")


def _bundle_of(asset: dict, root: Path) -> Path:
    impl = asset.get("implementation") or {}
    rel = impl.get("bundle")
    if rel:
        return Path(root) / rel if not Path(rel).is_absolute() else Path(rel)
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", asset.get("id", "asset"))
    return Path(root) / "bundles" / safe


def run_recycle_trial(asset: dict, bundle: Path, trial: int = 0, timeout: int = 90) -> dict:
    """Condition C: run the oracle on the stored bundle (0 tokens)."""
    test_rel = asset["oracle"]["test"]
    res = run_oracle(bundle, test_rel, timeout)
    ok = res["status"] == "pass"
    return {"asset": f"{asset['provenance'].get('repo', '')}/{asset['implementation']['ref']}", "asset_id": asset["id"],
            "condition": "C", "trial": trial, "model": "recycle", "first_shot_pass": ok,
            "pass_within_rounds": ok, "rounds_used": 1, "tokens": 0, "gen_s": 0.0,
            "verify_s": res["duration_s"],
            "attempts": [{"round": 1, "status": res["status"], "n_tests": res["tests_run"],
                          "failed_tests": res["failed_tests"], "tokens": 0, "gen_s": 0.0}],
            "oracle_status": res["status"]}


def run_rebuild_trial(asset: dict, bundle: Path, model, condition: str, rounds: int, work_dir: str | Path,
                      trial: int = 0, timeout: int = 90) -> dict:
    """Run one A1/A2 rebuild trial. ``model.complete(system, user)`` is the only model hook."""
    if condition not in ("A1", "A2"):
        raise ValueError(f"rebuilt condition must be A1 or A2, got {condition!r}")
    module_rel = asset["implementation"]["ref"]
    test_rel = asset["oracle"]["test"]
    work = Path(work_dir)
    work.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", asset["id"])
    sandbox = work / f"{safe}-{condition}-t{trial}"
    if sandbox.exists():
        shutil.rmtree(sandbox)
    shutil.copytree(bundle, sandbox)
    test_source = (Path(bundle) / test_rel).read_text(encoding="utf-8", errors="replace")
    user = rebuild_prompt(asset, condition, test_source)
    tokens, gen_s, verify_s, attempts, src = 0, 0.0, 0.0, [], ""
    first_shot = None
    for rnd in range(1, rounds + 1):
        try:
            out = model.complete(SYS_REBUILD, user)
        except Exception as e:  # transport/infrastructure: recorded separately, not a content failure
            attempts.append({"round": rnd, "error": repr(e)[:200]})
            break
        src = strip_fences(out.get("text", ""))
        tokens += _tokens(out.get("usage"))
        gen_s += float(out.get("latency_s") or 0.0)
        target = sandbox / module_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(src, encoding="utf-8")
        res = run_oracle(sandbox, test_rel, timeout)
        verify_s += res["duration_s"]
        attempts.append({"round": rnd, "status": res["status"], "n_tests": res["tests_run"],
                         "failed_tests": res["failed_tests"], "tokens": tokens, "gen_s": round(gen_s, 2)})
        if first_shot is None:
            first_shot = res["status"] == "pass"
        if res["status"] == "pass":
            break
        user = repair_prompt(asset, src, res["output_tail"][-1500:])
    final = attempts[-1] if attempts else {}
    return {"asset": f"{asset['provenance'].get('repo', '')}/{module_rel}", "asset_id": asset["id"],
            "condition": condition, "trial": trial, "model": getattr(model, "name", "?"),
            "first_shot_pass": bool(first_shot),
            "pass_within_rounds": final.get("status") == "pass", "rounds_used": len(attempts),
            "tokens": tokens, "gen_s": round(gen_s, 2), "verify_s": round(verify_s, 2),
            "attempts": attempts, "generated_loc": len([l for l in src.splitlines() if l.strip()])}


def _load_assets(root: Path) -> list[dict]:
    doc = json.loads((root / "code-assets.json").read_text(encoding="utf-8"))
    assets = doc.get("assets") if isinstance(doc, dict) else doc
    if not isinstance(assets, list):
        raise ValueError(f"{root / 'code-assets.json'} has no assets list")
    return assets


def run_code_bench(assets_dir: str | Path, model, out_dir: str | Path, *, trials: int = 2, rounds: int = 3,
                   asset_filter: list[str] | None = None, resume: bool = False, timeout: int = 90,
                   log=None) -> dict:
    """Run A1/A2/C over tested code assets and write results + summary + REPORT.md."""
    root = Path(assets_dir)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    work = out / "work"
    assets = [a for a in _load_assets(root) if a.get("lifecycle") == "tested"]
    bundles_root = root  # asset["implementation"]["bundle"] is relative to the assets dir
    if asset_filter:
        wanted = set(asset_filter)
        assets = [a for a in assets if a["id"] in wanted or a.get("name") in wanted
                  or f"{a.get('provenance', {}).get('repo', '')}/{a['implementation']['ref']}" in wanted]
    results_path = out / "bench-results.json"
    results: list[dict] = []
    done: set[tuple] = set()
    if resume and results_path.exists():
        try:
            prev = json.loads(results_path.read_text(encoding="utf-8"))
            if prev.get("model") == getattr(model, "name", None):
                results = prev.get("results", [])
                done = {(r["asset_id"], r["condition"], r["trial"]) for r in results}
        except Exception:
            results, done = [], set()
    for asset in assets:
        bundle = _bundle_of(asset, bundles_root)
        if not bundle.exists():
            if log:
                log(f"skip {asset['id']}: bundle not found at {bundle}")
            continue
        for cond in CONDITIONS:
            for trial in range(trials):
                if (asset["id"], cond, trial) in done:
                    continue
                if cond == "C":
                    r = run_recycle_trial(asset, bundle, trial=trial, timeout=timeout)
                else:
                    r = run_rebuild_trial(asset, bundle, model, cond, rounds, work, trial=trial, timeout=timeout)
                results.append(r)
                if log:
                    log(f"  {asset['id']} {cond} t{trial}: pass={r['pass_within_rounds']} "
                        f"first={r['first_shot_pass']} rounds={r['rounds_used']} tokens={r['tokens']}")
                doc = {"schema": "compute-recycling/code-bench-v0.1", "generated_at": _now(),
                       "model": getattr(model, "name", "?"), "rounds": rounds, "trials": trials,
                       "results": results, "summary": summarize_code_bench(results, model_name=getattr(model, "name", "?"))}
                results_path.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    doc = {"schema": "compute-recycling/code-bench-v0.1", "generated_at": _now(), "model": getattr(model, "name", "?"),
           "rounds": rounds, "trials": trials, "results": results,
           "summary": summarize_code_bench(results, model_name=getattr(model, "name", "?"))}
    results_path.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "REPORT.md").write_text(render_code_bench(doc), encoding="utf-8")
    return doc


def summarize_code_bench(results: list[dict], model_name: str | None = None) -> dict:
    """Summarise results. Expected cost of one success = total cost / successes (failed attempts included)."""
    out: dict = {"model": model_name or (results[0].get("model") if results else "?"), "conditions": {}}
    for cond in CONDITIONS:
        rs = [r for r in results if r.get("condition") == cond]
        if not rs:
            continue
        n = len(rs)
        successes = sum(1 for r in rs if r.get("pass_within_rounds"))
        total_tokens = sum(int(r.get("tokens") or 0) for r in rs)
        total_seconds = sum(float(r.get("gen_s") or 0) + float(r.get("verify_s") or 0) for r in rs)
        out["conditions"][cond] = {
            "n": n,
            "first_shot_rate": round(sum(1 for r in rs if r.get("first_shot_pass")) / n, 3),
            "within_rounds_rate": round(successes / n, 3),
            "successes": successes,
            "tokens_total": total_tokens,
            "mean_tokens_per_trial": round(total_tokens / n, 1),
            "expected_tokens_per_success": round(total_tokens / successes, 1) if successes else None,
            "expected_seconds_per_success": round(total_seconds / successes, 2) if successes else None,
            "infra_errors": sum(1 for r in rs for a in (r.get("attempts") or []) if "error" in a),
        }
    a2 = out["conditions"].get("A2", {})
    c = out["conditions"].get("C", {})
    if a2.get("expected_tokens_per_success") is not None and c:
        out["delta_vs_A2"] = {
            "tokens_saved_per_reuse": round(a2["expected_tokens_per_success"] - (c.get("expected_tokens_per_success") or 0), 1),
            "seconds_saved_per_reuse": round((a2.get("expected_seconds_per_success") or 0) - (c.get("expected_seconds_per_success") or 0), 2),
        }
    out["note"] = ("Delta compares expected cost per successful reuse (total cost / successes). "
                   "Fixed extraction cost F is not measured here, so no break-even N* is claimed.")
    return out


def render_code_bench(doc: dict) -> str:
    s = doc.get("summary") or summarize_code_bench(doc.get("results") or [], doc.get("model"))
    L = ["# Code-asset recycling bench", "",
         f"- model: `{doc.get('model')}`", f"- trials per asset per condition: {doc.get('trials')}",
         f"- rounds allowed per rebuild: {doc.get('rounds')}", f"- generated: {doc.get('generated_at')}", "",
         "| condition | n | first-shot pass | within-rounds pass | total tokens | expected tokens / success | expected seconds / success | infra errors |",
         "|---|---|---|---|---|---|---|---|"]
    labels = {"A1": "A1 · rebuild from interface", "A2": "A2 · rebuild from interface + oracle",
              "C": "C · recycle original asset"}
    for cond in CONDITIONS:
        c = s["conditions"].get(cond)
        if not c:
            continue
        et = c["expected_tokens_per_success"]
        es = c["expected_seconds_per_success"]
        L.append(f"| {labels[cond]} | {c['n']} | {c['first_shot_rate']:.2f} | {c['within_rounds_rate']:.2f} | "
                 f"{c['tokens_total']} | {et if et is not None else '—'} | {es if es is not None else '—'} | {c['infra_errors']} |")
    d = s.get("delta_vs_A2")
    if d:
        L += ["", f"**Delta vs A2:** {d['tokens_saved_per_reuse']} tokens and {d['seconds_saved_per_reuse']} s saved per successful reuse (C uses 0 tokens)."]
    L += ["", s.get("note", ""), "",
          "Success = the asset's own original test suite passes. Infrastructure errors are listed separately "
          "and are not counted as content failures."]
    return "\n".join(L) + "\n"
