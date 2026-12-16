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
