# 0003 – Mandatory pseudonymization in all modes

## Status

Accepted

## Date

2026-12-02

## Context

Users process legal documents that contain personal data. In the cloud, prompts leave the VM for OpenRouter. Locally, data still ends up in a vector store, in logs and possibly in backups. A configurable privacy switch would invite misconfiguration and make the guarantees impossible to test.

## Decision

Pseudonymization is mandatory in **both** local and cloud mode and cannot be turned off. No original personal data is stored in the vector store, sent to any LLM or written to logs. It is enforced in three ways: by type (`PseudonymizedText`), by the `PseudonymizationGuard` that wraps every chat model, and by privacy tests that block a release.

## Consequences

- One code path for both modes and one set of guarantees to test.
- NER recall is never perfect, so a residual risk remains. It is mitigated by the guard re-scan and by the golden-corpus and property-based tests.
- Answer quality may drop slightly, because the LLM sees tokens instead of names.
- Extra runtime cost for Presidio and the spaCy models.

## Alternatives considered

- Pseudonymize in cloud mode only – local data would still leak into stores and logs, and there would be two code paths.
- A configuration flag – weakens the guarantees and the DPIA argument.

## Links

- [Initial design](../../design/0001-initial-design.md)
- [ADR-0004](0004-pseudonymize-before-embedding-and-llm.md)
