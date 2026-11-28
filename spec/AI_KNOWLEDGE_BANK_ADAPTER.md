# AI Knowledge Bank Catalog Adapter

## Purpose

The Cognitive Engine can consume an exported, deterministic AI Knowledge Bank
catalog snapshot through `cognitive_engine.catalog_adapter`. This is a read-only
integration boundary; it does not call GitHub, execute imported code, or mutate
the catalog.

## Data flow

1. Run the AI Knowledge Bank Phase 1 importer and export its JSON envelope.
2. Load the envelope's `records` array with `load_catalog_records(path)`.
3. Convert Manifest records to explicit Reuse Policy candidates.
4. Supply independent license, security, and compatibility decisions keyed by
   capability ID. Missing decisions remain blocked.
5. Call `route_with_catalog(...)` to obtain a RoutingDecision with immutable
   source provenance attached to selected plan steps.

## Trust mapping

- Manifest `maturity` supplies the policy lifecycle state.
- Manifest `verification.status` supplies verification status.
- Manifest license metadata is provenance, not proof of compatibility with a
  consuming project. A reviewer/policy decision must explicitly approve it.
- Security and task-interface compatibility are independent decisions.
- Unknown, missing, or malformed provenance fails closed.
- The adapter always returns `execution_authorized: false`.

## Initial fit heuristic

The first adapter uses deterministic token coverage over task-required
capabilities (or objective terms) and Manifest name, description, summary,
tags, use cases, and interface names. It is an explainable baseline, not a
semantic relevance model. Replace or augment it only behind a measured
retrieval/evaluation interface; preserve its score provenance.

## Non-goals

- No live GitHub API calls.
- No source-code execution, dependency installation, or sandbox runtime.
- No automatic license/security approval.
- No production catalog writes.
