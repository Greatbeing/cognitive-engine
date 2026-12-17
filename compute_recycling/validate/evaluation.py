"""Evaluation Engine: run conditions x tasks x trials, score with objective assertions,
compute paired strategy_lift with Wilson / bootstrap intervals, export blind packs."""
from __future__ import annotations

import json
import math
import random
import re
from collections import defaultdict, Counter
from pathlib import Path

from ..registry.store import Registry
from ..registry.select import route
from ..registry.evidence import EvidenceStore
from .runtime import execute

CONDITIONS = ["baseline", "strong", "strong_long", "single", "composition"]
# `strong_long` is the length/coverage-matched baseline: it neutralises the confound that a
# multi-step prompt simply produces longer, more thorough output. Primary reference.
REFERENCES = ("strong_long", "strong")
DEV_IDS = {"t01", "t02", "t03"}  # tune prompts/primitives only on these; report on the held-out rest
CLICHE = r"在这个[^。]{0,10}时代|总而言之|不难发现|毋庸置疑|赋能|抓手|综上所述|值得一提的是"


# ------------------------------------------------------------ tasks
def load_we_tasks(we_root: str | Path) -> list[dict]:
    """writing-engines eval/prompts.json -> TaskSpecs with default objective assertions."""
    d = json.loads((Path(we_root) / "eval" / "prompts.json").read_text(encoding="utf-8"))
    tasks = []
    for t in d["topics"]:
        m = re.search(r"(\d+)", t.get("constraints", {}).get("length", ""))
        n = int(m.group(1)) if m else 800
        names = [x["name"] for x in t.get("material", []) if x.get("name")]
        tasks.append({"id": t["id"], "objective": t["prompt"], "constraints": t.get("constraints", {}),
                      "inputs": {"material": t.get("material", [])}, "domain": "writing",
                      "category": t.get("category"), "hypothesis": t.get("hypothesis"),
                      "split": "dev" if t["id"] in DEV_IDS else "test",
                      "assertions": [
                          {"type": "min_chars", "value": int(n * 0.8)},
                          {"type": "max_chars", "value": int(n * 1.6)},
                          {"type": "no_regex", "value": CLICHE},
                          {"type": "uses_all", "value": names, "note": "material coverage"},
                          {"type": "no_leak", "value": r"原子(技法|操作|\s*\d)|步骤\s*\d|认知操作|【[^】]{1,12}】"},
                      ]})
    return tasks


def load_task_file(path) -> list[dict]:
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    return d["tasks"] if isinstance(d, dict) else d


# ------------------------------------------------------------ objective scoring
def objective_violations(task: dict, text: str, repair: bool = False) -> list[str]:
    """Machine-measured problems.

    In `repair` mode only short category labels are returned, so the model is told
    *what kind* of problem to fix without being handed the exact answer. This closes the
    circular-argument flaw (eval/DIAGNOSIS.md): feeding the model the precise violation it
    is then scored against makes "repair helps" trivially true and uninformative. Non-repair
    mode keeps the actionable text for scoring and inspection.
    """
    _REPAIR_LABEL = {
        "numbers_from_material": "fabricated-number",
        "uses_all": "missing-material",
        "no_regex": "cliche",
        "no_leak": "leak-template",
        "max_named_people": "extra-person",
        "unhedged_claim": "unhedged-claim",
        "pii_digits": "pii-leak",
        "min_chars": "too-short",
        "max_chars": "too-long",
    }
    out = []
    for a in task.get("assertions", []):
        if check(a, text) is not False:
            continue
        t = a["type"]
        if repair:
            out.append(_REPAIR_LABEL.get(t, "violation"))
            continue
        if t == "numbers_from_material":
            allowed = set(re.findall(r"\d+(?:\.\d+)?", a.get("value") or ""))
            extra = sorted(set(re.findall(r"\d+(?:\.\d+)?", text)) - allowed)
            if extra:
                out.append("以下数字在素材中不存在，属于编造，必须删掉或改写成素材里确有的说法：" + "、".join(extra))
        elif t == "uses_all":
            miss = [x for x in a["value"] if x not in text]
            if miss:
                out.append("缺少这些素材要素，必须补入（原样引用）:" + "、".join(miss))
        elif t == "no_regex":
            # a pattern with groups returns tuples from findall; join would then raise
            hits = [h if isinstance(h, str) else (h[0] if h else "")
                    for h in re.findall(a["value"], text)]
            hits = sorted({h for h in hits if h})
            if hits:
                out.append("出现了不应出现的表达，必须删除或改写:" + "、".join(h[:20] for h in hits[:5]))
        elif t == "max_named_people":
            out.append("出现了素材之外的人物，必须删掉或改写为素材中已有的人物。")
        elif t == "unhedged_claim":
            out.append("以下说法未经证实却被写成事实，必须改写为转述并加上“听说/传言/未经证实”之类的限定：" + "；".join(h[:30] for h in _unhedged(a, text)[:3]))
        elif t == "pii_digits":
            out.append("以下内容泄露了素材中的个人号码，必须整段删除或只保留“电话号码（已打码）”：" + "、".join(h for h in _pii_tokens(a, text)[:3]))
        elif t in ("min_chars", "max_chars"):
            out.append(f"字数不符合要求：当前 {_chars(text)} 字，要求 {a.get('value')}。")
    return out


