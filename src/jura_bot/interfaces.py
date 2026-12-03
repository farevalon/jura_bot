# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Extension points (``typing.Protocol``), discovered by :mod:`jura_bot.registry`.

Phase 1a defines the privacy extension point; loaders, OCR, embeddings, vector store
and chat providers follow with their phases.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Protocol, runtime_checkable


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
