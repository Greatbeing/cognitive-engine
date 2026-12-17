# Compute Recycling · 算力回收

> **Compute should not be single-use fuel. Past computation should
> become inheritable assets.**
> 算力不应是一次性燃料。历史计算应成为可继承的资产。

## The problem: code waste 代码垃圾

Models improve so fast that code written a month ago already looks
like waste to the next model — redundant, fragile, tangled. But every
line of that code was paid for in compute: GPU hours, electricity,
money. Throwing it away wholesale means that compute burned for
nothing.

The faster models evolve, the faster historical code depreciates, and
the larger the stock of wasted compute grows. Everyone is mining and
burning compute. Almost no one is recycling it.

## What Compute Recycling does

Compute Recycling recovers the effective part of past computation — the algorithms,
tools, skills, workflows and verified methods accumulated in
historical projects — and turns them into assets the next model, agent or project
can inherit instead of recomputing:

```text
historical projects / code / tools / skills / workflows
        |
        v
discover & extract candidate capabilities
        |
        v
abstract & standardize (IAS asset description)
        |
        v
independent validation (evidence, not claims)
        |
        v
asset registry (graded: tested / draft / retired)
        |
        v
retrieve, reuse, measure
        |
        v
feedback -> new versions, lineage, negative results kept
```

## The metric: recycling rate 回收率

Compute Recycling lives or dies by one number: **what fraction of historical compute
investment is extracted, validated and reused, avoiding recomputation**
— measured against the full lifecycle cost of extraction, adaptation
and maintenance. Reuse that costs more than rebuilding is not
recycling; it is hoarding.

The operational definition is kept in [docs/RECYCLING-RATE.md](docs/RECYCLING-RATE.md)
(draft v0.2): for code assets compare A1 (rebuild from interface), A2 (interface + original
tests) and C (recycle the stored asset) on the asset's own original tests; report expected
cost per success and Δ separately for tokens and time. Fixed extraction cost F is not yet
measured, so **no general recycling rate or break-even N\*** is claimed.

## Where this repo stands

This repository began as *cognitive-engine*, an audit-first harness
for measuring whether cognitive strategies beat strong baselines. That
work is the validation core, already real:

- an asset registry of 196 IAS assets with lifecycle grading
  (22 tested / 170 draft / 4 retired; tested = curation-reviewed,
  not yet experiment-validated);
- an experiment -> evidence -> routing loop with pre-registered
  falsification rules and published negative results
  (see `eval/NEGATIVE-RESULTS.md`);
- the one mechanism that replicated across experiments: an
  independent verify-and-repair loop.
- a working **code-asset pipeline**: `cr code-build` on three public repositories produced
  33 candidates → 31 tested / 2 retired, pinning 371 tests in 7,377 lines at 0 token and
  ~31 s (see [POC_RESULTS.md](POC_RESULTS.md)); `cr mcp` serves
  `recycle_search / recycle_get / recycle_verify / recycle_stats` over stdio.

The 196 writing atoms remain schema-valid but are a **frozen legacy audit corpus**, not the
active product line. What Compute Recycling adds on top of the audit core: verified code
extraction, the IAS standard, A1/A2/C measurement, and MCP cross-agent inheritance.

## Principles

1. **Evidence over claims.** An asset's grade is earned by independent
   validation, never self-declared.
2. **Negative results are assets.** Failures, boundaries and
   non-applicability are recorded, or the library poisons its users.
3. **Reuse must beat rebuild on full cost**, or the asset is retired.
4. **Provenance and license always travel with the asset.**

## Status

Early validation stage (0→1). The validation core, extraction sandbox, A1/A2/C meter and
MCP server exist and their tests pass; a full multi-asset measurement and external user
validation are still missing. Claims in this repo are limited to what its experiments
support; see [ROADMAP.md](ROADMAP.md) for the 30/90-day gates.
