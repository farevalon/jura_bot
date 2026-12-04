# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Citation verification in code (ADR-0007, REQ-FUN-004).

A citation survives only if the quoted words occur in the cited source (normalised
fuzzy match, rapidfuzz ``partial_ratio`` ≥ threshold) and the page matches the source's
page. A point without a surviving citation is flagged "unbelegt" (not supported).
Verification runs on pseudonymized text, before re-identification.
"""

from __future__ import annotations

import unicodedata

import regex
from rapidfuzz import fuzz

from jura_bot.rag.schemas import Assessment, Source, VerifiedCitation, VerifiedIssue, VerifiedPoint

MIN_QUOTE_CHARS = 12
_QUOTES = str.maketrans(
    {"„": '"', "“": '"', "”": '"', "‚": "'", "‘": "'", "’": "'", "–": "-", "—": "-"}
)
_SPACE = regex.compile(r"\s+")
_ELLIPSIS = regex.compile(r"\.\.\.|…|\[\.\.\.\]")


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(_QUOTES).casefold()
    text = regex.sub(r"-\s*\n\s*", "", text)  # hyphenation at line ends
    return str(_SPACE.sub(" ", text)).strip(" \"'")


def quote_score(quote: str, source_text: str) -> float:
    q, s = normalise(quote), normalise(source_text)
    if len(q) < MIN_QUOTE_CHARS or not s:
        return 0.0
    if q in s:
        return 100.0
    return float(fuzz.partial_ratio(q, s))


def verify(
    assessment: Assessment, sources: list[Source], *, min_score: float
) -> tuple[list[VerifiedIssue], int, int]:
    """Verified issues, number of citations checked, number that failed."""
    by_number = {s.number: s for s in sources}
    checked = failed = 0
    issues: list[VerifiedIssue] = []
    for issue in assessment.issues:
        points: list[VerifiedPoint] = []
        for point in issue.points:
            kept: list[VerifiedCitation] = []
            for citation in point.citations:
                checked += 1
                source = by_number.get(citation.source)
                ok = (
                    source is not None
                    and citation.page == source.page
                    and not _ELLIPSIS.search(citation.quote)
                    and quote_score(citation.quote, source.text) >= min_score
                )
                if ok and source is not None:
                    kept.append(
                        VerifiedCitation(
                            citation.source, source.document_id, source.page, citation.quote
                        )
                    )
                else:
                    failed += 1
            points.append(VerifiedPoint(point.statement, kept, supported=bool(kept)))
        issues.append(VerifiedIssue(issue.issue, points))
    return issues, checked, failed
