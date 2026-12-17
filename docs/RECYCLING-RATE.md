# Recycling Rate 回收率 — definition draft

Compute Recycling's core metric. Draft v0.1, to be frozen after the first
measurement on a real repository.

## Definition

For a historical project (or asset collection) and a set of new tasks:

```text
recycling rate =
  (compute cost avoided by validated reuse)
  / (historical compute investment represented by the assets)
```

Avoided cost is measured, not asserted: three-condition comparison on
the same tasks, model and budget —

- **A baseline:** no historical assets, build from zero;
- **B raw reuse:** use the original project material as-is;
- **C recycled reuse:** use extracted, standardized, validated assets.

C must beat A on total cost at non-inferior quality, and beat B to
prove extraction/validation adds value beyond raw reuse.

## Full lifecycle cost (all counted)

Extraction, standardization, validation, retrieval, adaptation,
maintenance, failed reuse (negative transfer), and human review time.
Token counts alone are not cost.

## Reported together, never alone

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
