# Roadmap — Compute Recycling · 算力回收

Hypothesis-driven. Each stage has acceptance criteria; a stage that
fails its criteria changes the plan, not the criteria.

**Current focus (2026-12-17):** the active product line is **verified code inheritance for
Coding Agents — “verify before you inherit”** (`cr code-build → cr code-bench → cr mcp`).
The 196 writing atoms are a frozen legacy audit corpus: kept valid and documented as
negative results, not expanded or promoted as the main identity.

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

## Stage 2 — Code-asset extractor, sandbox and first meter ✅ (2026-12-17)

- **Merged #4:** `repo_scan` (AST candidates), `code_pipeline` (`cr code-build`),
  sandbox validation with self-healing fixtures and sha256 manifests, status taxonomy.
- **Merged #5:** `cr code-bench` — A1 (interface only) / A2 (interface + original tests)
  rebuild vs C (recycled reuse) with bounded repair rounds and full cost accounting.
- **Real evidence:** three public repos (geointel / stockintel / modellens-repo) →
  33 candidates → 31 tested / 2 retired; 371 tests, 7,377 lines, 0 tokens, ~31 s.
  See [POC_RESULTS.md](POC_RESULTS.md).
- **Superseded:** the old writing-engines A/B/C run is no longer the active gate (the audit
  era already found no measurable gain for writing atoms). `docs/RECYCLING-RATE.md` is
  now v0.2 (Δ, expected cost per success, F/N\* not claimed until measured).
- **Still missing:** a full multi-asset, multi-trial A1/A2/C run and measured fixed cost F
  → no general recycling rate or N\* is claimed yet.

## Stage 3 — Cross-agent inheritance (in progress, the current 30–90 day gate)

- [x] **MCP stdio server in this repo** (`cr mcp`): `recycle_search`, `recycle_get`,
  `recycle_verify`, `recycle_stats`; tested-only default; original oracle decides.
- [x] Reproducible smoke evidence inside the repo (`POC_RESULTS.md`, site snapshot refresh,
  raw historical experiment records in `site/data/experiments/`).
- [ ] **External proof:** ≥1 non-owned public repository + ≥1 real external Coding Agent
  user completes `code-build → MCP search → get → verify → reuse` and reports the result.
- [ ] Skill export/import; asset lineage and version derivation.
- [ ] Broader environment support (third-party dependency locks, non-Python) — **deferred**
  until external usage is proven.

**Acceptance:** an external agent can query and use assets, and a second (non-owned)
repository's recycling report is published including failures and negative transfer.

### Stage gates

- **30 days:** if <2 external users actually run the workflow, or net benefit vs rebuild
  cannot be shown → stop product expansion; keep the sandbox/benchmark as a public
  verification tool and publish what failed.
- **90 days:** ≥3 external users/repositories using it, reproducible positive value and
  controlled negative transfer → only then expand beyond the single wedge. If platform
  agents make this native and free → publish the protocol/benchmark or archive honestly.

### Explicitly NOT doing now

No more renames/rebrands/new repositories; no further writing-atom curation; no multi-language,
marketplace, hosted SaaS, enterprise edition, or standards alliance before external proof.
