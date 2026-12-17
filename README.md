# Compute Recycling · 算力回收

> **Compute should not be single-use fuel. Past computation should
> become inheritable assets.**
>
> Models evolve so fast that last month's code already looks like
> waste — but it was paid for in compute. Compute Recycling recovers
> the effective capabilities inside historical projects, validates
> them independently, and makes them inheritable by the next model,
> agent or project, instead of recomputing from zero.

Start with [COMPUTE-RECYCLING.md](COMPUTE-RECYCLING.md) for the
problem (code waste), the recycling-rate metric, and the principles.

**Project site (in this repo):** <https://greatbeing.github.io/compute-recycling/> — a self-contained single-page experience built from [`site/`](site/README.md), deployed by the Pages workflow on every push to `main`.

## Four engines

| Engine | What it does | Status |
|---|---|---|
| ① Extractor `extract/` | historical project → candidate IAS assets | writing-engines adapter + **code adapter** (`repo_scan`: AST discovery of modules with their own executable oracle) |
| ② Validator `validate/` | independent evidence, not claims | real: paired baselines, CIs, verify-repair loop, published negative results; **code sandbox** (`sandbox.py`: clean-room oracle runs, self-healing fixtures, honest status) |
| ③ Registry `registry/` | graded assets, evidence, reuse decisions | real: 196 assets, lifecycle grading, evidence-driven selection |
| ④ Recycling meter `measure/` | A/B/C comparison, full lifecycle cost | accounting structure shipped; first real run is stage 2 |

## Evidence so far (honest version)

This repo began as *cognitive-engine*, an audit-first harness for
measuring whether cognitive strategies beat strong baselines. Five
controlled experiments, 700+ model calls: structured prompt atoms
showed **no measurable gain** over a strong prompt; the one mechanism
that replicated is an independent verify-and-repair loop (single-pass
leaked privacy 12/12, verify loop 3/3 clean). Full record:
[eval/NEGATIVE-RESULTS.md](eval/NEGATIVE-RESULTS.md). That validation
core is what Compute Recycling builds on — assets earn their grade,
negative results are kept, and no recycling rate is claimed until
the stage-2 A/B/C run produces one.

Current registry: 196 assets (192 writing-engines atoms + 4 general
verification assets), 24 families, **22 tested** atoms, 170 draft,
4 retired. Tested families (13): 不收的收尾、典型画像、冷笔白描、
反转揭底、回环呼应、小处起笔、换层级、数据压舱、正经夸张、比喻、
自嘲、金句断语、预设驳论.

What `tested` means: passed curation review (explicit, ≥2-step,
triggerable, testable operation) — **not** experiment-validated.
Selection only routes to the tested pool.

## Quick start

```bash
git clone https://github.com/Greatbeing/compute-recycling.git
cd compute-recycling
pip install -e .            # provides the `cr` CLI (stdlib only)

cr validate                 # IAS-validate the asset registry (196 assets)
cr list --lifecycle tested  # graded assets
# stage 2 code assets: scan a repository -> sandbox-verify -> IAS records + bundles
cr code-build path/to/repo --owner yourname --out runs/code-assets
# optional: measure rebuild (A1/A2) vs recycle (C) cost on those assets with a real model
cr code-bench runs/code-assets --model "$CR_MODEL" --trials 2 --rounds 3 --out runs/code-bench
cr route "写一篇公众号文章：年轻人周末流行逛菜市场"
cr bench --tasks eval/tasks/exp-004.json --model mock --limit 4 --out runs/smoke
cr check-docs               # doc/registry drift guard

# against any OpenAI-compatible endpoint:
export CR_BASE_URL=https://api.openai.com/v1
export CR_API_KEY=...
export CR_MODEL=<model-name>
cr bench --tasks eval/tasks/exp-004.json --model "$CR_MODEL" --trials 3 --out runs/exp
```

No install needed: `python -m compute_recycling <cmd>` works too.

## Layout

```
compute_recycling/
  extract/     ① writing_engines adapter, repo_scan + code_pipeline (code assets), base contract
  validate/    ② evaluation (assertions/CI/blind), runtime (verify-repair), sandbox (code assets)
  registry/    ③ store (IAS load/lint), evidence, select (reuse decision)
  measure/     ④ recycling_rate (A/B/C), report, code_rebuild (code-asset A1/A2/C bench)
  domains/     writing domain pack (task classes, prompts)
  ias.py       IAS v0.1 entry point    cli.py  single `cr` CLI
schema/        ias.schema.json, contracts.schema.json
assets/        writing-engines.json (192, source-versioned), general.json (4)
eval/          experiment records EXP-001..004, NEGATIVE-RESULTS, trap tasks
experiments/   drift.py; archive/ one-off scripts
docs/          IAS.md, RECYCLING-RATE.md, CODE-ASSETS.md, archive/ (cognitive-engine era)
site/          promotional website: src/, build.py, data snapshot, docs/ screenshots -> index.html (GitHub Pages)
tests/         34 unit tests
```

## Docs

- [COMPUTE-RECYCLING.md](COMPUTE-RECYCLING.md) — problem, loop, principles
- [docs/IAS.md](docs/IAS.md) — asset standard v0.1
- [docs/RECYCLING-RATE.md](docs/RECYCLING-RATE.md) — the metric
- [docs/CODE-ASSETS.md](docs/CODE-ASSETS.md) — stage 2 code assets: scan → sandbox verify → IAS records
- [site/README.md](site/README.md) — project website: design, data provenance, local build (`python site/build.py`)
- [ROADMAP.md](ROADMAP.md) — staged plan with acceptance criteria
- [CONTRIBUTING.md](CONTRIBUTING.md) — asset acceptance criteria

License: MIT.
