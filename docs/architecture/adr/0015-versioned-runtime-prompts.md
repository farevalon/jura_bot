# 0015 – Versioned runtime prompts

## Status

Accepted

## Date

2026-12-02

## Context

Assessments must be reproducible and explainable later, for AI Act record-keeping and traceability. Changing a prompt's wording changes behaviour as much as changing code does.

## Decision

- Runtime prompts are plain-text files in `src/jura_bot/prompts/`, shipped as package data. Each has a front-matter header: id, SemVer version, date, authors, models tested, eval report and a changelog line.
- Every answer, usage-ledger row and audit entry stores the prompt id, version and SHA-256, plus the model id.
- A PR that touches `prompts/` must:
  - bump the version (CI compares the hash with the version);
  - attach an eval run, including the prompt-injection suite;
  - get a CODEOWNERS review.
- Prompts cannot be edited in production; a deployment can only select a released version.
- Institutions add their own prompts through an override directory with its own id namespace.
- `docs/ai/prompt_registry.md` is generated from the headers.

## Consequences

- Every assessment can be traced to the exact prompt text.
- The eval gates catch regressions before merge.
- Editing a prompt takes a little more process.

## Alternatives considered

- Prompts editable in the UI – changes would be untraceable and unreviewed.
- Prompts as Python string constants – no version metadata, harder to review.

## Links

- [Initial design](../../design/0001-initial-design.md)
