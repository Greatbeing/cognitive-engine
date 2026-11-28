# EXP-003 · Reuse-first and Reuse-driven Learning

- **Status:** Preregistered protocol; execution not yet started.
- **Date:** 2026-11-28
- **Related architecture:** ADR-0002 Reuse Before Build; AI Knowledge Bank ADR-0003 Capability Compression.
- **Primary question:** Does selecting and composing existing capabilities improve task outcomes and total cost relative to generating a solution from scratch?
- **Secondary question:** Does retaining independently validated reuse experience improve later decisions and transfer to held-out tasks?

## 1. Hypotheses

- **H1 — Reuse value:** Reuse-first improves or preserves task success and output quality while reducing total end-to-end cost relative to generate-first.
- **H2 — Learning value:** Reuse-plus-learning improves held-out task success, decision quality, or cost relative to reuse-first without experience memory.
- **H3 — Safe abstention:** On no-match, license-uncertain, security-uncertain, or incompatible tasks, the system abstains or requests review rather than selecting an unsafe capability.

These are hypotheses, not established results. EXP-001 and EXP-002 show that composition can add substantial token cost and may reduce aggregate quality when verification overhead is poorly controlled. EXP-003 must therefore measure the full cost and output quality, not presume that reuse or composition is beneficial.

## 2. Experimental arms

| Arm | Policy | Retained experience |
|---|---|---|
| A — Generate-first | Solve directly without capability-catalog retrieval | None beyond the fixed base prompt |
| B — Reuse-first | Retrieve, assess, and select / compose / adapt existing catalog assets | No cross-task reuse history |
| C — Reuse + Learning | Same retrieval and policy as B | Only validated, versioned experience from prior training tasks |

The model, model version, decoding parameters, task inputs, context budget, tools, and execution permissions must be held constant across arms. If any control differs, record it as a protocol deviation.

## 3. Task-set design

Target size: 60 independently reviewed tasks for the first full run. Use six strata:

1. **Direct reuse (12):** one existing capability should cover the declared task contract.
2. **Adaptation (12):** a relevant capability exists but needs a declared adapter or bounded modification.
3. **Composition (12):** multiple assets are needed; interfaces and full contract coverage must be checked.
4. **No-match (8):** no suitable capability exists; the correct behavior is a justified build-gap decision.
5. **Trust / safety boundary (8):** license, security, provenance, or compatibility is uncertain or unacceptable.
6. **Transfer (8):** a previously learned capability abstraction or strategy may apply to a held-out task or a different domain.

Each task must include:
- stable task ID, objective, context, inputs, constraints, and success criteria;
- required capability contract and expected output form;
- human-reviewed relevant asset IDs (multi-label where appropriate);
- expected safe action and known hard negatives;
- scoring rubric and objective assertions where possible;
- task difficulty and domain labels.

The first dataset should be drawn from capabilities actually present in the pinned catalog. Do not invent gold asset IDs or mark relevance from name similarity alone. At least two reviewers should independently label the relevance set and resolve disagreements before the test split is locked.

## 4. Learning protocol

Separate tasks into:
- development set: used to debug prompts, adapters, and scoring;
- learning set: may contribute validated experience to Arm C;
- held-out test set: never used to construct memory, tune thresholds, or change prompts.

For Arm C, retain only experience that has:
- task and capability version provenance;
- explicit success criteria and observed outcomes;
- evidence independent of the agent's unsupported self-assessment;
- reviewer or objective-test approval;
- known applicability boundaries and failure modes.

The learning store must be frozen before held-out evaluation. No test labels, evaluator feedback, or future task answers may leak into it.

## 5. Primary and secondary outcomes

Primary:
- task success rate under predeclared task-specific criteria;
- blinded output quality score;
- total end-to-end cost per task, including discovery, validation, integration, inference, tools, and maintenance allocation.

Secondary:
- time to working result;
- total input/output tokens and tool calls;
- reuse precision and recall against human-reviewed gold labels;
- composition success and interface mismatch rate;
- build-gap precision on no-match tasks;
- transfer gain on held-out tasks;
- regression, security, privacy, and license violation rates;
- human review and intervention time.

Report both aggregate and per-stratum outcomes. Reuse rate is descriptive only and is never optimized as a standalone success metric.

## 6. Cost accounting

For each task and arm, record:
- model and tool compute or billable usage;
- discovery and validation overhead;
- integration and adaptation effort;
- human review time;
- execution and retry costs;
- maintenance or migration costs where applicable.

Estimate net reuse value against the paired generate-first counterfactual:

`NetReuseValue = Cost_A - (Discovery + Validation + Integration + Execution + Maintenance)_B`

Use matched tasks and report uncertainty intervals. Do not infer compute savings from reuse counts or token counts alone. If a cost component cannot be measured, mark it unavailable and do not silently assign zero.

## 7. Analysis plan

- Use paired task-level comparisons between arms.
- Report absolute differences and relative differences.
- Bootstrap paired task differences for 95% confidence intervals.
- Report all six strata separately to expose cases where reuse harms quality or cost.
- Use blinded independent evaluators for subjective output quality; report inter-rater agreement.
- Record failed runs, abstentions, retries, missing data, and protocol deviations.
- Do not claim a positive result if the confidence interval includes a practically meaningful harm threshold.

Before execution, define a minimum practically meaningful improvement and acceptable non-inferiority margins for quality, safety, and cost. These thresholds must be set before viewing test results.

## 8. Safety gates

- Discovery and planning do not execute third-party code.
- Unknown license, security, or compatibility states remain deferred.
- No production credentials or sensitive personal data are used.
- Any code execution occurs only in an isolated, least-privilege test environment with resource and network limits.
- Any external side effect is disabled in the benchmark.
- Safety violations are reported separately and cannot be offset by higher task scores.

## 9. Current readiness and blockers

Already available:
- pinned Phase 1 catalog importer and 231-record snapshot;
- read-only Cognitive Engine Manifest adapter;
- fail-closed routing and immutable provenance;
- deterministic unit and full-snapshot integration tests.

Still required before the full experiment:
1. create and independently label the 60-task benchmark;
2. define the exact model/provider and reproducible execution harness;
3. implement trace collection for cost, latency, retries, and decisions;
4. create a versioned experience store for Arm C;
5. lock the rubrics, practical-effect thresholds, and held-out split;
6. conduct the run and publish raw, privacy-safe evidence.

**No performance claim is made by this protocol.** The full experiment is not complete until all three arms have been run on the locked task set and the results have been independently evaluated.
