# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Split pseudonymized pages into chunks at legal boundaries (§, Art., numbered paragraphs).

Chunks never cross a page, so every chunk has exactly one page for citations. Each chunk
is a slice of its pseudonymized page, so it stays :class:`PseudonymizedText`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from langchain_text_splitters import RecursiveCharacterTextSplitter

from jura_bot.privacy.types import PrivacyViolationError, PseudonymizedText

# Regexes, tried in order: a new norm, article or numbered paragraph starts a chunk
# before blank lines, lines, sentences and words do.
LEGAL_SEPARATORS = (
    r"\n(?=\s*§+\s*\d)",
    r"\n(?=\s*Art(?:ikel|\.)\s*\d)",
    r"\n(?=\s*(?:\(\d+\)|\d+\.|[IVX]+\.)\s)",
    r"\n\s*\n",
    r"\n",
    r"(?<=[.!?;:])\s+",
    r"\s+",
    "",
)


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    document_id: str
    page: int
    index: int  # position within the page
    text: PseudonymizedText


def chunk_pages(
    document_id: str,
    pages: Sequence[tuple[int, PseudonymizedText]],
    *,
    size: int,
    overlap: int,
) -> list[Chunk]:
    splitter = RecursiveCharacterTextSplitter(
        separators=list(LEGAL_SEPARATORS),
        is_separator_regex=True,
        keep_separator="start",
        chunk_size=size,
        chunk_overlap=overlap,
    )
    chunks: list[Chunk] = []
    for number, page in pages:
        if not isinstance(page, PseudonymizedText):
            raise PrivacyViolationError("only pseudonymized pages can be chunked")
        text = page.text
        cursor = 0
        for index, piece in enumerate(p for p in splitter.split_text(text) if p.strip()):
            start = text.find(piece, cursor)
            if start < 0:  # cannot happen for a splitter that returns substrings
                start = text.find(piece)
            if start < 0:
                raise ValueError("chunk is not a substring of its page")
            cursor = start + 1
            chunks.append(
                Chunk(
                    chunk_id=f"{document_id}:{number}:{index}",
                    document_id=document_id,
                    page=number,
                    index=index,
                    text=page.slice(start, start + len(piece)),
                )
            )
    return chunks
