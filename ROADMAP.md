# Roadmap — Compute Recycling · 算力回收

Hypothesis-driven. Each stage has acceptance criteria; a stage that
fails its criteria changes the plan, not the criteria.

## Stage 0 — Stop the drift, rename ✅ (2026-12-17)

- Package `cognitive_engine` → `compute_recycling`, `CE_*` → `CR_*`
- Re-extract writing-engines (182 → 192 atoms), source version recorded
- README/ROADMAP rewritten; cognitive-engine era docs archived
- Acceptance: lint + check-docs + 18 tests green, including with the
  sibling source repo present (no more false-green CI)

## Stage 1 — Framework skeleton ✅ (2026-12-17)

- Four-engine layout: `extract/ validate/ registry/ measure/`
- Single `cr` CLI (replaces cog.py / cog_curate.py / cog_diff.py)
- IAS v0.1 schema; all 196 assets migrated and validating
- Writing-specific pieces extracted to `domains/writing.py`
- `pyproject.toml`, pip-installable
- Acceptance: `cr list/validate` work; migration lint-equivalent

## Stage 2 — Extractor + first recycling measurement

- `repo_scan`: any GitHub repo → candidate capability list
  (rules + LLM assist, human confirmation, license collection)
- A/B/C three-condition run on writing-engines (from zero / raw
  material / IAS assets), pre-registered verdict rules
- First recycling-rate number with negative-transfer rate and full
  lifecycle cost, published in POC_RESULTS.md including failures
- Acceptance: recycling rate reproducible; if C does not beat B,
  say so and rethink

## Stage 3 — Cross-agent inheritance

- MCP server exposing asset retrieval; Skill export/import
- Second real repository recycled (not our own — proves generality
  and the license workflow)
- Asset lineage and version derivation
- Acceptance: an external agent can query and use assets; second
  repo's recycling report published
