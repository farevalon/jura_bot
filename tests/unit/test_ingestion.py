# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Upload validation and text extraction (synthetic content only)."""

from __future__ import annotations

import io

import pytest
from conftest import FakeOcr, make_pdf

from jura_bot.ingestion.loaders import load_pdf, load_txt
from jura_bot.ingestion.validate import UploadError, safe_title, validate_upload

pytestmark = pytest.mark.unit
MB = 1024 * 1024


# --------------------------------------------------------------------------- validate
def test_pdf_and_txt_accepted() -> None:
    pdf = validate_upload("Urteil.PDF", make_pdf(["Seite eins"]), max_bytes=MB)
    txt = validate_upload("notiz.txt", "Grüße aus Köln".encode(), max_bytes=MB)
    assert (pdf.kind, txt.kind) == ("pdf", "txt")
    assert len(pdf.sha256) == 64 and pdf.size > 0


@pytest.mark.parametrize(
    ("name", "data", "code"),
    [
        ("a.pdf", b"", "empty"),
        ("a.pdf", b"hello, not a pdf", "not_a_pdf"),
        ("a.txt", b"%PDF-1.7 disguised", "not_text"),
        ("a.txt", b"PK\x03\x04zipfile", "not_text"),
        ("a.txt", b"MZ\x90\x00binary", "not_text"),
        ("a.txt", b"text\x00with\x00nul", "not_text"),
        ("a.docx", b"PK\x03\x04", "unsupported_type"),
        ("a.exe", b"MZ", "unsupported_type"),
        ("no_extension", b"text", "unsupported_type"),
    ],
)
def test_rejected_uploads(name: str, data: bytes, code: str) -> None:
    with pytest.raises(UploadError) as info:
        validate_upload(name, data, max_bytes=MB)
    assert info.value.code == code
    assert data.decode("latin-1") not in str(info.value) or not data


def test_size_limit() -> None:
    with pytest.raises(UploadError, match="too_large"):
        validate_upload("a.txt", b"x" * 101, max_bytes=100)


def test_cp1252_text_is_decoded() -> None:
    loaded = load_txt("Straße – Gebühr".encode("cp1252"))
    assert loaded.pages[0].text == "Straße – Gebühr"


def test_control_characters_are_not_text() -> None:
    with pytest.raises(UploadError, match="unknown_encoding"):
        validate_upload("a.txt", b"\x81\x8d\x8f\x90\x9d\x01\x02", max_bytes=MB)


@pytest.mark.parametrize(
    ("name", "title"),
    [
        ("../../etc/passwd.txt", "passwd"),
        ("C:\\Users\\x\\Akte_2024_final.pdf", "Akte 2024 final"),
        ("bad\x00name\n.pdf", "bad name"),
        ("\x01\x02.pdf", "Untitled"),
    ],
)
def test_safe_title_drops_directories_and_control_characters(name: str, title: str) -> None:
    assert safe_title(name) == title


# --------------------------------------------------------------------------- loaders
def test_txt_form_feeds_become_pages() -> None:
    loaded = load_txt(b"eins\fzwei\f\f")
    assert [p.number for p in loaded.pages] == [1, 2, 3, 4]
    assert loaded.empty_pages == 2


def test_pdf_pages_are_extracted_in_order() -> None:
    loaded = load_pdf(
        make_pdf(["Erste Seite mit genug Text fuer den Test.", "Zweite Seite, ebenfalls."]),
        max_pages=10,
        ocr=None,
        min_chars=5,
    )
    assert [p.number for p in loaded.pages] == [1, 2]
    assert "Erste Seite" in loaded.pages[0].text
    assert loaded.ocr_pages == 0 and not loaded.ocr_missing


def test_page_limit() -> None:
    with pytest.raises(UploadError, match="too_many_pages"):
        load_pdf(make_pdf(["a"] * 5), max_pages=4, ocr=None, min_chars=0)


def test_encrypted_pdf_is_rejected() -> None:
    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter()
    for page in PdfReader(io.BytesIO(make_pdf(["geheim"]))).pages:
        writer.add_page(page)
    writer.encrypt(user_password="pw", owner_password="owner")
    buffer = io.BytesIO()
    writer.write(buffer)
    with pytest.raises(UploadError, match="encrypted"):
        load_pdf(buffer.getvalue(), max_pages=10, ocr=None, min_chars=0)


def test_truncated_pdf_is_unreadable() -> None:
    with pytest.raises(UploadError, match=r"unreadable_pdf|no_pages"):
        load_pdf(b"%PDF-1.7\n1 0 obj <<", max_pages=10, ocr=None, min_chars=0)


def test_pages_without_text_go_to_ocr() -> None:
    ocr = FakeOcr("Erkannter Text aus dem Scan")
    loaded = load_pdf(
        make_pdf(["Diese Seite hat eine Textebene mit Inhalt.", ""]),
        max_pages=10,
        ocr=ocr,
        min_chars=10,
    )
    assert ocr.requested == [1]
    assert loaded.pages[1].ocr and loaded.pages[1].text == "Erkannter Text aus dem Scan"
    assert loaded.ocr_pages == 1 and loaded.empty_pages == 0


def test_missing_ocr_is_reported_not_fatal() -> None:
    loaded = load_pdf(make_pdf(["", ""]), max_pages=10, ocr=FakeOcr(available=False), min_chars=10)
    assert loaded.ocr_missing and loaded.empty_pages == 2
