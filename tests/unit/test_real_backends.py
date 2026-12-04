# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Real OCR (Tesseract) and real embeddings (Ollama). Skipped when they are not installed."""

from __future__ import annotations

import io
import urllib.request

import pytest

from jura_bot.config import Settings
from jura_bot.indexing.embeddings import OllamaEmbedder
from jura_bot.ingestion.loaders import load_pdf
from jura_bot.ingestion.ocr import TesseractOcr
from jura_bot.privacy.types import PrivacyViolationError, _mint

pytestmark = pytest.mark.slow

TEXT = "Das Landgericht weist die Klage ab"


def _scanned_pdf(text: str) -> bytes:
    """A PDF page that is only an image of text (no text layer)."""
    from PIL import Image, ImageDraw, ImageFont
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    image = Image.new("RGB", (1800, 300), "white")
    ImageDraw.Draw(image).text((40, 100), text, fill="black", font=ImageFont.load_default(64))
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    pdf.drawImage(ImageReader(image), 30, 600, width=540, height=90)
    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


@pytest.mark.req("REQ-FUN-007")
def test_scanned_page_is_read_with_tesseract() -> None:
    settings = Settings()
    ocr = TesseractOcr(languages=settings.ocr_languages, tesseract_cmd=settings.tesseract_cmd)
    if not ocr.available():
        pytest.skip("Tesseract (or the [ocr] extra) is not installed")
    loaded = load_pdf(_scanned_pdf(TEXT), max_pages=5, ocr=ocr, min_chars=10)
    assert loaded.ocr_pages == 1
    assert "Landgericht" in loaded.pages[0].text and "Klage" in loaded.pages[0].text


def _ollama_has(model: str, base_url: str) -> bool:
    try:
        with urllib.request.urlopen(f"{base_url}/api/tags", timeout=2) as response:  # noqa: S310
            return model in response.read().decode()
    except OSError:
        return False


def test_ollama_embeddings() -> None:
    settings = Settings()
    if not _ollama_has(settings.embedding_model, settings.ollama_base_url):
        pytest.skip("Ollama with the embedding model is not running")
    embedder = OllamaEmbedder(settings.ollama_base_url, settings.embedding_model)
    vectors = embedder.embed([_mint("[PERSON_1] verlangt Schadensersatz."), _mint("Mietrecht")])
    assert len(vectors) == 2 and len(vectors[0]) >= 256
    with pytest.raises(PrivacyViolationError):
        embedder.embed(["raw text"])  # type: ignore[list-item]
