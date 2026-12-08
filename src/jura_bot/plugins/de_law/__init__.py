# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Reference recognizer pack for German legal documents (entry point ``de_law``).

Adds Steuer-ID (with check digit), social-security number, Aktenzeichen, postcode with
city, street address, date of birth and licence plate (with context), a German
credit-card recognizer, and names in legal contexts (``Kläger Hans …``, ``Frau …``,
``plaintiff …``). Keeps courts, authorities, statutes and legal abbreviations readable.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from jura_bot.plugins.de_law import legal_terms, recognizers


class DeLawPack:
    name: str = "de_law"
    languages: tuple[str, ...] = ("de", "en")

    def recognizers(self, language: str) -> Sequence[Any]:
        return recognizers.recognizers(language)

    def entity_tokens(self) -> dict[str, str]:
        return {
            "LEGAL_CONTEXT_PERSON": "PERSON",
            "DE_TAX_ID": "TAX_ID",
            "DE_SOCIAL_SECURITY": "SOCIAL_SECURITY",
            "DE_CASE_NUMBER": "CASE_NUMBER",
            "DE_COMPANY": "ORG",
            "DE_POSTCODE_CITY": "ADDRESS",
            "DE_STREET_ADDRESS": "ADDRESS",
            "UK_POSTCODE_CITY": "ADDRESS",
            "DE_PHONE": "PHONE",
            "DATE_OF_BIRTH": "BIRTH_DATE",
            "DE_LICENSE_PLATE": "LICENSE_PLATE",
        }

    def is_allowed(self, entity_type: str, text: str, start: int, end: int) -> bool:
        return legal_terms.is_allowed(entity_type, text, start, end)


pack = DeLawPack()
