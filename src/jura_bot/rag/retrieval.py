# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Hybrid retrieval (ADR-0007): BM25 and dense search, fused with reciprocal rank fusion.

The optional cross-encoder (``bge-reranker-v2-m3``, local) reorders the fused
candidates. A passage counts as relevant if the reranker score reaches
``rerank_min_score``, or, without the reranker, if its cosine distance to the query is
at most ``dense_max_distance``. Both thresholds are calibrated against the eval
baseline (PR 1d). All inputs are pseudonymized.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from jura_bot.indexing.bm25 import Bm25Index
from jura_bot.indexing.vectorstore import StoredChunk, VectorStore
from jura_bot.privacy.types import PrivacyViolationError, PseudonymizedText


def rrf(rankings: Sequence[Sequence[str]], k: int = 60) -> list[tuple[str, float]]:
    """Reciprocal rank fusion: score(d) = sum over rankings of 1 / (k + rank)."""
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda x: (-x[1], x[0]))


@dataclass(frozen=True)
class Candidate:
    chunk: StoredChunk
    fused: float
    distance: float


class Retriever:
    def __init__(
        self,
        store: VectorStore,
        bm25: Callable[[], Bm25Index],
        *,
        candidates: int,
        rrf_k: int,
    ) -> None:
        self._store = store
        self._bm25 = bm25
        self._candidates = candidates
        self._rrf_k = rrf_k

    def candidates(self, query: PseudonymizedText) -> list[Candidate]:
        """Fused candidates, best first, each with its dense distance to the query."""
        vector = self._store.embed_query(query)
        dense = self._store.search_vector(vector, self._candidates)
        sparse = self._bm25().search(query, self._candidates)
        fused = rrf([[h.chunk_id for h in dense], [c for c, _ in sparse]], self._rrf_k)
        fused = fused[: self._candidates]
        distance = {h.chunk_id: h.distance for h in dense}
        missing = [c for c, _ in fused if c not in distance]
        distance.update(self._store.distances(vector, missing))
        chunks = {c.chunk_id: c for c in self._store.get([c for c, _ in fused])}
        return [
            Candidate(chunks[c], score, distance.get(c, 2.0)) for c, score in fused if c in chunks
        ]


class CrossEncoderReranker:
    """Local cross-encoder from Hugging Face (no user data is sent).

    With ``local_files_only`` (always in local mode, ADR-0024) the model must already be in
    the Hugging Face cache (``HF_HOME``); it is never downloaded and the Hub is never asked
    for updates.
    """

    def __init__(self, model_name: str, *, local_files_only: bool = False) -> None:
        self.model_name = model_name
        self.local_files_only = local_files_only
        self._model: Any = None

    def __repr__(self) -> str:
        return f"CrossEncoderReranker({self.model_name!r})"

    def scores(
        self, query: PseudonymizedText, passages: Sequence[PseudonymizedText]
    ) -> list[float]:
        if not isinstance(query, PseudonymizedText) or not all(
            isinstance(p, PseudonymizedText) for p in passages
        ):
            raise PrivacyViolationError("the reranker accepts pseudonymized text only")
        if not passages:
            return []
        if self._model is None:
            from sentence_transformers import CrossEncoder

            self._model = CrossEncoder(self.model_name, local_files_only=self.local_files_only)
        raw = self._model.predict([(query.text, p.text) for p in passages])
        values = [float(v) for v in raw]
        if any(v < 0 or v > 1 for v in values):  # logits: map to 0..1
            values = [1 / (1 + math.exp(-v)) for v in values]
        return values
