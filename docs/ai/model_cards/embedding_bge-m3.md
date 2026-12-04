---
status: draft
---

# Model card: BGE-M3 (embeddings)

**Release:** Unreleased (PR 1b/1c) · **Last reviewed:** 2026-12-04 · **Reviewer:** maintainer (pending)

## Identity

| Field | Value |
|---|---|
| Role in jura_bot | embeddings for dense retrieval, local and cloud (ADR-0005) |
| Model name and version | `bge-m3` (567 M parameters, F16) |
| Pinned reference | Ollama tag `bge-m3:latest`, digest `7907646426070047a77226ac3e684fbbe8410524f7b4a74d02837e43f2146bab` |
| Provider / origin | BAAI (Beijing Academy of Artificial Intelligence), distributed by Ollama |
| License | MIT (see [licensing](../../licensing.md)) |
| Upstream model card | <https://huggingface.co/BAAI/bge-m3> |
| Where it runs | the laptop (local mode) or the VM (cloud mode); never an external API |

## Intended use in jura_bot

Embeds pseudonymized chunks at ingestion and pseudonymized queries at assessment time (`indexing/embeddings.py`). The model id (`ollama:bge-m3`) is stored on each user's collection; another model blocks queries until `jura-bot reindex` (ADR-0021).

## Configuration

Batch size 32 (`JURA_EMBEDDING_BATCH_SIZE`); cosine distance in Chroma; a passage counts as relevant without the reranker at a distance of at most 0.65 (`JURA_DENSE_MAX_DISTANCE`, to be calibrated in PR 1d).

## Evaluation

| Metric | Value | Threshold | Eval report |
|---|---|---|---|
| recall@k, MRR on `legal_qa_v1` | pending | baseline | PR 1d |

## Known limitations and risks

- Tokens such as `[PERSON_1]` carry no meaning for the model; retrieval relies on the legal content around them (BM25 complements it).
- Multilingual, but quality on German legal language is not yet measured.

## Data protection

Runs locally or on the VM; receives pseudonymized text only (`PrivacyViolationError` otherwise).

## Resource requirements

About 1.2 GB on disk; about 2 GB RAM; embedding is fast compared with generation.

## Change history

| Date | Release | Change | Eval report |
|---|---|---|---|
| 2026-12-04 | Unreleased | First card | pending (PR 1d) |
