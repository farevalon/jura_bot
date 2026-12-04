# 0007 – Hybrid retrieval and code-verified citations

## Status

Accepted. Implemented in PR 1c ([ADR-0022](0022-assessment-pipeline-and-segment-wise-guard.md)); the reranker is on in the cloud and off locally by default, and the thresholds are calibrated in PR 1d.

## Date

2026-12-02

## Context

Legal answers must be traceable to exact sources. Dense retrieval on its own misses exact norm references such as "§ 823 BGB". LLMs invent quotes and page numbers, so the LLM cannot be trusted to check its own citations.

## Decision

- Retrieval runs per legal issue. **BM25 and dense search (`bge-m3`)** are combined with **reciprocal rank fusion (RRF)**. A local cross-encoder (`bge-reranker-v2-m3`) then reranks, and a relevance threshold applies.
- Sufficiency check: if no passage passes the threshold, the answer says the documents give insufficient basis and invents nothing.
- The answer uses structured output: `Assessment`, with `CitationRef{source_id, doc_name, page, quote}`.
- **Citations are verified in code.** Each quote must occur in the cited chunk (rapidfuzz, normalised fuzzy match ≥ 0.9), and the page must match. A failed citation is dropped and its claim is flagged **"unbelegt"** (not backed by a source). If the failures exceed a threshold, the answer is generated once more.

## Consequences

- Higher citation precision, and exact norms are found through BM25.
- More latency (reranking, verification, a possible retry) and one more local model.
- The thresholds need calibrating against the eval baseline (Open – see ROADMAP).
- The evals add citation precision and recall and the "unbelegt" rate.

## Alternatives considered

- Dense-only retrieval with MMR – weak on exact norms.
- The LLM as citation verifier – not deterministic, and can hallucinate too.

## Links

- [Initial design](../../design/0001-initial-design.md)
