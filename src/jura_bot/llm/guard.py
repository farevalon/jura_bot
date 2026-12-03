# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""The last check before text leaves the privacy boundary (ADR-0004).

Every chat-model, embedding and vector-store call passes its input through
:meth:`PseudonymizationGuard.check`, which

1. accepts :class:`~jura_bot.privacy.types.PseudonymizedText` only (a raw ``str`` is a
   programming error and raises), and
2. re-scans the text: anything still detectable, or any original from the user's vault
   or always-list, is a leak and raises :class:`PrivacyViolationError`.

Error messages carry entity types and counts, never content.
"""

from __future__ import annotations

from collections.abc import Sequence

from jura_bot.privacy.pseudonymizer import Pseudonymizer
from jura_bot.privacy.types import PrivacyViolationError, PseudonymizedText


class PseudonymizationGuard:
    def __init__(self, pseudonymizer: Pseudonymizer) -> None:
        self._pseudonymizer = pseudonymizer

    def check(self, value: object) -> PseudonymizedText:
        if not isinstance(value, PseudonymizedText):
            raise PrivacyViolationError(
                f"only PseudonymizedText may leave the privacy boundary, got {type(value).__name__}"
            )
        residual = self._pseudonymizer.residual_entities(value.text)
        if residual:
            summary = ", ".join(f"{etype}={n}" for etype, n in sorted(residual.items()))
            raise PrivacyViolationError(f"unpseudonymized entities in outgoing text: {summary}")
        return value

    def check_all(self, values: Sequence[object]) -> list[PseudonymizedText]:
        return [self.check(v) for v in values]
