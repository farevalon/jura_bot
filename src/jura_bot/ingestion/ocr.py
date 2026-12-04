# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Per-page OCR: render with pypdfium2, recognise with Tesseract (``[ocr]`` extra).

Never PyMuPDF (AGPL). If Tesseract or the extra is missing, :meth:`available` is
``False`` and ingestion reports the pages without text instead of failing.
"""

from __future__ import annotations

import shutil
from collections.abc import Sequence
from functools import cached_property
from pathlib import Path


class TesseractOcr:
    def __init__(
        self, *, languages: str = "deu+eng", dpi: int = 300, tesseract_cmd: Path | None = None
    ) -> None:
        self._languages = languages
        self._dpi = dpi
        self._cmd = tesseract_cmd

    def __repr__(self) -> str:
        return f"TesseractOcr(languages={self._languages!r}, dpi={self._dpi})"

    @cached_property
    def _binary(self) -> str | None:
        if self._cmd is not None:
            return str(self._cmd) if Path(self._cmd).is_file() else None
        return shutil.which("tesseract")

    def available(self) -> bool:
        try:
            import pypdfium2  # noqa: F401
            import pytesseract  # noqa: F401
        except ImportError:
            return False
        return self._binary is not None

    def pdf_pages(self, data: bytes, indices: Sequence[int]) -> dict[int, str]:
        import pypdfium2 as pdfium
        import pytesseract

        pytesseract.pytesseract.tesseract_cmd = self._binary or "tesseract"
        result: dict[int, str] = {}
        pdf = pdfium.PdfDocument(data)
        try:
            for index in indices:
                page = pdf[index]
                try:
                    image = page.render(scale=self._dpi / 72).to_pil()
                    result[index] = pytesseract.image_to_string(image, lang=self._languages)
                except Exception:  # one unreadable page must not stop the rest
                    result[index] = ""
                finally:
                    page.close()
        finally:
            pdf.close()
        return result
