# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Pipeline.ingest end to end with the real pseudonymizer and a fake embedder."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from conftest import FakeEmbedder, FakeOcr, make_pdf

from jura_bot.ingestion.loaders import PageText
from jura_bot.ingestion.validate import UploadError
from jura_bot.pipeline import PAGE_BREAK, IngestError, Pipeline, _windows

pytestmark = pytest.mark.unit

PAGE_1 = (
    "Landgericht Köln\nIn dem Rechtsstreit\n"
    "des Herrn Mehmet Yilmaz, Musterstraße 12, 50667 Köln,\nKläger,\n"
    "gegen die Beispiel Handels GmbH,\nBeklagte,\n"
    "wegen Schadensersatz nach § 823 Abs. 1 BGB."
)
PAGE_2 = (
    "Tatbestand\nDer Kläger verlangt Zahlung von 5.000 Euro.\n"
    "Yilmaz trägt vor, er habe die Ware am 3. März 2024 bezahlt."
)
MakePipeline = Callable[..., Pipeline]


@pytest.fixture
def pipeline(make_pipeline: MakePipeline) -> Pipeline:
    return make_pipeline()


def test_ingest_pdf(pipeline: Pipeline) -> None:
    result = pipeline.ingest("Urteil_Yilmaz.pdf", make_pdf([PAGE_1, PAGE_2]), doc_type="judgment")
    assert result.status == "indexed" and result.pages == 2 and result.chunks >= 2
    assert result.languages == ("de",)
    stored = list(pipeline.store.stored_chunks())
    text = " ".join(c.text for c in stored)
    assert "Yilmaz" not in text and "[PERSON_1]" in text
    assert "§ 823 Abs. 1 BGB" in text and "Landgericht Köln" in text
    # the surname alone on page 2 gets the same token as the full name on page 1
    page_2 = " ".join(c.text for c in stored if c.page == 2)
    assert "[PERSON_1]" in page_2
    record = pipeline.documents()[0]
    assert "Yilmaz" not in record.title
    assert "Yilmaz" in pipeline.display_title(record)
    assert record.doc_type == "judgment" and record.version == 1


def test_duplicate_is_not_indexed_twice(pipeline: Pipeline) -> None:
    first = pipeline.ingest("a.txt", PAGE_1.encode())
    second = pipeline.ingest("copy-of-a.txt", PAGE_1.encode())
    assert second.status == "duplicate" and second.document_id == first.document_id
    assert len(pipeline.documents()) == 1


def test_new_version_replaces_the_old_one(pipeline: Pipeline) -> None:
    old = pipeline.ingest("vertrag.txt", b"Der Mietvertrag beginnt am 1. Mai.")
    new = pipeline.ingest(
        "vertrag_v2.txt", b"Der Mietvertrag beginnt am 1. Juni.", replaces=old.document_id
    )
    assert new.version == 2
    assert [d.document_id for d in pipeline.documents()] == [new.document_id]
    superseded = pipeline.meta.get(old.document_id)
    assert superseded is not None and superseded.status == "superseded"
    assert {c.document_id for c in pipeline.store.stored_chunks()} == {new.document_id}
    with pytest.raises(IngestError, match="unknown_document"):
        pipeline.ingest("x.txt", b"Noch ein Text.", replaces=old.document_id)


def test_delete_removes_chunks_and_metadata(pipeline: Pipeline) -> None:
    doc = pipeline.ingest("a.txt", PAGE_2.encode())
    assert pipeline.delete_document(doc.document_id)
    assert pipeline.documents() == [] and pipeline.store.count() == 0
    assert not pipeline.delete_document(doc.document_id)
    actions = [e["action"] for e in pipeline.audit.events("alice")]
    assert actions == ["document.ingest", "document.delete"]


def test_scan_without_ocr_is_rejected_with_a_reason(make_pipeline: MakePipeline) -> None:
    pipeline = make_pipeline(ocr=FakeOcr(available=False))
    with pytest.raises(IngestError, match="no_text_ocr_unavailable"):
        pipeline.ingest("scan.pdf", make_pdf(["", ""]))


