<div align="center">

# Compute Recycling · 算力回收

**Compute should not be single-use fuel. Past computation should become inheritable assets.**

Recover the effective capabilities inside historical projects, validate them
independently, and make them inheritable by the next model, agent, or project —
instead of recomputing from zero.

[![CI](https://github.com/Greatbeing/compute-recycling/actions/workflows/tests.yml/badge.svg)](https://github.com/Greatbeing/compute-recycling/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](pyproject.toml)
[![Assets](https://img.shields.io/badge/assets-196%20graded-informational.svg)](#asset-registry)
[![Status](https://img.shields.io/badge/status-stage%201%20skeleton-orange.svg)](ROADMAP.md)

[Problem statement](COMPUTE-RECYCLING.md) ·
[Asset standard (IAS)](docs/IAS.md) ·
[Recycling rate](docs/RECYCLING-RATE.md) ·
[Roadmap](ROADMAP.md) ·
[Negative results](eval/NEGATIVE-RESULTS.md)

</div>

---

## The problem: code waste is wasted compute

Models now improve so fast that code written a month ago already looks like
garbage to the next model — redundant, fragile, tangled. The usual response
is to throw it away and regenerate.

But every line of that code was paid for in compute: GPU hours, electricity,
money, human attention. Throwing it away wholesale means that compute burned
for nothing. The faster models evolve, the faster historical code depreciates,
and the larger the stock of wasted compute grows.

Everyone is mining and burning compute. Almost no one is recycling it.

## Core concepts

| Concept | Meaning |
|---|---|
| **Code waste** 代码垃圾 | Historical code and artifacts that look obsolete to the next model, yet embed paid-for computation. |
| **Compute legacy** 算力遗产 | The effective capabilities inside that waste — algorithms, tools, skills, workflows — worth inheriting rather than recomputing. |
| **Recycling rate** 回收率 | The fraction of historical compute investment that is extracted, validated, and reused, avoiding recomputation — measured against full lifecycle cost, with the negative-transfer rate reported alongside. Reuse that costs more than rebuilding is not recycling; it is hoarding. |
| **IAS** | The asset standard: every recycled capability is a graded, evidence-carrying asset, never a self-declared claim. See [docs/IAS.md](docs/IAS.md). |

## Architecture: four engines

```mermaid
flowchart LR
    H[Historical projects<br/>code · skills · workflows] --> E[① Extractor<br/>extract/]
    E --> V[② Validator<br/>validate/]
    V --> R[③ Registry<br/>registry/]
    R --> U[Reuse by next model,<br/>agent, or project]
    U --> M[④ Recycling meter<br/>measure/]
    M -. recycling rate +<br/>negative-transfer rate .-> R
```

| Engine | What it does | Status |
|---|---|---|
| ① Extractor `extract/` | Historical project → candidate IAS assets | writing-engines adapter works; generic repo scan is stage 2 |
| ② Validator `validate/` | Independent evidence, not claims | Real: paired baselines, confidence intervals, verify-and-repair loop, published negative results |
| ③ Registry `registry/` | Graded assets, evidence, reuse decisions | Real: 196 assets, lifecycle grading, evidence-driven selection |
| ④ Recycling meter `measure/` | A/B/C comparison, full lifecycle cost | Accounting structure shipped; first real run is stage 2 |

## Quick start

```bash
git clone https://github.com/Greatbeing/compute-recycling.git
cd compute-recycling
pip install -e .            # provides the `cr` CLI (stdlib only)

cr validate                 # IAS-validate the asset registry (196 assets)
cr list --lifecycle tested  # graded assets
cr route "写一篇公众号文章：年轻人周末流行逛菜市场"
cr bench --tasks eval/tasks/exp-004.json --model mock --limit 4 --out runs/smoke
cr check-docs               # doc/registry drift guard

# against any OpenAI-compatible endpoint:
export CR_BASE_URL=https://api.openai.com/v1
export CR_API_KEY=<your-key>
export CR_MODEL=<model-name>
cr bench --tasks eval/tasks/exp-004.json --model "$CR_MODEL" --trials 3 --out runs/exp
```

No install needed: `python -m compute_recycling <cmd>` works too.

## Asset registry

Current registry: 196 assets (192 writing-engines atoms + 4 general
verification assets), 24 families, **22 tested** atoms, 170 draft,
4 retired. Tested families (13): 不收的收尾、典型画像、冷笔白描、
反转揭底、回环呼应、小处起笔、换层级、数据压舱、正经夸张、比喻、
自嘲、金句断语、预设驳论.

What `tested` means: passed curation review (explicit, ≥2-step,
triggerable, testable operation) — **not** experiment-validated.
Selection only routes to the tested pool. Most draft atoms are still
single-step index entries, not independently reusable assets; they are
graded as such rather than dressed up.

## Evidence so far — the honest version

This repo began as *cognitive-engine*, an audit-first harness for measuring
whether cognitive strategies beat strong baselines. Five controlled
experiments, 700+ model calls:

- Structured prompt atoms showed **no measurable gain** over a strong prompt.
- The one mechanism that replicated is an independent verify-and-repair
  loop: single-pass generation leaked privacy 12/12, the verify loop
  was clean 3/3.

Full record: [eval/NEGATIVE-RESULTS.md](eval/NEGATIVE-RESULTS.md). That
validation core is what Compute Recycling builds on — assets earn their
grade, negative results are kept, and **no recycling rate is claimed until
the stage-2 A/B/C run produces one**. Current state, plainly: a validation
core and asset registry, an asset schema, and a four-engine skeleton.
No users yet, no measured rate yet.

## Where recycled assets go

This repo is the supply half of a two-repo system: extraction, validation,
grading, and the recycling rate. The reuse half is
[AI-Knowledge-Bank](https://github.com/Greatbeing/AI-Knowledge-Bank) —
intelligence reuse, where graded assets are catalogued, composed, and evolve
through real reuse signals; reuse events flow back here to give the
recycling rate its numerator. Repositories stay independent; the asset
standard is shared. Details:
[docs/RECYCLING-RATE.md](docs/RECYCLING-RATE.md).

## Roadmap

| Stage | Goal | State |
|---|---|---|
| 0 | Rebrand, stop the drift: rename, re-extract, honest docs | Done |
| 1 | Four-engine skeleton + IAS v0.1, 196 assets migrated and validated | Done |
| 2 | Generic extractor (repo scan) + first measured recycling rate (A/B/C) | Next |
| 3 | Cross-agent inheritance: assets consumed by agents other than the one that produced them | Planned |

Acceptance criteria per stage: [ROADMAP.md](ROADMAP.md).

## Repository layout

```
compute_recycling/
  extract/     ① writing_engines adapter, repo_scan (stage 2), base contract
  validate/    ② evaluation (assertions/CI/blind), runtime (verify-repair), sandbox (stage 2)
  registry/    ③ store (IAS load/lint), evidence, select (reuse decision)
  measure/     ④ recycling_rate (A/B/C), report
  domains/     writing domain pack (task classes, prompts)
  ias.py       IAS v0.1 entry point    cli.py  single `cr` CLI
schema/        ias.schema.json, contracts.schema.json
assets/        writing-engines.json (192, source-versioned), general.json (4)
eval/          experiment records EXP-001..004, NEGATIVE-RESULTS, trap tasks
experiments/   drift.py; archive/ one-off scripts
docs/          IAS.md, RECYCLING-RATE.md, archive/ (cognitive-engine era)
tests/         18 unit tests
```

## Documentation

- [COMPUTE-RECYCLING.md](COMPUTE-RECYCLING.md) — problem, loop, principles
- [docs/IAS.md](docs/IAS.md) — asset standard v0.1
- [docs/RECYCLING-RATE.md](docs/RECYCLING-RATE.md) — the metric, and where assets go
- [ROADMAP.md](ROADMAP.md) — staged plan with acceptance criteria
- [CONTRIBUTING.md](CONTRIBUTING.md) — asset acceptance criteria

## License

[MIT](LICENSE) © 2026 Greatbeing
