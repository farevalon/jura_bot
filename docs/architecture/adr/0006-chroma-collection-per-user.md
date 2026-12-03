# 0006 – One Chroma collection per user

## Status

Accepted

## Date

2026-12-02

## Context

Cloud mode serves several users whose documents must never be visible to each other. Filtering a shared collection by metadata depends on every single query applying the right filter.

## Decision

Use langchain-chroma with **one collection per user**, stored under `DATA_DIR/users/<user_id>/chroma/`. Only `storage/paths.py` resolves paths. The vector store accepts only `PseudonymizedText`.

## Consequences

- Isolation holds by construction, and IDOR tests check it.
- Deleting a user's data means removing their collection and directory.
- More collections to manage, and no search across users (not required).
- Institutions can plug in other vector stores through the `jura_bot.vectorstores` entry point.

## Alternatives considered

- A shared collection with a metadata filter – one missing filter leaks data.
- A server-based vector database (for example pgvector or Qdrant) – more to operate, especially on laptops.

## Links

- [Initial design](../../design/0001-initial-design.md)
- [Data model](../data_model.md)
