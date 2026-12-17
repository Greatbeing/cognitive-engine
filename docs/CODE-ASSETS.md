# Stage 2 — Code assets: scan → sandbox verify → IAS records

This is the first working vertical slice of the generic extractor and sandbox validator. It
turns a historical Python repository into IAS v0.1 `kind: code` assets that are only
promoted when their own tests pass **today** in a clean environment.

No model calls, no network, no third-party dependencies: discovery is AST-only, validation
runs the repository's own test file with `python`.

## Commands

```bash
# discover candidates only (IAS records with lifecycle=candidate; never runs code)
cr extract path/to/repo --adapter code --owner yourname
#   optionally -> --out runs/candidates.json

# scan + extract + sandbox-verify + write IAS records and self-contained bundles
cr code-build path/to/repo --owner yourname --out runs/code-assets

# optional: measure what one successful reuse saves against rebuilding with a real model
cr code-bench runs/code-assets --model your-model --trials 2 --rounds 3 --out runs/code-bench

# what was written
#   runs/code-assets/code-assets.json      {"ias_version":"0.1","assets":[...]}
#   runs/code-assets/bundles/<asset-id>/   module + local deps + oracle test + healed fixtures
```

The default output directory is `runs/code-assets/` (git-ignored). The shipped
`assets/` registry is deliberately **not** modified: its counts are guarded by
`cr check-docs`, and code-asset promotion belongs to a curation step once a real run has
been reviewed.

## What becomes a candidate

A Python module becomes a candidate when:

- a test file (`test_*.py`) imports it, the test itself needs only the standard library
  plus local modules, and has at least 2 test functions;
- the module has at least one public function/class, is 12–1200 non-blank lines, imports
  only the standard library or local modules, and its local dependency closure stays
  within bounds (≤20 files, ≤6000 lines);
- the repository has a detectable licence (`provenance.license`; permissive licences set
  `provenance.license_reuse_ok = true`; everything else stays a pointer for curation).

The best oracle test for a module is the one with the fewest extra local imports, then
the most test functions.

## The IAS record

Every record validates against `schema/ias.schema.json` (`kind: code`, `lifecycle:
candidate`). Code-specific facts live in additive fields the schema already permits:

| Field | Content |
|---|---|
| `implementation` | `{type: "code", ref: "pkg/mod.py", language, sha256, loc, entrypoints[], imports[], local_dependencies[], files[], bundle}` |
| `oracle` | `{test, n_tests, tests[], invariants[]}` — invariants are the literal unittest/assert pins extracted from each test |
| `validation` | `{method: "unit-tests", criteria[], last_run, last_result, evidence_refs[]}` |
| `provenance` | source repository, commit, remote, module/test paths, licence, `license_reuse_ok` |
| `extraction` | deterministic score and reasons (why it was surfaced) |

## What the sandbox does

`compute_recycling.validate.sandbox.validate_code_asset(asset, repo_root=..., bundle_dir=...)`

1. materialises the module, declared local dependencies and the oracle test into
   `bundle_dir/<asset-id>/` (or a temporary directory);
2. runs the oracle test with a timeout in a clean subprocess (UTF-8, no bytecode; no
   provider API keys are passed through);
3. **self-heals** missing local modules (`ModuleNotFoundError`) and missing data files
   (`FileNotFoundError`) by copying them from the source repository, up to 24 rounds —
   every copied file is recorded in `healed` and included in the bundle manifest with a
   role: `module`, `test`, `dependency`, `fixture`;
4. classifies the result honestly:
   `pass` / `fail` / `needs_fixtures` / `needs_deps` / `timeout` / `error`;
5. returns an evidence record with `status`, `duration_s`, `tests_run`, `failed_tests`,
   `tokens: 0`, `healed`, `files[]` (path + sha256 + bytes + role), `attempts[]` and a
   bounded output tail.

### Lifecycle

`apply_evidence(asset, evidence)`:

- `pass` → `lifecycle: tested` (from `candidate` / `draft`);
- anything else → `lifecycle: retired`, with `negative_results[]` preserving the reason,
  timestamp, failing tests and output tail. Failures are kept as assets, never dropped.

