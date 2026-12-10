# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""The user guide stays non-technical and complete (ADR-0018, REQ-GOV-007)."""

import re
from pathlib import Path

import pytest

pytestmark = [pytest.mark.unit, pytest.mark.req("REQ-GOV-007")]

ROOT = Path(__file__).resolve().parents[2]
USER_GUIDE = ROOT / "docs" / "user_guide"

# Words that reveal the technology behind jura_bot. Users need to know WHAT it does,
# not HOW (models, providers, libraries, architecture). Compliance pages are exempt.
TECHNICAL_TERMS = [
    "ollama", "openrouter", "presidio", "spacy", "chroma", "chromadb", "langchain",
    "streamlit", "docker", "caddy", "tesseract", "ocr", "python", "llm", "llms",
    "embedding", "embeddings", "vector", "vectors", "api", "token", "tokens", "rag",
    "bm25", "qwen", "gpt", "mistral", "sqlite", "json", "kek", "dek", "aes",
]  # fmt: skip
_TERM = re.compile(r"\b(" + "|".join(TECHNICAL_TERMS) + r")\b", re.IGNORECASE)
# URLs and link targets may contain such words (e.g. "../development/setup.md").
_LINK_TARGET = re.compile(r"\]\([^)]*\)|https?://\S+")

PAGES = sorted(USER_GUIDE.glob("*.md"))


def test_user_guide_exists() -> None:
    assert {p.name for p in PAGES} >= {"index.md", "installation.md", "privacy.md", "limits.md"}


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_user_guide_page_has_no_technical_terms(page: Path) -> None:
    text = _LINK_TARGET.sub("", page.read_text(encoding="utf-8"))
    found = sorted({m.group(0) for m in _TERM.finditer(text)})
    assert not found, f"{page.name} uses technical terms: {found}"


def test_detector_catches_a_planted_term(tmp_path: Path) -> None:
    assert _TERM.search("Answers are written by Ollama.")
    assert not _TERM.search(_LINK_TARGET.sub("", "See [setup](../development/api.md)."))


def test_user_guide_states_ai_and_not_legal_advice() -> None:
    # AI Act Art. 50 transparency: users must learn that answers are AI-generated.
    index = (USER_GUIDE / "index.md").read_text(encoding="utf-8")
    assert re.search(r"artificial intelligence|\bAI\b", index)
    assert "Not legal advice" in index


def test_every_user_guide_page_is_in_the_nav() -> None:
    nav = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    missing = [p.name for p in PAGES if f"user_guide/{p.name}" not in nav]
    assert not missing, f"mkdocs.yml nav lacks {missing}"


def test_readme_has_the_short_user_guide() -> None:
    # README: compact guide for non-developers; the detailed one is on the site (ADR-0027)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    section = readme.split("## For non-developers (short version)", 1)
    assert len(section) == 2, "README lacks the short user guide"
    short = section[1].split("\n## ", 1)[0]
    assert "not legal advice" in short and re.search(r"\bAI\b", short)
    assert "https://farevalon.github.io/jura_bot/user_guide/" in short
