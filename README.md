# Compute Recycling · 算力回收

> **Compute should not be single-use fuel. Past computation should
> become inheritable assets.**
>
> Models evolve so fast that last month's code already looks like
> waste — but it was paid for in compute. Compute Recycling recovers
> the effective capabilities inside historical projects, validates
> them independently, and makes them inheritable by the next model,
> agent or project, instead of recomputing from zero.

**Current focus — verified code inheritance for Coding Agents:** turn an old Python repository into a local, verified code-asset library with `cr code-build`; then let an agent search it, fetch the evidence and re-run the original tests over MCP with `cr mcp runs/code-assets` ("verify before you inherit").

Start with [COMPUTE-RECYCLING.md](COMPUTE-RECYCLING.md) for the problem and principles, [POC_RESULTS.md](POC_RESULTS.md) for what has actually been measured, and [ROADMAP.md](ROADMAP.md) for the current stage gates.

**Project site (in this repo):** <https://greatbeing.github.io/compute-recycling/> — a self-contained single-page experience built from [`site/`](site/README.md), deployed by the Pages workflow on every push to `main`.

## Four engines

| Engine | What it does | Status |
|---|---|---|
| ① Extractor `extract/` | historical project → candidate IAS assets | **code adapter**: AST discovery of Python modules with their own executable oracle (`repo_scan` + `code_pipeline`); writing-engines adapter is legacy |
| ② Validator `validate/` | independent evidence, not claims | **code sandbox**: clean-room oracle runs, self-healing fixtures, sha256 checks, honest status; plus paired baselines/CIs/verify-repair loop from the audit era |
| ③ Registry `registry/` | graded assets, evidence, reuse decisions | writing registry: 196 legacy assets (validated); **code assets**: `runs/code-assets/code-assets.json` + bundles written by `cr code-build`, served by `cr mcp` |
| ④ Recycling meter `measure/` | A1/A2/C comparison for code assets | `code_rebuild.py` + `cr code-bench` merged; first small-sample smoke in `POC_RESULTS.md`; full recycling rate / N* not yet claimed |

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

**Legacy status:** these 196 writing assets are kept as an auditable negative-results corpus and are still schema-validated; they are **not the active product line**. New work should target the code-asset pipeline below.

### Verified code assets (current main)

- `cr code-build` on three public repositories — geointel, stockintel, modellens-repo — produced **33 candidates → 31 tested / 2 retired**, **371 tests** pinned, **7,377** lines, **0 tokens**, ~31 s. Re-run it yourself; details and limits are in [POC_RESULTS.md](POC_RESULTS.md).
- **MCP stdio server** (`cr mcp runs/code-assets`) exposes four tools: `recycle_search` (tested by default), `recycle_get`, `recycle_verify` (checks the implementation hash, runs the original tests, persists pass → tested / fail → retired), `recycle_stats`.
- A1/A2/C rebuild-vs-recycle measurement is available (`cr code-bench`). The first smoke (codestral, 1 asset × 1 trial × 1 round) showed A1 fail with 6,144 tokens, A2 fail with 1,293 tokens, C pass with 0 tokens in 0.14 s — a smoke, not a general efficacy claim.

## Quick start

```bash
git clone https://github.com/Greatbeing/compute-recycling.git
cd compute-recycling
pip install -e .            # provides the `cr` CLI (stdlib only)

cr validate                 # IAS-validate the asset registry (196 assets)
cr list --lifecycle tested  # graded assets
# stage 2 code assets: scan a repository -> sandbox-verify -> IAS records + bundles
cr code-build path/to/repo --owner yourname --out runs/code-assets
# MCP stdio server over those assets: recycle_search / recycle_get / recycle_verify / recycle_stats
cr mcp runs/code-assets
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
  mcp_server.py  MCP stdio server for code assets (recycle_search/get/verify/stats)
schema/        ias.schema.json, contracts.schema.json
assets/        writing-engines.json (192, source-versioned), general.json (4)
eval/          experiment records EXP-001..004, NEGATIVE-RESULTS, trap tasks
experiments/   drift.py; archive/ one-off scripts
docs/          IAS.md, RECYCLING-RATE.md, CODE-ASSETS.md, MCP.md, archive/ (cognitive-engine era)
site/          promotional website: src/, build.py, data snapshot, experiments, docs/ screenshots -> index.html (GitHub Pages)
tests/         40 unit tests
```

## Docs

- [COMPUTE-RECYCLING.md](COMPUTE-RECYCLING.md) — problem, loop, principles
- [docs/IAS.md](docs/IAS.md) — asset standard v0.1
- [docs/RECYCLING-RATE.md](docs/RECYCLING-RATE.md) — the metric
- [docs/CODE-ASSETS.md](docs/CODE-ASSETS.md) — stage 2 code assets: scan → sandbox verify → IAS records
- [docs/MCP.md](docs/MCP.md) — MCP stdio tools and a 5-minute agent workflow
- [POC_RESULTS.md](POC_RESULTS.md) — first reproducible code-asset evidence + honest limits
- [site/README.md](site/README.md) — project website: design, data provenance, local build (`python site/build.py`)
- [ROADMAP.md](ROADMAP.md) — staged plan with acceptance criteria
- [CONTRIBUTING.md](CONTRIBUTING.md) — asset acceptance criteria

License: MIT.
