# Recycling Rate / Δ — measurement definition (draft v0.3)

**Status:** draft v0.3, 2026-12-18 (dual denominators, equal-compute baseline, retirement). Supersedes the writing-centric draft v0.1. No recycling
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

## Dual denominators (v0.3)

Two rates, always reported together with their conversion rate:

- **Compute denominator** -- avoided compute / historical compute
  (the A1/A2/C token delta above). For narrative and concept
 占位. Its denominator is sunk cost and its numerator depreciates
  roughly 13x/year at fixed capability, so it must never be the
  pricing or acceptance number.
- **Human-hours denominator** -- review-free reuse hours saved /
  recycling hours invested (extraction + validation + contract).
  For pricing and acceptance: same currency both sides, does not
  depreciate, enters the P&L. Token spend is ~1.3-2.2% of developer
  labour cost; the money is in review and maintenance debt
  (interest empirically 23-33% of human hours per year).

Rules: a measurement without a recorded **equal-compute baseline**
(control arm at the same compute budget) is invalid and its rates
are not claimed -- library-learning gains have vanished or reversed
under equal-compute control. Reuse of assets that survived **0
model/API generations** is pending verification and excluded from
the numerator. The **retirement rate** is reported alongside, so
the ruler cannot reward hoarding: an asset is retired when
maintenance interest plus recycling cost exceed expected
review-free savings over its remaining life
(`measure/retirement.py`).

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

## First skill-recycling test (2026-12-18): negative result

Pre-registered test: 3 skills x in-boundary/out-of-boundary x 5 arms
(A bare model, A-eq equal-compute, B1 raw dump, B2 progressive
disclosure, C contract-processed asset) = 30 runs, blind-scored,
criteria frozen before running.

**Contract processing (C) did not beat progressive disclosure (B2).**
In-boundary quality C 0.917 < B2 1.000; review burden C 2.33 >
B2 1.67. Pre-registered falsification line 1 triggered: extraction
processing is currently decoration. Decision: pause the processing
line, ship skills in B2 progressive-disclosure form.

What survived: the skill increment is real under equal compute
(C 0.917 vs A-eq 0.667; B1/B2 in-boundary 1.000 vs A 0.750), and
the raw-dump penalty is real out-of-boundary (the only negative
transfer event, 1/3, came from B1). Review-free reuse did not hold
in this sample: C's quality avoided-cost vs A-eq is +0.250 but its
human-hour avoided-cost is negative, so pricing shifts to
validation / progressive disclosure, not review-free savings.
Contract completeness did not predict negative transfer here.

Honest limits: n=1 per cell, exploratory, no confidence intervals;
tokens estimated by characters, review burden scored 1-5 instead of
timed; text scenario tasks with ceiling effects. No recycling-rate
percentage is claimed from this test.
