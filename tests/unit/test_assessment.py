# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Pipeline.assess with the real pseudonymizer and a recording fake chat model."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from conftest import FakeChatModel

from jura_bot.config import Settings
from jura_bot.pipeline import Pipeline
from jura_bot.rag.assessment import AssessmentError

pytestmark = pytest.mark.unit
MakePipeline = Callable[..., Pipeline]

JUDGMENT = (
    "Landgericht Köln\nIn dem Rechtsstreit des Herrn Mehmet Yilmaz, Kläger,\n"
    "gegen die Beispiel Handels GmbH, Beklagte,\n"
    "Entscheidungsgründe\nDie Beklagte hat ihre Verkehrssicherungspflicht fahrlässig "
    "verletzt. Sie haftet dem Kläger nach § 823 Abs. 1 BGB auf Schadensersatz."
)
STATUTE = (
    "§ 823 Schadensersatzpflicht\n(1) Wer vorsätzlich oder fahrlässig das Leben, den Körper, "
    "die Gesundheit, die Freiheit, das Eigentum oder ein sonstiges Recht eines anderen "
    "widerrechtlich verletzt, ist dem anderen zum Ersatz des daraus entstehenden Schadens "
    "verpflichtet."
)
QUESTION = "Haftet die Beispiel Handels GmbH Herrn Mehmet Yilmaz auf Schadensersatz nach § 823 BGB?"


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    # bag-of-words fake vectors are far apart; the threshold is calibrated in PR 1d
    return Settings(
        data_dir=tmp_path / "data", chunk_size=400, chunk_overlap=40, dense_max_distance=0.95
    )


def _indexed(make_pipeline: MakePipeline, llm: FakeChatModel) -> Pipeline:
    pipeline = make_pipeline(llm=llm)
    pipeline.ingest("Urteil_Yilmaz.txt", JUDGMENT.encode(), doc_type="judgment")
    pipeline.ingest("BGB_823.txt", STATUTE.encode(), doc_type="statute")
    return pipeline


@pytest.mark.req("REQ-FUN-002")
@pytest.mark.req("REQ-FUN-003")
def test_answer_with_verified_citations(make_pipeline: MakePipeline) -> None:
    llm = FakeChatModel()
    pipeline = _indexed(make_pipeline, llm)
    result = pipeline.assess(QUESTION)

    assert not result.insufficient_basis and result.language == "de"
    points = [p for i in result.issues for p in i.points]
    assert points and all(p.supported for p in points)
    assert result.citations_checked == len(points) and result.citations_failed == 0
    assert any(d.cited for d in result.consulted)
    assert any("Yilmaz" in s.text for s in result.sources)  # re-identified for the owner
    assert [c[0] for c in llm.calls] == ["Assessment"]  # short inquiry: no issue extraction

    usage = pipeline.usage.records("alice")
    assert [u["purpose"] for u in usage] == ["assessment"]
    assert usage[0]["prompt_id"] == "assessment_system.de" and usage[0]["model_id"] == "fake:chat"
    event = pipeline.audit.events("alice")[-1]
    assert event["action"] == "assessment" and event["status"] == "answered"
    assert event["counts"]["citations_failed"] == 0


@pytest.mark.req("REQ-FUN-004")
def test_fabricated_quotes_are_flagged_unsupported_after_one_retry(
    make_pipeline: MakePipeline,
) -> None:
    llm = FakeChatModel("bad_quote")
    result = _indexed(make_pipeline, llm).assess(QUESTION)
    assert [c[0] for c in llm.calls] == ["Assessment", "Assessment"]  # one regeneration
    assert "NOTE: Your previous answer" in llm.calls[1][2]
    assert result.citations_failed == result.citations_checked > 0
    assert result.insufficient_basis and result.confidence == "low"


def test_retry_recovers_when_the_second_answer_is_cited(make_pipeline: MakePipeline) -> None:
    llm = FakeChatModel("bad_then_good")
    result = _indexed(make_pipeline, llm).assess(QUESTION)
    assert result.regenerated and not result.insufficient_basis
    assert result.citations_failed == 0


def test_uncited_answer_is_not_shown(make_pipeline: MakePipeline) -> None:
    result = _indexed(make_pipeline, FakeChatModel("no_points")).assess(QUESTION)
    assert result.insufficient_basis
    assert "probably fine" not in result.summary
    assert result.summary.startswith("In den verfügbaren Dokumenten findet sich keine")


@pytest.mark.req("REQ-FUN-005")
def test_no_documents_means_insufficient_basis_without_generation(
    make_pipeline: MakePipeline,
) -> None:
    llm = FakeChatModel()
    result = make_pipeline(llm=llm).assess("Is the tenant allowed to keep a dog?")
    assert result.insufficient_basis and result.sources == [] and llm.calls == []
    assert result.summary.startswith("There is not enough basis")
    assert pipeline_status(make_pipeline) == "insufficient_basis"


def pipeline_status(make_pipeline: MakePipeline) -> str:
    events = make_pipeline().audit.events("alice")
    return str(events[-1]["status"])


def test_model_says_insufficient(make_pipeline: MakePipeline) -> None:
    result = _indexed(make_pipeline, FakeChatModel("insufficient")).assess(QUESTION)
    assert result.insufficient_basis and result.issues == []
    assert result.summary.endswith("Es fehlt: the lease itself")


def test_long_inquiry_is_split_into_issues(make_pipeline: MakePipeline) -> None:
    llm = FakeChatModel(issues=2)
    long_question = QUESTION + " " + "Bitte prüfen Sie auch Mitverschulden und Schmerzensgeld. " * 6
    _indexed(make_pipeline, llm).assess(long_question)
    assert [c[0] for c in llm.calls] == ["IssueList", "Assessment"]
    assert "LEGAL ISSUES:\n- Haftung nach § 823 BGB\n- Mitverschulden" in llm.calls[1][2]


def test_english_inquiry_gets_an_english_answer(make_pipeline: MakePipeline) -> None:
    llm = FakeChatModel()
    result = _indexed(make_pipeline, llm).assess(
        "Is the company liable for the damage under section 823 of the civil code?"
    )
    assert result.language == "en"
    assert "Write in English" in llm.calls[0][1]


def test_empty_inquiry_is_rejected(make_pipeline: MakePipeline) -> None:
    with pytest.raises(AssessmentError, match="empty_inquiry"):
        make_pipeline(llm=FakeChatModel()).assess("   ")


def test_cli_ask_prints_the_notices(
    make_pipeline: MakePipeline,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    from jura_bot import cli

    pipeline = _indexed(make_pipeline, FakeChatModel())
    monkeypatch.setattr(cli, "_pipeline", lambda args: pipeline)
    assert cli.main(["ask", QUESTION, "--language", "de"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("Sie nutzen jura_bot, ein KI-System.")
    assert "KI-generiert – keine Rechtsberatung. Modell: fake:chat" in out
    assert "Diese Einschätzung ist ein Entwurf" in out
    assert "[1, p. 1]" in out
