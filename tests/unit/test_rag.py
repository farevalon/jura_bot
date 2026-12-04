# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Retrieval fusion, norms, citation verification, prompts, notices (no NLP models)."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

from jura_bot.i18n import messages, t
from jura_bot.privacy.types import PrivacyViolationError, PseudonymizedText, _mint
from jura_bot.rag.citations import normalise, quote_score, verify
from jura_bot.rag.norms import norm_references
from jura_bot.rag.prompts import PromptError, load_prompt, parse_prompt, prompt_ids
from jura_bot.rag.retrieval import rrf
from jura_bot.rag.schemas import Assessment, CitationRef, IssueAssessment, Point, Source

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]


# --------------------------------------------------------------------------- fusion
def test_rrf_rewards_agreement_between_rankings() -> None:
    fused = rrf([["a", "b", "c"], ["c", "a", "d"]], k=60)
    assert [item for item, _ in fused][:2] == ["a", "c"]
    assert fused[0][1] == pytest.approx(1 / 61 + 1 / 62)
    assert {item for item, _ in fused} == {"a", "b", "c", "d"}


def test_rrf_is_deterministic_on_ties() -> None:
    assert rrf([["b"], ["a"]]) == rrf([["a"], ["b"]])


# --------------------------------------------------------------------------- norms
@pytest.mark.parametrize(
    ("text", "norms"),
    [
        ("Haftung nach § 823 Abs. 1 BGB?", ["§ 823 Abs. 1 BGB"]),
        (
            "§§ 280, 281 BGB und Art. 6 Abs. 1 lit. b DSGVO",
            ["§§ 280", "Art. 6 Abs. 1 lit. b DSGVO"],
        ),
        ("Artikel 3 GG", ["Artikel 3 GG"]),
        ("keine Norm hier", []),
    ],
)
def test_norm_references(text: str, norms: list[str]) -> None:
    assert norm_references(text) == norms


# --------------------------------------------------------------------------- citations
SOURCE = Source(
    number=1,
    chunk_id="d:3:0",
    document_id="d",
    title="Urteil",
    page=3,
    text="Die Beklagte hat ihre Verkehrs-\nsicherungspflicht fahrlässig verletzt. Sie haftet "
    "dem [PERSON_1] nach § 823 Abs. 1 BGB.",
    score=0.9,
)


def _answer(quote: str, *, source: int = 1, page: int = 3) -> Assessment:
    citation = CitationRef(source=source, page=page, quote=quote)
    return Assessment(
        summary="s",
        issues=[IssueAssessment(issue="i", points=[Point(statement="p", citations=[citation])])],
    )


def test_normalise_quotes_dashes_hyphenation_and_case() -> None:
    assert normalise("„Verkehrs-\nsicherungspflicht“ –  FAHRLÄSSIG") == (
        'verkehrssicherungspflicht" - fahrlässig'
    )


@pytest.mark.req("REQ-FUN-004")
@pytest.mark.parametrize(
    ("quote", "page", "source", "supported"),
    [
        ("ihre Verkehrssicherungspflicht fahrlässig verletzt", 3, 1, True),  # across hyphenation
        ("Sie haftet dem [PERSON_1] nach § 823 Abs. 1 BGB", 3, 1, True),
        ("sie HAFTET dem [person_1] nach § 823 abs. 1 bgb", 3, 1, True),  # case-insensitive
        ("Die Klägerin hat ihre Pflichten vorsätzlich verletzt", 3, 1, False),  # fabricated
        ("Sie haftet dem [PERSON_1] nach § 823 Abs. 1 BGB", 4, 1, False),  # wrong page
        ("Sie haftet dem [PERSON_1] nach § 823 Abs. 1 BGB", 3, 2, False),  # unknown source
        ("Die Beklagte ... haftet", 3, 1, False),  # ellipsis
        ("haftet", 3, 1, False),  # too short to verify
    ],
)
def test_citation_verification(quote: str, page: int, source: int, supported: bool) -> None:
    issues, checked, failed = verify(
        _answer(quote, source=source, page=page), [SOURCE], min_score=90
    )
    assert checked == 1 and failed == (0 if supported else 1)
    assert issues[0].points[0].supported is supported


def test_quote_score_tolerates_small_ocr_differences() -> None:
    assert quote_score("ihre Verkehrssicherungspfiicht fahrlässig verletzt", SOURCE.text) >= 90


