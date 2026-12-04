# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Extension points (``typing.Protocol``), discovered by :mod:`jura_bot.registry`.

Phase 1a defines the privacy extension point, phase 1b OCR and embeddings, phase 1c
the chat model (the OpenRouter provider follows in phase 3).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from jura_bot.privacy.types import PseudonymizedText


@runtime_checkable
class RecognizerPack(Protocol):
    """Additional PII recognizers and allow-list rules for a jurisdiction or domain.

    Registered under the entry-point group ``jura_bot.recognizers``. A pack can only
    *add* detections or keep legal terms (courts, statutes) readable; it can never
    switch pseudonymization off.
    """

    name: str
    languages: tuple[str, ...]

    def recognizers(self, language: str) -> Sequence[Any]:
        """Presidio ``EntityRecognizer`` instances for ``language``."""
        ...

    def entity_tokens(self) -> dict[str, str]:
        """Map from the pack's entity types to token prefixes, e.g. ``DE_TAX_ID -> TAX_ID``."""
        ...

    def is_allowed(self, entity_type: str, text: str, start: int, end: int) -> bool:
        """``True`` if the span ``text[start:end]`` is a legal term that must stay readable."""
        ...


@runtime_checkable
class OcrEngine(Protocol):
    """Recognises text on PDF pages that have no text layer."""

    def available(self) -> bool:
        """``False`` if the engine is not installed; ingestion then reports empty pages."""
        ...

    def pdf_pages(self, data: bytes, indices: Sequence[int]) -> dict[int, str]:
        """Text for each 0-based page index (empty string if a page cannot be read)."""
        ...


@runtime_checkable
class Embedder(Protocol):
    """Embeds pseudonymized text only (ADR-0004). ``model_id`` is stored per collection."""

    model_id: str

    def embed(self, texts: Sequence[PseudonymizedText]) -> list[list[float]]: ...


@runtime_checkable
class ChatModel(Protocol):
    """A chat model with structured output. Always used behind ``GuardedChatModel``."""

    model_id: str

    def structured(
        self, schema: type[Any], system: PseudonymizedText, user: PseudonymizedText
    ) -> tuple[Any, Any]:
        """Return ``(parsed schema instance, Usage)``."""
        ...
