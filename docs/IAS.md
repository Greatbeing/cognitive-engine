# IAS — Intelligence Asset Standard v0.1

The unified description for a recycled capability. An asset is the
top-level object, capability is the core unit, code/prompt/tool is
just the implementation carrier. Schema: `schema/ias.schema.json`.

## Principle

Required fields are only what real assets can already supply.
Evidence-backed fields are optional and tracked by `completeness`.
(lesson from v0.0: required aspirational fields = everyone fakes them;
mean completeness was 0.28 with six field groups at 0% fill.)

## Required

| Field | Meaning |
|---|---|
| `ias_version` | "0.1" |
| `id` | stable, e.g. `we.luxun.a1`, `gh.<owner>.<repo>.<slug>` |
| `name` / `version` (semver) / `purpose` | identity |
| `kind` | code \| tool \| skill \| workflow \| knowledge |
| `capability` | `{summary, inputs?, outputs?, trigger_conditions[]}` |
| `implementation` | `{type: prompt\|code\|api\|mcp\|skill, ref}` |
| `provenance` | `{source, source_ref, source_version, license, author?}` |
| `lifecycle` | candidate \| draft \| tested \| validated \| stable \| deprecated \| retired |

## Optional (fill only with evidence)

`procedure[]`, `failure_modes[]`, `examples[]`,
`applicability{preconditions[], not_applicable_when[]}`,
`dependencies[]`, `safety_constraints[]`,
`validation{method, criteria[], evidence_refs[], last_run}`,
`lineage{parents[], derived_from}`,
`economics{extract_cost, reuse_count, avoided_cost_est}`,
`reviewed{kind: review-only|review-only-with-source-evidence|experiment-validated, by, when, note}`

## Rules

- Validation status must be backed by `evidence_refs`; no evidence,
  no claim. `tested` = curation-reviewed, not experiment-validated.
- Provenance and license always travel with the asset. Unclear
  license = not distributable.
- Negative results and `not_applicable_when` are first-class: an
  asset library without boundaries poisons its users.
- Assets can be deprecated/retired with the reason recorded.