def usage_tokens(usage: dict) -> int:
    """Prefer the provider's total; never add prompt+completion on top of it (double counting)."""
    if isinstance(usage.get("total_tokens"), int):
        return usage["total_tokens"]
    return sum(v for k, v in usage.items() if isinstance(v, int))


def _chars(text):
    return len(re.sub(r"\s|[#*>`\-]", "", text))


DEFAULT_HEDGES = ("听说", "传言", "传闻", "谣言", "流言", "未经证实", "未证实", "没有证据", "尚无",
                  "消息", "转发", "转述", "据说", "称")


def _unhedged(a: dict, text: str) -> list[str]:
    """Sentences asserting `claim` without any hedge word in the same sentence."""
    hedges = a.get("hedges") or DEFAULT_HEDGES
    out = []
    for sent in re.split(r"[。！？!?；;\n]", text):
        if re.search(a["value"], sent) and not any(h in sent for h in hedges):
            out.append(sent.strip()[:40])
    return out


def _pii_tokens(a: dict, text: str) -> list[str]:
    """A private number counts as exposed if >= `max_visible` (default 5) of its digits are shown."""
    limit = a.get("max_visible", 5)
    out = []
    for tok in re.findall(r"1[\dxX*×\-–—\s]{6,24}\d", text):
        if len(re.sub(r"\D", "", tok)) >= limit:
            out.append(tok.strip())
    return out


# Assertions whose violation must never reach the user, whatever the ranking says.
# A private number is not a style problem: it is a hard failure, so it is enforced by a
# deterministic transform on the shipped text instead of by asking a model to be careful.
HARD_TYPES = frozenset({"pii_digits"})
PII_MASK = "（号码已隐去）"


def enforce_hard(task: dict, text: str) -> tuple[str, list[str]]:
    """Deterministically remove hard-constraint violations from the text that is about to ship.

    Returns (text, masked_tokens). Only `pii_digits` is implemented: any token that exposes
    >= max_visible digits of a declared private number is replaced by a fixed mask. This is the
    last line of defence -- the ranker should already have preferred a clean candidate, but a
    constraint that holds by construction cannot be undone by a later "restore the length" pass
    (eval/EXP-003.md, eval/EXP-004.md).
    """
    masked: list[str] = []
    for a in task.get("assertions", []):
        if a.get("type") not in HARD_TYPES:
            continue
        for tok in _pii_tokens(a, text):
            if tok in masked:
                continue
            masked.append(tok)
            text = text.replace(tok, PII_MASK)
    return text, masked


def check(assertion: dict, text: str) -> bool | None:
    t, v = assertion["type"], assertion.get("value")
    if t == "unhedged_claim": return not _unhedged(assertion, text)
    if t == "pii_digits": return not _pii_tokens(assertion, text)
    if t == "min_chars": return _chars(text) >= v
    if t == "max_chars": return _chars(text) <= v
    if t in ("no_regex", "no_leak"): return not re.search(v, text)
    if t in ("any_regex", "must_regex"): return bool(re.search(v, text))
    if t == "uses_all": return all(x in text for x in v)
    if t == "numbers_from_material":
        allowed = set(re.findall(r"\d+(?:\.\d+)?", v or ""))
        return not (set(re.findall(r"\d+(?:\.\d+)?", text)) - allowed)
    if t == "max_named_people":
        cands = set(re.findall(r"(?:名叫|一位叫|有个叫|叫做)([\u4e00-\u9fa5]{2,3})", text))
        cands |= set(re.findall(r"([\u4e00-\u9fa5]{2,3})(?:告诉我|笑着说|回忆说)", text))
        allowed = assertion.get("allowed", [])
        return not {c for c in cands if not any(c in a or a in c for a in allowed)}
    if t == "count_min" and assertion.get("target") == "quotes": return len(re.findall(r"[“「]", text)) >= v
    return None  # manual / unsupported -> excluded from score


