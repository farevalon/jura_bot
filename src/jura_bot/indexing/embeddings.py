# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Embeddings through Ollama (``bge-m3`` by default), locally and on the cloud VM (ADR-0005)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from jura_bot.privacy.types import PrivacyViolationError, PseudonymizedText


def require_pseudonymized(texts: Sequence[object]) -> list[str]:
    if not all(isinstance(t, PseudonymizedText) for t in texts):
        raise PrivacyViolationError("embeddings accept pseudonymized text only")
    return [t.text for t in texts]  # type: ignore[attr-defined]


class OllamaEmbedder:
    def __init__(self, base_url: str, model: str, *, batch_size: int = 32) -> None:
        self.model_id = f"ollama:{model}"
        self._base_url = base_url
        self._model = model
        self._batch_size = batch_size
        self._client: Any = None

    def __repr__(self) -> str:
        return f"OllamaEmbedder({self.model_id!r})"

    def embed(self, texts: Sequence[PseudonymizedText]) -> list[list[float]]:
        plain = require_pseudonymized(texts)
        if self._client is None:
            from langchain_ollama import OllamaEmbeddings

            self._client = OllamaEmbeddings(model=self._model, base_url=self._base_url)
        vectors: list[list[float]] = []
        for start in range(0, len(plain), self._batch_size):
            vectors.extend(self._client.embed_documents(plain[start : start + self._batch_size]))
        return vectors
