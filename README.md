# Cognitive Engine

> An open, audit-first harness for measuring whether cognitive strategies (prompt atoms,
> skills, multi-pass pipelines) actually beat strong baselines — with confidence intervals,
> paired tasks, and honest negative results.

**Start here: [eval/NEGATIVE-RESULTS.md](eval/NEGATIVE-RESULTS.md) — five controlled experiments, 700+ model calls, and the finding that structured prompt atoms showed no measurable gain over a strong prompt. What did replicate: an independent verify-and-repair loop catching privacy leaks that every single-pass condition leaked.**

**Status:** research tool, v0.1. Four controlled experiments run (370 model calls).
The headline claim of a "general cognitive engine" is **not yet supported**; what is
supported and usable today is the evaluation harness. See `eval/DIAGNOSIS.md` and
`eval/REVIEW.md`.

## What this is

Most prompt/skill repositories ship claims like "this technique works". This repo ships
**measurements**: same model, same task, same material, paired conditions, pre-registered
verdict rules, Wilson/bootstrap confidence intervals, and published failures.

Core design decisions (each earned by an experiment):

| Decision | Why |
|---|---|
| `strong_long` baseline (length + coverage matched) | A multi-step prompt often wins only by writing longer. EXP-001 showed all conditions saturate otherwise. |
| Pre-registered falsification rule | Verdicts are decided before seeing results: CI lower bound > 0 vs `strong_long`, or "not demonstrated". |
| Two-pass composition = draft → independent verify → measured repair → length restore | The only mechanism that ever beat single-pass (x06 privacy: single-pass 12/12 leaked, verify loop 3/3 clean in EXP-002). |
| Monotonic guard | A later stage may never ship more measured violations than an earlier one (EXP-003: the expand pass re-introduced a removed phone number). |
| Intermediate drafts kept in every trace | Needed to attribute where a fix or a regression happened. |
| Failures are results | Harness errors and refusals count as failures; no cherry-picking. |

## Quick start

```bash
git clone https://github.com/Greatbeing/cognitive-engine.git
cd cognitive-engine

# 1. validate the primitive registry (186 primitives: 182 domain + 4 general, 23 families)
python -m cognitive_engine lint

# 2. see a routing decision (deterministic, logged, explainable)
python -m cognitive_engine route "写一篇公众号文章：年轻人周末流行逛菜市场"

# 3. run the benchmark offline (mock model, no API needed) on the bundled trap task set
python -m cognitive_engine bench --tasks eval/tasks/exp-004.json --model mock --limit 4 --out runs/smoke
#    (for the full writing-engines corpus, clone it next to this repo and drop the --tasks flag)

# 4. run it against any OpenAI-compatible endpoint (incl. a local gateway)
set CE_BASE_URL=http://127.0.0.1:3425/v1
set CE_API_KEY=local
set CE_MODEL=tencent-cloud/deepseek-v4-pro
python -m cognitive_engine bench ../writing-engines --model %CE_MODEL% --split test --trials 3 --out runs/exp

# 5. export a blind-ranking pack for human raters (key.json stays with you)
python -m cognitive_engine blind runs/exp
```

## Experiment → evidence → routing loop

The router is evidence-driven, not a fixed template: for each task class it ranks candidate
primitives by their recorded win-rate (`EvidenceStore`), falling back to engine affinity and
completeness only when evidence is tied. To close the loop, `bench` and `cog run` write every
content-evaluated run back into an `EvidenceStore` (`--evidence PATH`). Reuse the same path across
runs to accumulate evidence; `route` then re-ranks toward primitives that have actually won on
similar tasks. Pipeline failures (quota / timeout / auth) are infrastructure and are never recorded
as losses. Outcomes are upserted per task, so re-running the same task set **replaces** prior
outcomes instead of double-counting them.

For a clean controlled measurement, pass `--freeze-evidence`: routing is frozen to the loaded
evidence for the whole run, while this run's outcomes are written to a *separate* file, so the
experiment cannot influence its own routing. `python -m cognitive_engine learn --tasks TASKS`
runs a set, accumulates evidence, and prints which tasks' routing changed as a result.

See `tests/test_core.py::test_run_feeds_evidence_loop` for an end-to-end check and
`tests/test_core.py::test_evidence_no_double_count` for the upsert guarantee.

Conditions: `baseline` (task only) / `strong` (expert one-shot prompt) / `strong_long`
(expert prompt + length/coverage matched — the primary reference) / `single` (one
primitive) / `composition` (primitive sequence + verify/repair loop).

## Reading a report

`runs/<name>/REPORT.md` contains per-condition success with Wilson CIs and paired
strategy lift vs both `strong_long` and `strong`. Verdict vocabulary: `lift` /
`harm` / `inconclusive`. `inconclusive` is a valid, publishable outcome — all four
experiments so far ended there or worse, and those records are in `eval/`.

## Layout

```
schema/            primitive + contract JSON schemas (TaskSpec, RoutingDecision, ExecutionTrace)
registry/          182 domain atoms imported from writing-engines + 4 general verification primitives
                   └─ core-proposal.json: curated 18-atom proposed core + 4 retired (see cog_curate.py)
cognitive_engine/  registry, router, runtime (two-pass verify loop), evaluation engine
eval/              experiment records (EXP-001..004, DIAGNOSIS, REVIEW, NEGATIVE-RESULTS), trap tasks
tests/             14 unit tests
```

## Curating atoms

The spec's rule is that atoms **earn** promotion through evidence — they are never
batch-stamped. `cog_curate.py` is the human-in-the-loop workflow:

```bash
python cog_curate.py review --top 25        # ranked by cross-family generality x quality
python cog_curate.py promote we.luxun.a1 --reason "multi-engine family, testable output"
python cog_curate.py retire  we.xxx.a1  --reason "single-clause, not actionable"
python cog_curate.py core 20                # emit a curated core-set proposal
```

Current registry: **22 tested** atoms (each with a promotion record: who/when/why), 160 draft, 4 retired (single-clause or unsafe-without-sourcing), plus 4 general verification primitives. Tested families: 不收的收尾、典型画像、冷笔白描、反转揭底、命名、回环呼应、小处起笔、换层级、数据压舱、正经夸张、比喻、自嘲、金句断语、预设驳论.

**The router only routes to the tested pool** — promotion has real consequences.

**What `tested` means here:** passed curation review (an explicit, >=2-step, triggerable,
testable operation). It does **not** mean an experiment has validated it. Each tested atom
carries `reviewed.kind`: `review-only` (no run yet — currently all 22) or
`review-only-with-source-evidence`. Real evidence comes only from an atom appearing in an
evaluated plan; see `eval/NEGATIVE-RESULTS.md` for why we do not claim more than that. See
[CONTRIBUTING.md](CONTRIBUTING.md) for the five acceptance criteria and the PR flow.

## What has been established (and what has not)

Established: the harness runs end-to-end on a real model; trap tasks can discriminate
conditions; the verify loop is the only mechanism that ever blocked privacy leakage
that every single-pass condition leaked (x06, 12/12 vs 3/3 in EXP-002; later runs
regressed when stages were added — see EXP-003).

Not established: that writing atoms improve output (zero measurable effect in four
experiments), that the router earns its complexity, or any cross-model claim.

## License

MIT.
