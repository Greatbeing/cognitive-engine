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

What Compute Recycling adds on top: extraction from arbitrary repositories, the IAS
asset standard, recycling-rate measurement, and cross-agent transfer.

## Principles

1. **Evidence over claims.** An asset's grade is earned by independent
   validation, never self-declared.
2. **Negative results are assets.** Failures, boundaries and
   non-applicability are recorded, or the library poisons its users.
3. **Reuse must beat rebuild on full cost**, or the asset is retired.
4. **Provenance and license always travel with the asset.**

## Status

Research stage. The validation core works and its negative results are
published; extraction and recycling-rate measurement are being built.
Claims in this repo are limited to what its experiments support.