The lifecycle is earned by execution, not by review. `tested` here means **the asset's
own oracle passed on the day of the run** — nothing about transfer or reuse value is
claimed (that is the recycling meter's job: `docs/RECYCLING-RATE.md`).

### Re-validation and integrity

Passing `bundle_dir` without `repo_root` re-runs the stored self-contained bundle. Before
running, the module's sha256 is checked against `implementation.sha256`; a mismatch raises
`ValueError` (you would no longer be testing the asset you shipped). Rebuild the bundle
with `repo_root` to pick up a new source revision.

## Real run (2026-12-17, geointel)

`cr code-build ../geointel --owner greatbeing` found **28** candidates, **27** passed their
own tests today, **1** was retired (`frameworks.py` — its expectations drifted from the
sibling `taxonomy.py`), 280 tests pinned, 0 tokens, ~30 s. `urlnorm.py` needed 13 files
(range: local modules and data) healed from the repository before its 11 tests passed —
that environment recipe is part of the asset. The output lives under `runs/` and is not
committed.

## Scope and limits

- Python only; stdlib-only tests for now (third-party dependencies need an environment
  lock, e.g. uv/pixi/Nix, which is future work).
- The oracle is the module's own primary test file, not the whole test suite.
- File-hash integrity covers the module body; use the full `files[]` manifest for bundle
  integrity checks.
- An example `code-assets.json` is a local run output, not a new release of the shipped
  `assets/` registry.

## Measuring: recycle vs rebuild (A1 / A2 / C)

`compute_recycling.measure.code_rebuild` adds the code-asset recycling meter on top of a
`code-build` output directory:

```bash
cr code-bench runs/code-assets --model <consumer-model> \
    --base-url <openai-compatible base> --api-key <key> \
    --trials 2 --rounds 3 --assets <id,name,...> --out runs/code-bench [--resume]
```

For every `tested` asset that has a stored bundle, three conditions are run:

| condition | what the consumer sees / does | oracle |
|---|---|---|
| **C · recycled reuse** | nothing is generated; run the stored bundle's oracle | original tests |
| **A1 · rebuild from interface** | model receives module description, public entrypoints and dependencies; must output the module source | original tests |
| **A2 · rebuild from interface + oracle** | same prompt plus the original test suite source | original tests |

Rules:

- **C costs 0 tokens**; its cost is only verification time (`verify_s`).
- A1/A2 allow at most `rounds` attempts. After a failing attempt the test output is fed
  back (repair loop); every attempt's tokens and latency are summed, including failures.
- **Success** = the asset's original test file exits 0. The oracle is the asset's own
  original test; the consumer model never grades itself.
- Transport / gateway errors are recorded in `attempts[].error` and counted separately as
  `infra_errors` — they are not content failures.
- `expected_tokens_per_success = tokens_total / successes` and
  `expected_seconds_per_success = total(generate + verify) / successes` (failed attempts
  included). With no successes the value is `null`, not zero.
- `summary.delta_vs_A2` reports tokens and seconds saved per successful reuse relative to
  A2 (C uses 0 tokens). **The fixed extraction cost F is not measured here, so no
  break-even N\* is claimed**; see `docs/RECYCLING-RATE.md` for the full-cost principle.
- This module only measures. It does not promote, retire or modify assets. Results are
  written to `<out>/bench-results.json` and `<out>/REPORT.md`; `<out>/work/` holds the
  per-trial sandboxes.

The consumer client is `CodeBenchModel`, a small OpenAI-compatible `chat/completions`
caller (`temperature` 0.2, `max_tokens` 6000 by default; override with
`--temperature` / `--max-tokens`). For offline checks, tests inject fake models directly
into `run_rebuild_trial` / `run_code_bench`.

### Evidence boundary

The reference implementation's published run on 4 historical modules (one frontier model
and one code-specialised model) is that repository's own measurement, not a claim made by
this code. Run `cr code-bench` against your own `cr code-build` output to obtain numbers
for your assets and your consumer model; report the model, rounds, trials and failures
together with the result.

## Inherit over MCP (`cr mcp`)

The same `code-build` output directory can be served to any MCP client over stdio:

```bash
cr code-build ../geointel --owner greatbeing --out runs/code-assets
cr mcp runs/code-assets
```

Four tools: `recycle_search` (tested-only by default), `recycle_get` (full IAS record),
`recycle_verify` (sha256 check + original oracle re-run; persists pass → tested / fail →
retired) and `recycle_stats`. See [MCP.md](MCP.md) for client configuration, schemas and
limits. The first real smoke and the exact scope of what is claimed are in
[POC_RESULTS.md](../POC_RESULTS.md).
