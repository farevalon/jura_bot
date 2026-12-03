# 0005 – Ollama embeddings on the VM, same model in both modes

## Status

Accepted

## Date

2026-12-02

## Context

Both modes need embeddings. In the cloud, a hosted embedding API would add another processor of (pseudonymized) personal data. Using a different model in each mode would make the indexes and the evaluations incomparable.

## Decision

Embeddings are computed with Ollama using **`bge-m3`** in **both** modes: on the laptop locally, and in an Ollama container on the VM's internal network in the cloud. The embedding model id is stored with each Chroma collection, and a mismatch blocks queries until the collection is re-indexed.

## Consequences

- No external processor for embeddings; the data stays on the VM.
- Retrieval behaves the same locally and in the cloud, so eval results carry over.
- The VM needs enough CPU, RAM or GPU for the embeddings. Sizing: Open – see ROADMAP.
- Changing the model requires the re-index command.

## Alternatives considered

- Hosted embeddings through OpenRouter or another API – an extra data processor.
- A different model per mode – inconsistent quality and evaluation.

## Links

- [Initial design](../../design/0001-initial-design.md)
