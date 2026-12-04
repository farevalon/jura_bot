# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""One embedded Chroma store per user (ADR-0006), in ``users/<user_id>/chroma/``.

* **Embedded only:** ``chromadb.PersistentClient``, no server and no network port (#19).
* **No telemetry:** Chroma's anonymous usage telemetry is switched off.
* **Pseudonymized only:** chunks are :class:`PseudonymizedText`, embedded by an
  :class:`~jura_bot.interfaces.Embedder` that refuses anything else.
* **Model pinning:** the embedding model id is stored on the collection. Vectors of two
  models are never mixed; a different model raises :class:`ReindexRequiredError` until
  :meth:`VectorStore.rebuild` has re-embedded every chunk.
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings

from jura_bot.indexing.chunking import Chunk
from jura_bot.interfaces import Embedder
from jura_bot.privacy.types import PrivacyViolationError, PseudonymizedText
from jura_bot.storage.paths import UserPaths

COLLECTION = "chunks"
SCHEMA = 1
_PAGE = 500


class ReindexRequiredError(RuntimeError):
    """The collection was built with another embedding model; run ``jura-bot reindex``."""


@dataclass(frozen=True)
class StoredChunk:
    chunk_id: str
    document_id: str
    page: int
    index: int
    text: str = field(repr=False)  # pseudonymized at ingestion


@dataclass(frozen=True)
class Hit:
    chunk_id: str
    document_id: str
    page: int
    distance: float


def chroma_settings() -> ChromaSettings:
    return ChromaSettings(anonymized_telemetry=False, allow_reset=False, is_persistent=True)


class VectorStore:
    def __init__(self, paths: UserPaths, embedder: Embedder) -> None:
        self._client = chromadb.PersistentClient(
            path=str(paths.chroma_dir), settings=chroma_settings()
        )
        self._embedder = embedder
        self._collection = self._open(create=True)

    def __repr__(self) -> str:
        return f"VectorStore(model={self._embedder.model_id!r})"

    # ---- state
    @property
    def stored_model(self) -> str | None:
        metadata = self._collection.metadata or {}
        model = metadata.get("embedding_model")
        return str(model) if model else None

    @property
    def needs_reindex(self) -> bool:
        return self.count() > 0 and self.stored_model != self._embedder.model_id

    def count(self) -> int:
        return int(self._collection.count())

    # ---- writes
    def add(self, chunks: Sequence[Chunk]) -> None:
        self._check_model()
        if not chunks:
            return
        vectors = self._embedder.embed([c.text for c in chunks])
        self._collection.add(
            ids=[c.chunk_id for c in chunks],
            embeddings=vectors,
            documents=[c.text.text for c in chunks],
            metadatas=[
                {"document_id": c.document_id, "page": c.page, "index": c.index} for c in chunks
            ],
        )

    def delete_document(self, document_id: str) -> None:
        self._collection.delete(where={"document_id": document_id})

    def rebuild(self, chunks: Sequence[Chunk]) -> None:
        """Replace the whole collection, embedding ``chunks`` with the current model."""
        self._client.delete_collection(COLLECTION)
        self._collection = self._open(create=True)
        for start in range(0, len(chunks), _PAGE):
            self.add(chunks[start : start + _PAGE])

    # ---- reads
    def search(self, query: PseudonymizedText, k: int) -> list[Hit]:
        return self.search_vector(self.embed_query(query), k)

    def embed_query(self, query: PseudonymizedText) -> list[float]:
        if not isinstance(query, PseudonymizedText):
            raise PrivacyViolationError("queries must be pseudonymized")
        self._check_model()
        return self._embedder.embed([query])[0]

    def distances(self, vector: Sequence[float], chunk_ids: Sequence[str]) -> dict[str, float]:
        """Cosine distance between ``vector`` and the stored chunks (for keyword-only hits)."""
        if not chunk_ids:
            return {}
        batch: Any = self._collection.get(ids=list(chunk_ids), include=["embeddings"])
        norm_q = math.sqrt(sum(x * x for x in vector)) or 1.0
        result: dict[str, float] = {}
        for chunk_id, embedding in zip(batch["ids"], batch["embeddings"], strict=True):
            values = [float(x) for x in embedding]
            norm_e = math.sqrt(sum(x * x for x in values)) or 1.0
            cosine = sum(a * b for a, b in zip(vector, values, strict=True)) / (norm_q * norm_e)
            result[chunk_id] = 1.0 - cosine
        return result

    def get(self, chunk_ids: Sequence[str]) -> list[StoredChunk]:
        """Stored chunks in the order of ``chunk_ids`` (unknown ids are skipped)."""
        if not chunk_ids:
            return []
        batch: Any = self._collection.get(ids=list(chunk_ids), include=["documents", "metadatas"])
        found = {
            chunk_id: StoredChunk(
                chunk_id, str(meta["document_id"]), int(meta["page"]), int(meta["index"]), text
            )
            for chunk_id, text, meta in zip(
                batch["ids"], batch["documents"], batch["metadatas"], strict=True
            )
        }
        return [found[c] for c in chunk_ids if c in found]

    def search_vector(self, vector: Sequence[float], k: int) -> list[Hit]:
        self._check_model()
        if self.count() == 0:
            return []
        result: Any = self._collection.query(
            query_embeddings=[vector],
            n_results=min(k, self.count()),
            include=["metadatas", "distances"],
        )
        return [
            Hit(chunk_id, str(meta["document_id"]), int(meta["page"]), float(distance))
            for chunk_id, meta, distance in zip(
                result["ids"][0], result["metadatas"][0], result["distances"][0], strict=True
            )
        ]

    def stored_chunks(self) -> Iterator[StoredChunk]:
        offset = 0
        while True:
            batch: Any = self._collection.get(
                include=["documents", "metadatas"], limit=_PAGE, offset=offset
            )
            if not batch["ids"]:
                return
            for chunk_id, text, meta in zip(
                batch["ids"], batch["documents"], batch["metadatas"], strict=True
            ):
                yield StoredChunk(
                    chunk_id, str(meta["document_id"]), int(meta["page"]), int(meta["index"]), text
                )
            offset += len(batch["ids"])

    # ---- helpers
    def _open(self, *, create: bool) -> Any:
        metadata = {"embedding_model": self._embedder.model_id, "schema": SCHEMA}
        if create:
            return self._client.get_or_create_collection(
                COLLECTION,
                metadata=metadata,
                configuration={"hnsw": {"space": "cosine"}},
                embedding_function=None,
            )
        return self._client.get_collection(COLLECTION, embedding_function=None)

    def _check_model(self) -> None:
        if self.needs_reindex:
            raise ReindexRequiredError(
                "the index was built with another embedding model; run `jura-bot reindex`"
            )
