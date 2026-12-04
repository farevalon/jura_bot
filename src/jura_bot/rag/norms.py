# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""References to norms in an inquiry (§ 823 Abs. 1 BGB, Art. 6 DSGVO).

They are added to every issue's search query, so BM25 finds the exact norm even when
the issue extraction rephrases it.
"""

from __future__ import annotations

import regex

NORM_REFERENCE = regex.compile(
    r"(?:§§?|Art(?:ikel|\.)|Artt\.)\s*\d+[a-z]?"
    r"(?:\s*(?:Abs\.|Absatz|S\.|Satz|Nr\.|Nummer)\s*\d+[a-z]?|\s*(?:lit\.|Buchst\.)\s*[a-z]\b)*"
    r"(?:\s+(?:[A-ZÄÖÜ][A-Za-zÄÖÜäöüß]*[A-ZÄÖÜ][A-Za-zÄÖÜäöüß]*|[A-Z]{2,}[a-z]?))?",
    regex.VERSION1,
)


def norm_references(text: str) -> list[str]:
    """Distinct norm references in order of appearance."""
    found = [" ".join(m.group(0).split()) for m in NORM_REFERENCE.finditer(text)]
    return list(dict.fromkeys(found))
