# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Keyword index (BM25) over a user's pseudonymized chunks, for hybrid retrieval (ADR-0007).

Built in memory from the vector store's stored chunks; nothing is written to disk.
Tokens such as ``[PERSON_1]`` and norms such as ``§ 823`` stay single terms, so a
question that mentions a party or a norm finds the matching chunks.
"""

from __future__ import annotations

from collections.abc import Iterable

import regex
from rank_bm25 import BM25Okapi

from jura_bot.indexing.vectorstore import StoredChunk
from jura_bot.privacy.types import PrivacyViolationError, PseudonymizedText

_TERM = regex.compile(r"\[[A-Z][A-Z0-9_]*_\d+\]|§+\s*\d+[a-z]?|[\p{L}\p{N}]+", regex.VERSION1)


def tokenize(text: str) -> list[str]:
    return [" ".join(t.split()).casefold() for t in _TERM.findall(text)]


class Bm25Index:
    def __init__(self, chunks: Iterable[StoredChunk]) -> None:
        items = list(chunks)
        self._ids = [c.chunk_id for c in items]
        corpus = [tokenize(c.text) for c in items]
        self._bm25 = BM25Okapi(corpus) if any(corpus) else None

    def __len__(self) -> int:
        return len(self._ids)

    def search(self, query: PseudonymizedText, k: int) -> list[tuple[str, float]]:
        if not isinstance(query, PseudonymizedText):
            raise PrivacyViolationError("queries must be pseudonymized")
        terms = tokenize(query.text)
        if self._bm25 is None or not terms:
            return []
        scores = self._bm25.get_scores(terms)
        ranked = sorted(zip(self._ids, scores, strict=True), key=lambda x: -x[1])
        return [(chunk_id, float(score)) for chunk_id, score in ranked[:k] if score > 0]
