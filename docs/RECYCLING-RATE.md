# Recycling Rate / Δ — measurement definition (draft v0.2)

**Status:** draft v0.2, 2026-12-17. Supersedes the writing-centric draft v0.1. No recycling
rate or break-even N\* has been claimed yet; `cr code-bench` (see [CODE-ASSETS.md](CODE-ASSETS.md))
implements the code-asset comparison below. `POC_RESULTS.md` records the first smoke and
its limits.

## Question

For a historical module whose tests pass today, what does verified reuse save over
rebuilding it with a given consumer model — and from how many reuses does that pay back
the one-time extraction/validation cost?

## Three conditions (same asset, same model where applicable, same oracle)

| condition | what the consumer gets / does | oracle | token cost |
|---|---|---|---|
| **A1** rebuild from interface | purpose, public entrypoints, dependencies — **no test source** | asset's original tests | all attempts, repair rounds included |
| **A2** rebuild from interface + oracle | A1 plus the original test suite source | asset's original tests | all attempts, repair rounds included |
| **C** recycled reuse | nothing generated; run the stored bundle's original tests | asset's original tests | **0** |

**Success** = the asset's original test file exits 0. The consumer model never grades
itself. Transport/gateway errors are `infra_errors`, recorded separately from content
failures. A failed attempt is never dropped from cost.

## Cost terms

- `expected_tokens_per_success = tokens_total / successes` (failures and repairs included;
  `null` when there are no successes, never 0).
- `expected_seconds_per_success = total(generate + verify seconds) / successes`.
- **Δ** (per successful reuse) = expected rebuild cost per success − expected recycle cost
  per success. Report tokens, wall-clock seconds and (when known) money separately; do
  not collapse them into one unweighted number.
- **F** = fixed one-time cost to extract, validate, index and license an asset (maintainer
  time, compute, storage, curation). F is **not** measured by `cr code-bench` today.
- **N\*** = F / Δ: number of successful reuses at which cumulative savings equal F. It is
  only meaningful when Δ > 0 and F is measured for a concrete setting; otherwise leave it
  unreported.

## Report together, never alone

- model name/version, temperature, max_tokens, rounds, trials, asset selection and the
  date of the run;
- first-shot pass rate and pass-within-rounds rate for A1/A2 (the difference is the value
  of the oracle as a repair guide);
- total tokens, expected cost per success, delta vs A2, infra error count;
- negative transfer (reused assets that made things worse), maintenance/adaptation cost,
  and human intervention per asset;
- fixed cost F and its source (or an explicit “not measured”);
- failures and retired assets, not only successes.

- task success rate and quality vs baseline;
- negative-transfer rate (assets that made things worse);
- reuse success rate and cross-task transfer rate;
- human intervention per asset.

A recycling rate without its negative-transfer rate is marketing,
not measurement.

## Where recycled assets go: AI-Knowledge-Bank

This repo is the **source** half of a two-repo system. It answers:
what in historical computation is worth keeping, why should it be
trusted, and how much was recovered (extraction, independent
validation, grading, recycling rate).

The **reuse** half is
[AI-Knowledge-Bank](https://github.com/Greatbeing/AI-Knowledge-Bank):
intelligence reuse — letting intelligence assets evolve
automatically as a complex system. Recycled assets are imported
there in layers (validated assets visible, unvalidated ones in a
candidate pool, retired ones excluded), then discovered, composed,
and actually used. Reuse events (asset, composition partners,
outcome, cost) are recorded append-only and flow back here, where
the `measure/` engine turns them into the recycling rate's
numerator and reuse metrics.

Division of labor: this repo = extraction / validation / grading /
recycling rate; AI-Knowledge-Bank = catalog / retrieval /
composition / reuse signals / evolution metrics. The asset
standard is shared (capability-manifest schema 1.1, with IAS
review/quality/economics/lineage fields merged in). Repos stay
independent; the data layer connects them. See
[AI-Knowledge-Bank/docs/POSITIONING.md](https://github.com/Greatbeing/AI-Knowledge-Bank/blob/main/docs/POSITIONING.md)
for the full positioning and an honest list of what is not yet
implemented (reuse-event storage pending KV binding, composition
metrics not yet built, no measured recycling rate yet).
**Current evidence boundary:** `POC_RESULTS.md` has a 1-asset × 1-trial × 1-round smoke
(A1 fail 6,144 tokens; A2 fail 1,293 tokens; C pass 0 tokens / 0.14 s). That is enough to
exercise the tooling, not to claim a general recycling rate. The writing-engines A/B/C
definition from v0.1 is kept in the audit archive and is not the active metric for code
assets.
