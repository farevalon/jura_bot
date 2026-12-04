# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""The last check before text leaves the privacy boundary (ADR-0004).

Every chat-model, embedding and vector-store call passes its input through
:meth:`PseudonymizationGuard.check`, which

1. accepts :class:`~jura_bot.privacy.types.PseudonymizedText` only (a raw ``str`` is a
   programming error and raises), and
2. re-scans every pseudonymized part of it (:meth:`PseudonymizedText.segments`) with
   the NER languages that pseudonymized that part: anything still detectable is a leak;
3. searches the whole text for originals from the user's vault and always-list.

A leak raises :class:`PrivacyViolationError`. The literal templates between the parts
are code or reviewed prompt files and are not NER-scanned: an English template around
German text would otherwise make the English model report legal words as names
(ADR-0022).

Error messages carry entity types and counts, never content.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence

from jura_bot.privacy.pseudonymizer import TOKEN_SPAN, Pseudonymizer
from jura_bot.privacy.types import PrivacyViolationError, PseudonymizedText

_LETTER = re.compile(r"[^\W\d_]")


class PseudonymizationGuard:
    def __init__(self, pseudonymizer: Pseudonymizer) -> None:
        self._pseudonymizer = pseudonymizer

    def check(self, value: object) -> PseudonymizedText:
        if not isinstance(value, PseudonymizedText):
            raise PrivacyViolationError(
                f"only PseudonymizedText may leave the privacy boundary, got {type(value).__name__}"
            )
        residual: Counter[str] = Counter()
        seen: set[tuple[str, tuple[str, ...] | None]] = set()
        for part in value.segments():
            text = part.text
            key = (text, part.languages)
            if key in seen or not _LETTER.search(TOKEN_SPAN.sub("", text)):
                continue
            seen.add(key)
            # the same NER models that pseudonymized the part (detected if unknown)
            residual.update(self._pseudonymizer.residual_entities(text, part.languages))
        residual.update(self._pseudonymizer.known_entities(value.text))
        if residual:
            summary = ", ".join(f"{etype}={n}" for etype, n in sorted(residual.items()))
            raise PrivacyViolationError(f"unpseudonymized entities in outgoing text: {summary}")
        return value

    def check_all(self, values: Sequence[object]) -> list[PseudonymizedText]:
        return [self.check(v) for v in values]
