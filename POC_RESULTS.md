# POC Results — first reproducible code-asset evidence

**Date:** 2026-12-17 · **Scope:** main repo toolchain after PR #4 (code-build), PR #5 (code-bench)
and the MCP stdio server (`cr mcp`). All numbers below were produced by commands in this
repository on public repositories owned by the maintainer; raw outputs live under `runs/`
(not committed) and can be regenerated.

## 1. Verified code assets (`cr code-build`)

Command per repository:

```bash
cr code-build ../geointel       --owner greatbeing --out runs/review-geointel  --timeout 45
cr code-build ../stockintel     --owner greatbeing --out runs/review-stockintel --timeout 60
cr code-build ../modellens-repo --owner greatbeing --out runs/review-modellens --timeout 60
```

| repository | candidates | tested | retired | tests pinned (tested) | lines (tested) | verification tokens | seconds |
|---|---:|---:|---:|---:|---:|---:|---:|
| geointel | 28 | 27 | 1 | 280 | 5,836 | 0 | 19.0 |
| stockintel | 2 | 1 | 1 | 9 | 204 | 0 | 1.76 |
| modellens-repo | 3 | 3 | 0 | 82 | 1,337 | 0 | 10.12 |
| **total** | **33** | **31** | **2** | **371** | **7,377** | **0** | **30.87** |

- Retired: `gh.greatbeing.geointel.frameworks` (tests drifted from a sibling taxonomy) and
  `gh.greatbeing.stockintel.report.build_report` (its original tests fail); both kept as
  negative results, neither is offered by `recycle_search` by default.
- All three repositories are MIT-licensed. Every bundle includes the module, its local
  dependencies/fixtures, the oracle test and a sha256 file manifest. Missing local
  modules/fixtures were healed from the original repo during validation; the healed list is
  part of the evidence.
- These runs show **verification costs 0 tokens** and takes ~1 s per asset; most of the
  cost is the one-time extraction/validation work (fixed cost **F**, not yet measured in
  money or maintainer time).

## 2. Rebuild vs recycle smoke (`cr code-bench` + `cr mcp`)

Small smoke only — **not** an efficacy claim:

- Model: `mistral/codestral-2508`, 1 asset (`gh.greatbeing.geointel.analysis_score`),
  1 trial × 1 round.
- **A1** interface only: fail — 6,144 tokens.
- **A2** interface + original tests: fail — 1,293 tokens.
- **C** recycle the stored asset: **pass — 0 tokens, 0.14 s** (re-running the oracle).
- `cr mcp` real stdio probe on `geointel` (28 assets): `recycle_search` returned
  `gh.greatbeing.geointel.trigger_lint` for query “trigger lint”; `recycle_get` returned the
  full record (5 invariants for `analysis_score`); `recycle_verify` on `analysis_score`
  returned **pass, 5 tests, 0.133 s, 0 tokens**; `recycle_stats` returned
  28 total / 27 tested / 1 retired. The probe persisted the verification result to
  `runs/review-geointel/code-assets.json` (a git-ignored run output).

## 3. What is NOT claimed (honest limits)

- **No recycling rate or break-even N\* is claimed.** The fixed extraction/curation cost F
  and real adaptation/maintenance cost are not yet measured; `code-bench` reports
  expected cost per success (total tokens or seconds ÷ successes; `null` with zero
  successes) and `delta_vs_A2`, not a universal rate.
- The A1/A2/C smoke is 1 asset, 1 trial, 1 round, one model. The larger reference
  experiment (4 modules; 0/4 → 4/4 for a frontier model — historical evidence) is archived
  under `site/data/experiments/`; it is **not** a claim reproduced by this upstream bench
  and has known limits (small sample, stdlib-level dependencies, infra-dropped rounds).
- No external user or non-owned repository has validated the MCP workflow yet. This is
  internal dogfooding on the maintainer's own public repositories; Stage 3 acceptance in
  [ROADMAP.md](ROADMAP.md) is still open.
- Only Python modules with executable stdlib-compatible tests are handled. No third-party
  dependency environment lock, non-Python languages, or remote MCP transport.
- `code-build` on a new repository is local; `code-bench` needs an OpenAI-compatible
  endpoint (not run in CI; the unit tests inject fake models).

## 4. Reproduce

```bash
pip install -e .
cr validate && cr check-docs && python -m unittest discover -s tests
cr code-build ../geointel --owner greatbeing --out runs/review-geointel
cr mcp runs/review-geointel   # stdio; see docs/MCP.md
cr code-bench runs/review-geointel --model <consumer-model> --base-url <url> --api-key <key> \
    --assets gh.greatbeing.geointel.analysis_score --trials 1 --rounds 1 --out runs/code-bench
```