def test_scan_with_ocr_is_indexed(make_pipeline: MakePipeline) -> None:
    pipeline = make_pipeline(ocr=FakeOcr(PAGE_2))
    result = pipeline.ingest("scan.pdf", make_pdf([""]))
    assert result.ocr_pages == 1 and result.chunks >= 1


def test_unsupported_language_fails_closed(pipeline: Pipeline) -> None:
    spanish = (
        "El demandante solicita la indemnización de los daños y perjuicios sufridos "
        "como consecuencia del accidente ocurrido en la carretera durante el invierno "
        "pasado, y pide que el tribunal condene a la empresa demandada al pago."
    )
    with pytest.raises(IngestError, match="unsupported_language"):
        pipeline.ingest("sentencia.txt", spanish.encode())
    assert pipeline.documents() == []


def test_invalid_metadata(pipeline: Pipeline) -> None:
    with pytest.raises(ValueError, match="doc_type"):
        pipeline.ingest("a.txt", b"Text.", doc_type="novel")
    with pytest.raises(ValueError, match="Invalid isoformat"):
        pipeline.ingest("a.txt", b"Text.", valid_as_of="yesterday")
    with pytest.raises(UploadError):
        pipeline.ingest("a.exe", b"MZ")


def test_reindex_with_a_new_model(make_pipeline: MakePipeline) -> None:
    first = make_pipeline(embedder=FakeEmbedder("fake:v1"))
    first.ingest("a.txt", PAGE_1.encode())
    second = make_pipeline(embedder=FakeEmbedder("fake:v2"))
    assert second.needs_reindex
    count = second.reindex()
    assert count == second.store.count() > 0
    assert not second.needs_reindex
    assert second.documents()[0].embedding_model == "fake:v2"
    text = " ".join(c.text for c in second.store.stored_chunks())
    assert "Yilmaz" not in text and "[PERSON_1]" in text  # tokens unchanged


def test_bm25_is_rebuilt_after_changes(pipeline: Pipeline) -> None:
    pipeline.ingest("a.txt", PAGE_1.encode())
    assert len(pipeline.bm25()) == pipeline.store.count()
    pipeline.ingest("b.txt", "Die Kündigung des Mietvertrags erfolgte fristgerecht.".encode())
    assert len(pipeline.bm25()) == pipeline.store.count()


def test_windows_split_large_documents() -> None:
    pages = [PageText(i, "x" * 60) for i in range(1, 6)]
    assert [len(w) for w in _windows(pages, 130)] == [2, 2, 1]


def test_page_break_survives_pseudonymization(pipeline: Pipeline) -> None:
    joined = PAGE_BREAK.join(["Kläger Hans Peter", "Müller Weber verlangt Zahlung."])
    out = pipeline.pseudonymizer.pseudonymize(joined, ("de",))
    assert len(out.split(PAGE_BREAK)) == 2


def test_cli_ingest_and_documents(
    make_pipeline: MakePipeline,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
) -> None:
    from jura_bot import cli

    pipeline = make_pipeline()
    monkeypatch.setattr(cli, "_pipeline", lambda args: pipeline)
    good = tmp_path / "Urteil_Yilmaz.txt"
    good.write_text(PAGE_1, encoding="utf-8")
    bad = tmp_path / "virus.exe"
    bad.write_bytes(b"MZ")

    assert cli.main(["ingest", str(good), str(bad), "--type", "judgment"]) == 1
    out = capsys.readouterr().out
    assert "[INDEXED] Urteil_Yilmaz.txt" in out and "[FAIL] virus.exe: unsupported_type" in out

    assert cli.main(["documents"]) == 0
    listing = capsys.readouterr().out
    assert "judgment" in listing and "Yilmaz" in listing  # re-identified for the owner

    doc_id = pipeline.documents()[0].document_id
    assert cli.main(["documents", "--delete", doc_id]) == 0
    assert cli.main(["reindex"]) == 0
    assert "up to date" in capsys.readouterr().out
