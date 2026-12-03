# 0001 – Record architecture decisions

## Status

Accepted

## Date

2026-12-02

## Context

jura_bot is an open-source project meant to be reused and extended by other institutions, and it processes legal documents containing personal data under the EU AI Act and GDPR. Decisions must be traceable for contributors, auditors and the AI Act technical documentation.

## Decision

Record significant architecture decisions as Markdown ADRs in the MADR format under `docs/architecture/adr/`, numbered sequentially and listed in the [index](README.md). ADRs are reviewed in the same PR as the code. Accepted ADRs are not rewritten; a new ADR supersedes an old one. Once released, each ADR names the release it belongs to, and the CHANGELOG links back.

## Consequences

- Decisions and their rationale are versioned together with the code.
- The CI doc gate can require a new ADR when `privacy/`, `llm/`, `rag/` or `prompts/` change.
- Small overhead per decision.

## Alternatives considered

- Wiki pages – drift away from the code and are not reviewed in PRs.
- Only the initial design document – a frozen snapshot that cannot capture later decisions.

## Links

- [Initial design](../../design/0001-initial-design.md)
- [ADR template](template.md)
