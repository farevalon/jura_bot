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


# --------------------------------------------------------------------------- assessment
class FakeChatModel:
    """Records every prompt and answers from the numbered sources it is given.

    mode: "good" (verbatim quotes), "bad_quote" (fabricated quotes), "no_points",
    "insufficient", or "bad_then_good" (fabricated first, then verbatim).
    """

    def __init__(self, mode: str = "good", issues: int = 1) -> None:
        self.model_id = "fake:chat"
        self.mode = mode
        self.issues = issues
        self.calls: list[tuple[str, str, str]] = []  # (schema, system, user)

    def structured(self, schema, system, user):  # type: ignore[no-untyped-def]
        import re

        from jura_bot.llm.usage import Usage
        from jura_bot.privacy.types import PseudonymizedText
        from jura_bot.rag.schemas import (
            Assessment,
            CitationRef,
            Issue,
            IssueAssessment,
            IssueList,
            Point,
        )

        assert isinstance(system, PseudonymizedText) and isinstance(user, PseudonymizedText)
        self.calls.append((schema.__name__, system.text, user.text))
        usage = Usage(self.model_id, tokens_in=len(user.text) // 4, tokens_out=50)
        if schema is IssueList:
            titles = ("Haftung nach § 823 BGB", "Mitverschulden", "Schmerzensgeld")
            issues = [
                Issue(title=title, query="Haftung Schadensersatz")
                for title in titles[: self.issues]
            ]
            return IssueList(issues=issues), usage
        if self.mode == "insufficient":
            return Assessment(summary="the lease itself", insufficient_basis=True), usage
        if self.mode == "no_points":
            return Assessment(summary="It is probably fine.", confidence="high"), usage
        sources = re.findall(
            r"\[(\d+)\] Document: .*? \| Page: (\d+)\n(.*?)(?=\n\n\[\d+\] Document: |\n>>>)",
            user.text,
            re.S,
        )
        bad = self.mode == "bad_quote" or (
            self.mode == "bad_then_good" and sum(c[0] == "Assessment" for c in self.calls) == 1
        )
        points = []
        for number, page, text in sources[:2]:
            words = " ".join(text.split()[:10])
            quote = "Dieser Satz steht in keiner Quelle und ist frei erfunden." if bad else words
            points.append(
                Point(
                    statement=f"Statement based on source {number}.",
                    citations=[CitationRef(source=int(number), page=int(page), quote=quote)],
                )
            )
        return (
            Assessment(
                summary="Summary of the sources.",
                issues=[IssueAssessment(issue="Haftung", points=points)],
                conclusion="Conclusion.",
                open_questions=["Which damage was caused?"],
                confidence="medium",
            ),
            usage,
        )
