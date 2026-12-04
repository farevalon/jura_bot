# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Text extraction per page: pypdf for PDFs, with per-page OCR fallback; TXT decoding.

Page numbers start at 1. A TXT file is one page unless it contains form feeds.
"""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass, field

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from jura_bot.ingestion.validate import Upload, UploadError, decode_text
from jura_bot.interfaces import OcrEngine

# pypdf logs warnings about malformed PDFs, sometimes with object contents.
logging.getLogger("pypdf").setLevel(logging.ERROR)


@dataclass(frozen=True)
class PageText:
    number: int
    text: str = field(repr=False)  # original data
    ocr: bool = False


@dataclass(frozen=True)
class Loaded:
    pages: list[PageText]
    ocr_pages: int = 0
    empty_pages: int = 0  # no text even after OCR (or OCR unavailable)
    ocr_missing: bool = False  # some pages needed OCR, but no OCR engine is available


def load(upload: Upload, *, max_pages: int, ocr: OcrEngine | None, min_chars: int) -> Loaded:
    if upload.kind == "txt":
        return load_txt(upload.data)
    return load_pdf(upload.data, max_pages=max_pages, ocr=ocr, min_chars=min_chars)


def load_txt(data: bytes) -> Loaded:
    text = decode_text(data)
    if text is None:
        raise UploadError("unknown_encoding")
    parts = text.split("\f")
    pages = [PageText(i, part) for i, part in enumerate(parts, start=1)]
    return Loaded(pages, empty_pages=sum(1 for p in pages if not p.text.strip()))


def load_pdf(data: bytes, *, max_pages: int, ocr: OcrEngine | None, min_chars: int) -> Loaded:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise UploadError("encrypted")
        count = len(reader.pages)
    except UploadError:
        raise
    except (PdfReadError, ValueError, KeyError, OSError) as exc:
        raise UploadError("unreadable_pdf") from exc
    if count == 0:
        raise UploadError("no_pages")
    if count > max_pages:
        raise UploadError("too_many_pages")

    texts: dict[int, str] = {}
    for index in range(count):
        try:
            texts[index] = reader.pages[index].extract_text() or ""
        except Exception:  # one broken page must not stop the document
            texts[index] = ""

    need_ocr = [i for i, t in texts.items() if len(t.strip()) < min_chars]
    ocr_texts: dict[int, str] = {}
    use_ocr = bool(need_ocr) and ocr is not None and ocr.available()
    if use_ocr and ocr is not None:
        ocr_texts = ocr.pdf_pages(data, need_ocr)

    pages: list[PageText] = []
    for index in range(count):
        recognised = ocr_texts.get(index, "")
        if len(recognised.strip()) > len(texts[index].strip()):
            pages.append(PageText(index + 1, recognised, ocr=True))
        else:
            pages.append(PageText(index + 1, texts[index]))
    return Loaded(
        pages,
        ocr_pages=sum(1 for p in pages if p.ocr),
        empty_pages=sum(1 for p in pages if not p.text.strip()),
        ocr_missing=bool(need_ocr) and not use_ocr,
    )
