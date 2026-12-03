# 0004 – Pseudonymize before embedding and before the LLM

## Status

Accepted

## Date

2026-12-02

## Context

Personal data can leak through embeddings, the vector store, the LLM provider, or a prompt injection that makes the model print its context. Users still need to see real names in the answers, so re-identification is required.

## Decision

Text is pseudonymized **before** chunking, embedding and any LLM call. Each user gets consistent tokens (for example `[PERSON_3]`). Inquiries are pseudonymized with the same user vault, so names in a question match the tokens in the documents. The LLM only ever sees tokens. **Re-identification happens only after the LLM, in the user's session**, and only replaces tokens that are in that user's vault.

## Consequences

- A successful prompt injection cannot exfiltrate originals, because the model never had them.
- The vector store and the embedding service only hold pseudonymized text.
- Search on names works through consistent tokens, not through the names themselves.
- Re-identification must be strict: only expected tokens, and only from the current user's vault.

## Alternatives considered

- Pseudonymize only the LLM prompt – originals would remain in the vectors.
- Irreversible anonymization – users could not read the answers in context.

## Links

- [Initial design](../../design/0001-initial-design.md)
- [ADR-0003](0003-mandatory-pseudonymization-in-all-modes.md)
- [ADR-0009](0009-envelope-encryption-for-vault.md)
