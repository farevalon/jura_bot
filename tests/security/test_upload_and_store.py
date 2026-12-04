# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Upload hardening, the embedded vector store (#19) and per-user isolation."""

from __future__ import annotations

import inspect
from pathlib import Path

import chromadb
import pytest
from conftest import FakeEmbedder, make_pdf

from jura_bot.indexing import vectorstore
from jura_bot.indexing.chunking import chunk_pages
from jura_bot.indexing.vectorstore import VectorStore, chroma_settings
from jura_bot.ingestion.loaders import load_pdf
from jura_bot.ingestion.validate import UploadError, validate_upload
from jura_bot.privacy.types import _mint
from jura_bot.storage.paths import DataPaths

pytestmark = pytest.mark.security
MB = 1024 * 1024


@pytest.mark.req("REQ-SEC-002")
def test_upload_name_is_never_used_as_a_path(data: DataPaths) -> None:
    upload = validate_upload("../../../outside.txt", b"harmless text", max_bytes=MB)
    assert upload.title == "outside"
    assert "/" not in upload.title and "\\" not in upload.title


@pytest.mark.parametrize(
    "payload",
    [
        b"%PDF-1.7\n" + b"0" * 64,  # header only
        b"%PDF-1.7\n1 0 obj << /Type /Pages /Count 99999999 /Kids [] >> endobj\ntrailer << >>",
        b"%PDF-" + bytes(range(256)) * 4,  # garbage
    ],
)
def test_malformed_pdfs_are_rejected_cleanly(payload: bytes) -> None:
    upload = validate_upload("x.pdf", payload, max_bytes=MB)
    with pytest.raises(UploadError):
        load_pdf(upload.data, max_pages=1000, ocr=None, min_chars=0)


def test_page_bomb_stops_before_extraction() -> None:
    with pytest.raises(UploadError, match="too_many_pages"):
        load_pdf(make_pdf([""] * 30), max_pages=20, ocr=None, min_chars=0)


def test_upload_error_messages_carry_no_content() -> None:
    secret = b"Herr Mustermann, geboren am 1.2.1980"
    with pytest.raises(UploadError) as info:
        validate_upload("akte.pdf", secret, max_bytes=MB)
    assert "Mustermann" not in str(info.value) and "akte" not in str(info.value)


# --------------------------------------------------------------------------- #19
@pytest.mark.req("REQ-SEC-002")
def test_vector_store_is_embedded_without_server_or_telemetry(data: DataPaths) -> None:
    source = inspect.getsource(vectorstore)
    assert "PersistentClient" in source
    assert "HttpClient" not in source and "AsyncHttpClient" not in source
    settings = chroma_settings()
    assert settings.anonymized_telemetry is False
    assert settings.is_persistent is True and settings.allow_reset is False
    store = VectorStore(data.user("alice"), FakeEmbedder())
    assert isinstance(store._client, chromadb.api.client.Client)
    assert Path(data.user("alice").chroma_dir).is_dir()


@pytest.mark.req("REQ-SEC-002")
def test_each_user_has_an_own_store_directory(data: DataPaths) -> None:
    alice, bob = data.user("alice"), data.user("bob")
    assert alice.chroma_dir != bob.chroma_dir
    VectorStore(alice, FakeEmbedder()).add(
        chunk_pages(
            "d", [(1, _mint("Vertrag zwischen [PERSON_1] und [ORG_1]."))], size=100, overlap=0
        )
    )
    bob_store = VectorStore(bob, FakeEmbedder())
    assert bob_store.count() == 0
    assert list(bob_store.stored_chunks()) == []