# --------------------------------------------------------------------------- prompts
def test_all_prompts_have_valid_headers() -> None:
    ids = prompt_ids()
    assert {
        "assessment_system.de",
        "assessment_system.en",
        "assessment_user",
        "issue_extraction",
    } <= set(ids)
    for prompt_id in ids:
        prompt = load_prompt(prompt_id)
        assert prompt.id == prompt_id and re.fullmatch(r"\d+\.\d+\.\d+", prompt.version)
        assert len(prompt.sha256) == 64 and "---" not in prompt.body.splitlines()[0]
        assert "SPDX" not in prompt.body


def test_any_change_changes_the_hash() -> None:
    raw = (ROOT / "src/jura_bot/prompts/assessment_user.txt").read_bytes()
    assert parse_prompt(raw).sha256 != parse_prompt(raw + b" ").sha256


@pytest.mark.parametrize(
    "raw",
    [
        b"no header",
        b"---\nid: x\n---\nbody",  # missing fields
        b"---\nid: x\nversion: one\ndate: d\nauthors: a\n"  # version is not SemVer
        b"models_tested: m\neval_report: e\nchangelog: c\n---\nb",
    ],
)
def test_invalid_prompt_files(raw: bytes) -> None:
    with pytest.raises(PromptError):
        parse_prompt(raw)


def test_prompts_only_take_pseudonymized_parts() -> None:
    prompt = load_prompt("issue_extraction")
    with pytest.raises(PrivacyViolationError):
        prompt.render(inquiry="raw text")  # type: ignore[arg-type]
    rendered = prompt.render(inquiry=_mint("Haftet [ORG_1]?"))
    assert "Haftet [ORG_1]?" in rendered.text
    assert [s.text for s in rendered.segments()] == ["Haftet [ORG_1]?"]


# --------------------------------------------------------------------------- composed text
def test_segments_track_the_pseudonymized_parts() -> None:
    a, b = _mint("eins [PERSON_1]"), _mint("zwei")
    composed = PseudonymizedText.compose(
        "Q: {a} / {n}\n{rest}",
        a=a,
        n=PseudonymizedText.from_int(3),
        rest=PseudonymizedText.join(" + ", [b, a + b]),
    )
    assert [s.text for s in composed.segments()] == [
        "eins [PERSON_1]",
        "3",
        "zwei",
        "eins [PERSON_1]",
        "zwei",
    ]
    assert _mint("plain").segments() == (_mint("plain"),)


@pytest.mark.parametrize("value", ["3", 3.0, True, None])
def test_from_int_accepts_integers_only(value: object) -> None:
    with pytest.raises(PrivacyViolationError):
        PseudonymizedText.from_int(value)  # type: ignore[arg-type]


# --------------------------------------------------------------------------- notices
def test_i18n_languages_have_the_same_keys() -> None:
    assert messages("en").keys() == messages("de").keys()


def test_notices_match_the_transparency_page() -> None:
    """The AI Act notices are used exactly as published in docs/ai-act/transparency.md."""
    doc = (ROOT / "docs/ai-act/transparency.md").read_text(encoding="utf-8").splitlines()
    expected: dict[tuple[str, str], str] = {}
    key = None
    for line in doc:
        found = re.search(r"\*\*Key:\*\* `([a-z_.]+)`", line) or re.search(
            r"\(key `([a-z_.]+)`\)", line
        )
        if found:
            key = found.group(1)
            continue
        text = re.match(r'- \*\*(DE|EN):\*\* (?:„|")(.*)"$', line)
        if text and key:
            expected[(text.group(1).lower(), key)] = text.group(2)
    assert len(expected) == 16
    for (lang, notice), wording in expected.items():
        assert messages(lang)[notice] == wording, f"{lang} {notice}"
    for lang in ("en", "de"):
        files_keys = tomllib.loads((ROOT / f"src/jura_bot/i18n/{lang}.toml").read_text("utf-8"))
        assert {k for k in files_keys if k.startswith("notice.")} == {
            k for language, k in expected if language == lang
        }


def test_placeholders_are_filled() -> None:
    assert "jura_bot" in t("notice.ai_interaction", "en")
    assert t("notice.insufficient_basis", "de", missing="X").endswith("Es fehlt: X")
