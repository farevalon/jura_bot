# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Shared fixtures. Every value in tests is synthetic (CLAUDE.md invariant 2)."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

import pytest

from jura_bot.privacy.keys import InMemoryKekProvider, KeyManager
from jura_bot.storage.paths import DataPaths

SPACY_MODELS = ("de_core_news_lg", "en_core_web_lg")


def pytest_configure(config: pytest.Config) -> None:
    """Create the parent of ``--basetemp`` (``.tmp/pytest``); pytest creates only the leaf."""
    basetemp = config.option.basetemp
    if basetemp:
        Path(basetemp).resolve().parent.mkdir(parents=True, exist_ok=True)


def _nlp_available() -> bool:
    import spacy.util

    return all(spacy.util.is_package(m) for m in SPACY_MODELS)


@pytest.fixture(scope="session")
def nlp_models() -> None:
    """Skip NLP tests without spaCy models, but fail in CI (``JURA_REQUIRE_NLP=1``)."""
    if not _nlp_available():
        if os.environ.get("JURA_REQUIRE_NLP") == "1":
            pytest.fail("spaCy models are required (JURA_REQUIRE_NLP=1)")
        pytest.skip("spaCy models not installed: uv run jura-bot doctor --install-models")


@pytest.fixture
def data(tmp_path: Path) -> DataPaths:
    return DataPaths(tmp_path / "data")


@pytest.fixture
def keys(data: DataPaths) -> KeyManager:
    return KeyManager(data, InMemoryKekProvider())


@pytest.fixture
def make_pseudonymizer(
    nlp_models: None, data: DataPaths, keys: KeyManager
) -> Callable[..., object]:
    from jura_bot.privacy.pseudonymizer import Pseudonymizer
    from jura_bot.privacy.vault import Vault

    def make(user_id: str = "alice") -> Pseudonymizer:
        return Pseudonymizer(Vault(data.user(user_id), keys))

    return make


# --------------------------------------------------------------------------- ingestion
class FakeEmbedder:
    """Deterministic bag-of-words vectors; refuses raw strings like the real embedder."""

    def __init__(self, model_id: str = "fake:hash-64") -> None:
        self.model_id = model_id
        self.calls = 0

    def embed(self, texts):  # type: ignore[no-untyped-def]
        import hashlib

        from jura_bot.indexing.embeddings import require_pseudonymized

        self.calls += 1
        vectors = []
        for text in require_pseudonymized(texts):
            vector = [0.0] * 64
            for word in text.casefold().split():
                vector[hashlib.sha256(word.encode()).digest()[0] % 64] += 1.0
            vectors.append(vector if any(vector) else [1.0] + [0.0] * 63)
        return vectors


class FakeOcr:
    def __init__(self, text: str = "", available: bool = True) -> None:
        self.text = text
        self._available = available
        self.requested: list[int] = []

    def available(self) -> bool:
        return self._available

    def pdf_pages(self, data, indices):  # type: ignore[no-untyped-def]
        self.requested.extend(indices)
        return dict.fromkeys(indices, self.text)


def make_pdf(pages: list[str]) -> bytes:
    """A text PDF, one string per page (reportlab, synthetic content only)."""
    import io

    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    for text in pages:
        y = 800
        for line in text.splitlines() or [""]:
            pdf.drawString(50, y, line)
            y -= 14
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()


@pytest.fixture
def settings(tmp_path: Path):  # type: ignore[no-untyped-def]
    from jura_bot.config import Settings

    return Settings(data_dir=tmp_path / "data", chunk_size=400, chunk_overlap=40)


@pytest.fixture
def make_pipeline(nlp_models: None, settings, keys: KeyManager):  # type: ignore[no-untyped-def]
    from jura_bot.pipeline import Pipeline

    def make(user_id: str = "alice", **kwargs):  # type: ignore[no-untyped-def]
        kwargs.setdefault("embedder", FakeEmbedder())
        kwargs.setdefault("ocr", FakeOcr(available=False))
        return Pipeline(settings, user_id, keys=keys, **kwargs)

    return make
