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

Batch size 32 (`JURA_EMBEDDING_BATCH_SIZE`); cosine distance in Chroma; a passage counts as relevant without the reranker at a distance of at most 0.65 (`JURA_DENSE_MAX_DISTANCE`; checked in PR 1d, see below).

## Evaluation

Measured as part of the hybrid retrieval (BM25 + bge-m3, RRF k = 60, no reranker) on `legal_qa_v1` (11 questions with a gold passage, 3 outside the corpus), run 2026-12-05, digest `790764642607`. Full results: [evaluation report](../../project/evaluation.md).

| Metric | Value | Threshold | Eval report |
|---|---|---|---|
| hit@1 / hit@3 / hit@5 / hit@10 | 0.909 / 0.909 / 1.0 / 1.0 | hit@5 ≥ 0.80 | 2026-12-05 |
| recall@5 | 1.0 | reported | 2026-12-05 |
| MRR (German / English) | 0.927 (1.0 / 0.840) | ≥ 0.60 | 2026-12-05 |
| Gold passage still offered after the distance threshold | 1.0 | ≥ 0.80 | 2026-12-05 |
| Cosine distance of the gold passage (min / median / max) | 0.279 / 0.313 / 0.529 | — | 2026-12-05 |
| Closest passage for an out-of-corpus question (min / median / max) | 0.522 / 0.573 / 0.576 | — | 2026-12-05 |
| Out-of-corpus questions for which passages were still offered | 1.0 (3 of 3) | reported | 2026-12-05 |

**Distance calibration.** The ranges overlap (gold up to 0.529, unrelated from 0.522), so no value of `JURA_DENSE_MAX_DISTANCE` separates relevant from unrelated passages on this dataset. The default of 0.65 is kept so that relevant passages are not lost; refusing a question outside the corpus is left to the model and the citation check (risk R19). The reranker, which gives a better-separated score, is evaluated in phase 2 (#17).

## Known limitations and risks

- Tokens such as `[PERSON_1]` carry no meaning for the model; retrieval relies on the legal content around them (BM25 complements it).
- Multilingual; on the small baseline English questions rank the gold passage lower than German ones (MRR 0.840 vs 1.0).
- Cosine distance does not separate relevant from unrelated passages reliably (see the calibration above).

## Data protection

Runs locally or on the VM; receives pseudonymized text only (`PrivacyViolationError` otherwise).

## Resource requirements

About 1.2 GB on disk; about 2 GB RAM; embedding is fast compared with generation.

## Change history

| Date | Release | Change | Eval report |
|---|---|---|---|
| 2026-12-04 | Unreleased | First card | pending (PR 1d) |
| 2026-12-05 | Unreleased | Retrieval baseline and distance calibration | [2026-12-05](../../project/evaluation.md) |