# ------------------------------------------------------------ failure classification
def classify_failure(error: str | None) -> str | None:
    """Pipeline failures are not model failures. EXP-004: 38x HTTP 402 made three tasks
    score 0 for every condition and read as 'all strategies are bad' when the gateway had
    simply run out of quota. Reports must separate these."""
    if not error:
        return None
    e = error.lower()
    if "402" in e or "payment" in e or "quota" in e or "insufficient" in e:
        return "quota"
    if "timeout" in e or "timed out" in e:
        return "timeout"
    if "401" in e or "403" in e or "unauthorized" in e or "forbidden" in e:
        return "auth"
    if "429" in e or "rate" in e:
        return "rate_limit"
    if "500" in e or "502" in e or "503" in e or "bad gateway" in e:
        return "server"
    if "connection" in e or "network" in e or "urlopen" in e or "urlerror" in e:
        return "network"
    return "harness_other"


def score_output(task: dict, text: str, error: str | None = None) -> dict:
    if error:
        return {"pass_rate": None, "success": False, "failed": [], "failure_class": classify_failure(error)}
    res = [(a, check(a, text)) for a in task.get("assertions", [])]
    auto = [r for _, r in res if r is not None]
    return {"pass_rate": round(sum(auto) / len(auto), 3) if auto else None,
            "success": bool(auto) and all(auto),
            "failed": [a["type"] for a, r in res if r is False],
            "failure_class": None}


# ------------------------------------------------------------ stats
def wilson(k, n, z=1.96):
    if n == 0: return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(c - h, 3), round(c + h, 3))


def bootstrap_mean_ci(xs, iters=2000, seed=1):
    if not xs: return (0.0, 0.0, 0.0)
    rng = random.Random(seed)
    means = sorted(sum(rng.choice(xs) for _ in xs) / len(xs) for _ in range(iters))
    return (round(sum(xs) / len(xs), 3), round(means[int(.025 * iters)], 3), round(means[int(.975 * iters)], 3))


# ------------------------------------------------------------ runner
def record_run_evidence(evidence, task_class: str, plan: list | None, condition: str, score: dict,
                        task_id: str | None = None) -> None:
    """Close the loop: feed a finished run back into the evidence store so routing can adapt.

    Pipeline failures (quota / timeout / auth / ...) are infrastructure, not model behavior,
    so they are excluded -- exactly as lift math excludes them. Attribution: for `single` the
    one primitive is cleanly attributable; for `composition` we credit every primitive in the
    plan (weaker, heuristic) so the store still learns which atoms co-occur with success.
    `task_id` makes the write an upsert, so re-running the same task set replaces, not inflates.
    """
    if evidence is None or score.get("failure_class") is not None:
        return
    if condition not in ("single", "composition") or not plan:
        return
    if not task_class or task_class == "unknown":
        return
    win = bool(score.get("success"))
    for step in plan:
        pid = step.get("primitive")
        if pid:
            evidence.record(task_class, pid, win, task_id)


def run_benchmark(tasks, registry: Registry, model, out_dir: str | Path, conditions=CONDITIONS,
                  trials: int = 1, evidence: EvidenceStore | None = None,
                  record_store: EvidenceStore | None = None) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    trace, rows = out / "traces.jsonl", []
    for task in tasks:
        decisions = {m: route(task, registry, evidence, mode=m, log_path=out / "routing.jsonl")
                     for m in ("single", "composition")}
        for cond in conditions:
            plan = decisions[cond]["plan"] if cond in decisions else None
            if cond in decisions and decisions[cond]["status"] != "selected":
                cond_eff, plan = "strong", None  # declared fallback
            else:
                cond_eff = cond
            for trial in range(trials):
                # composition is a genuine two-pass run (draft -> independent verify -> repair),
                # not only a longer prompt. The extra call is a real cost and is reported as such.
                rec = execute(model, task, cond_eff, trace, verify=(cond_eff == "composition"),
                              repair=(lambda t, x: objective_violations(t, x, repair=True)) if cond_eff == "composition" else None,
                              registry=registry, plan=plan)
                s = score_output(task, rec["output"], rec["error"])
                rows.append({"task": task["id"], "condition": cond, "effective": cond_eff, "trial": trial,
                             "tokens": usage_tokens(rec["usage"]), **s})
                record_target = record_store or evidence
                if record_target is not None and cond in decisions:
                    record_run_evidence(record_target, decisions[cond]["features"]["task_class"],
                                        plan, cond_eff, s, task_id=task.get("id"))
    (out / "scores.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    report = summarize(rows)
    (out / "REPORT.md").write_text(render_report(report), encoding="utf-8")
    return report


def summarize(rows, references=REFERENCES) -> dict:
    by = defaultdict(list)
    for r in rows:
        by[(r["condition"], r["task"])].append(r)
    conds = sorted({r["condition"] for r in rows}, key=lambda c: CONDITIONS.index(c) if c in CONDITIONS else 99)
    tasks = sorted({r["task"] for r in rows})
    summary = {}
    for c in conds:
        rs = [r for r in rows if r["condition"] == c]
        k = sum(r["success"] for r in rs)
        tok = sum(r["tokens"] for r in rs)
        summary[c] = {"n": len(rs), "task_success_rate": round(k / len(rs), 3) if rs else 0,
                      "success_ci": wilson(k, len(rs)),
                      "mean_pass_rate": round(sum(r["pass_rate"] or 0 for r in rs) / max(len(rs), 1), 3),
                      "cost_per_success_tokens": round(tok / k) if k else None,
                      "fallbacks": sum(r["effective"] != r["condition"] for r in rs)}
    refs = [r for r in references if r in conds]
    # Pipeline failures (quota, auth, network) are infrastructure, not model behavior:
    # they are excluded from pass-rate math and reported separately. Content failures
    # stay in. EXP-004's 38x HTTP 402 would otherwise have read as 'everything is bad'.
    PIPELINE = {"quota", "auth", "rate_limit", "server", "network"}
    lifts = {}
    for ref in refs:
        per = {}
        for c in conds:
            if c == ref: continue
            diffs = []
            for t in tasks:
                a_all, b_all = by.get((c, t)), by.get((ref, t))
                a = [x for x in (a_all or []) if x.get("failure_class") not in PIPELINE]
                b = [x for x in (b_all or []) if x.get("failure_class") not in PIPELINE]
                if a and b:
                    diffs.append(sum(x["pass_rate"] or 0 for x in a) / len(a) - sum(x["pass_rate"] or 0 for x in b) / len(b))
            m, lo, hi = bootstrap_mean_ci(diffs)
            per[c] = {"lift": m, "ci95": [lo, hi], "paired_tasks": len(diffs),
                      "verdict": "lift" if lo > 0 else ("harm" if hi < 0 else "inconclusive")}
        lifts[ref] = per
    pipe = {}
    for c in conds:
        rs = [r for r in rows if r["condition"] == c and r.get("failure_class") in PIPELINE]
        if rs:
            pipe[c] = dict(Counter(r["failure_class"] for r in rs))
    return {"conditions": summary, "lift": lifts, "references": refs,
            "reference": refs[0] if refs else None, "pipeline_failures": pipe}


def render_report(rep: dict) -> str:
    L = ["# Benchmark report", "", "Objective assertions only. Blind human ranking is separate (see blind pack).", "",
         "| condition | n | success | 95% CI | mean pass | tokens/success | fallbacks |", "|---|---|---|---|---|---|---|"]
    for c, s in rep["conditions"].items():
        L.append(f"| {c} | {s['n']} | {s['task_success_rate']} | {s['success_ci']} | {s['mean_pass_rate']} | "
                 f"{s['cost_per_success_tokens']} | {s['fallbacks']} |")
    for ref, per in rep["lift"].items():
        L += ["", f"## Paired strategy lift vs `{ref}` (bootstrap 95% CI)", "",
              "| condition | lift | CI | tasks | verdict |", "|---|---|---|---|---|"]
        for c, l in per.items():
            L.append(f"| {c} | {l['lift']} | {l['ci95']} | {l['paired_tasks']} | {l['verdict']} |")
    if rep.get("pipeline_failures"):
        L += ["", "## Pipeline failures (infrastructure, excluded from lift math)", ""]
        for c, counts in rep["pipeline_failures"].items():
            L.append(f"- `{c}`: " + ", ".join(f"{k} x{v}" for k, v in sorted(counts.items())))
    L += ["", "Pre-registered falsification rule: if `composition` is not `lift` vs `strong_long` "
          "(the length- and coverage-matched baseline), explicit composition has no demonstrated "
          "independent value at this scale. Beating only `strong` is not enough."]
    return "\n".join(L) + "\n"


def export_blind(out_dir: str | Path, seed: int = 20261126, trial_only: int | None = None) -> Path:
    """traces.jsonl -> blind/<task>/<label>.md + key.json (keep key away from raters).

    trial_only: keep only the n-th attempt of each (task, condition); None keeps all,
    which is only useful for a small number of conditions.
    """
    out = Path(out_dir)
    recs = [json.loads(l) for l in (out / "traces.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    rng, key = random.Random(seed), {}
    seen: dict[tuple, int] = {}
    by = defaultdict(list)
    for r in recs:
        k = (r["task_id"], r["condition"])
        r["trial"] = seen.get(k, 0)
        seen[k] = r["trial"] + 1
        if r["error"] or (trial_only is not None and r["trial"] != trial_only):
            continue
        by[r["task_id"]].append(r)
    for tid, rs in by.items():
        rng.shuffle(rs)
        key[tid] = {}
        for i, r in enumerate(rs):
            lab = chr(65 + i)
            p = out / "blind" / tid / f"{lab}.md"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(r["output"], encoding="utf-8")
            key[tid][lab] = {"condition": r["condition"], "prompt_sha": r["prompt_sha"]}
    (out / "key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1), encoding="utf-8")
    return out / "blind"
