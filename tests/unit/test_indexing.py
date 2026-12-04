# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Chunking, BM25, the vector store and the metadata store (fake embeddings, no NLP)."""

from __future__ import annotations

import pytest
from conftest import FakeEmbedder

from jura_bot.indexing.bm25 import Bm25Index, tokenize
from jura_bot.indexing.chunking import chunk_pages
from jura_bot.indexing.vectorstore import ReindexRequiredError, StoredChunk, VectorStore
from jura_bot.privacy.types import PrivacyViolationError, PseudonymizedText, _mint
from jura_bot.storage.meta import DocumentRecord, MetaStore
from jura_bot.storage.paths import DataPaths

pytestmark = pytest.mark.unit

STATUTE = (
    "§ 1 Anwendungsbereich\nDieses Gesetz gilt für Verträge.\n"
    "§ 2 Pflichten\n(1) Der Verkäufer [PERSON_1] liefert die Sache.\n(2) Der Käufer zahlt.\n"
    "§ 3 Haftung\nWer vorsätzlich handelt, haftet nach § 823 BGB.\n"
)


def pt(text: str) -> PseudonymizedText:
    return _mint(text)  # test helper: pretend the text came from the pseudonymizer


# --------------------------------------------------------------------------- chunking
def test_chunks_are_slices_of_their_page_and_keep_page_numbers() -> None:
    pages = [(1, pt(STATUTE)), (3, pt("Zweite Seite. " * 40))]
    chunks = chunk_pages("doc1", pages, size=80, overlap=10)
    assert {c.page for c in chunks} == {1, 3}
    for chunk in chunks:
        source = STATUTE if chunk.page == 1 else "Zweite Seite. " * 40
        assert isinstance(chunk.text, PseudonymizedText)
        assert chunk.text.text in source
        assert len(chunk.text) <= 80
    assert next(c.chunk_id for c in chunks if c.page == 1) == "doc1:1:0"


def test_norms_start_new_chunks() -> None:
    chunks = chunk_pages("d", [(1, pt(STATUTE))], size=90, overlap=0)
    starts = [c.text.text.lstrip()[:3] for c in chunks]
    assert starts.count("§ 1") == 1 and "§ 2" in starts and "§ 3" in starts


def test_tokens_are_never_split() -> None:
    text = pt(" ".join(f"[PERSON_{i}] zahlt." for i in range(60)))
    for chunk in chunk_pages("d", [(1, text)], size=50, overlap=5):
        assert chunk.text.text.count("[") == chunk.text.text.count("]")


def test_raw_text_cannot_be_chunked() -> None:
    with pytest.raises(PrivacyViolationError):
        chunk_pages("d", [(1, "raw text")], size=100, overlap=0)  # type: ignore[list-item]


# --------------------------------------------------------------------------- bm25
def test_tokenizer_keeps_tokens_and_norms_whole() -> None:
    assert tokenize("[PERSON_12] verlangt nach §  823 BGB") == [
        "[person_12]",
        "verlangt",
        "nach",
        "§ 823",
        "bgb",
    ]


def test_bm25_ranks_matching_chunks_first() -> None:
    chunks = [
        StoredChunk("a", "d", 1, 0, "[PERSON_1] verlangt Schadensersatz nach § 823 BGB"),
        StoredChunk("b", "d", 1, 1, "Der Mietvertrag endet mit Ablauf des Monats"),
        StoredChunk("c", "d", 2, 0, "Die Kündigung bedarf der Schriftform"),
        StoredChunk("e", "d", 2, 1, "Zinsen werden ab Rechtshängigkeit geschuldet"),
    ]
    index = Bm25Index(chunks)
    assert index.search(pt("Schadensersatz § 823 [PERSON_1]"), 2)[0][0] == "a"
    assert index.search(pt("Kündigung"), 1)[0][0] == "c"
    with pytest.raises(PrivacyViolationError):
        index.search("Kündigung", 1)  # type: ignore[arg-type]


# --------------------------------------------------------------------------- vector store
def test_vector_store_add_search_delete(data: DataPaths) -> None:
    store = VectorStore(data.user("alice"), FakeEmbedder())
    chunks = chunk_pages("d1", [(1, pt(STATUTE))], size=90, overlap=0)
    chunks += chunk_pages("d2", [(1, pt("Mietrecht Kündigung Wohnung. " * 3))], size=200, overlap=0)
    store.add(chunks)
    assert store.count() == len(chunks)
    hits = store.search(pt("Kündigung Wohnung Mietrecht"), 2)
    assert hits[0].document_id == "d2"
    store.delete_document("d2")
    assert {c.document_id for c in store.stored_chunks()} == {"d1"}
    with pytest.raises(PrivacyViolationError):
        store.search("Kündigung", 1)  # type: ignore[arg-type]


def test_another_embedding_model_requires_reindex(data: DataPaths) -> None:
    VectorStore(data.user("alice"), FakeEmbedder("fake:v1")).add(
        chunk_pages("d", [(1, pt(STATUTE))], size=90, overlap=0)
    )
    store = VectorStore(data.user("alice"), FakeEmbedder("fake:v2"))
    assert store.stored_model == "fake:v1" and store.needs_reindex
    with pytest.raises(ReindexRequiredError):
        store.search(pt("Haftung"), 1)
    with pytest.raises(ReindexRequiredError):
        store.add(chunk_pages("e", [(1, pt("neu"))], size=90, overlap=0))
    chunks = chunk_pages("d", [(1, pt(STATUTE))], size=90, overlap=0)
    store.rebuild(chunks)
    assert store.stored_model == "fake:v2" and not store.needs_reindex
    assert store.count() == len(chunks)


def test_users_have_separate_stores(data: DataPaths) -> None:
    VectorStore(data.user("alice"), FakeEmbedder()).add(
        chunk_pages("d", [(1, pt(STATUTE))], size=90, overlap=0)
    )
    bob = VectorStore(data.user("bob"), FakeEmbedder())
    assert bob.count() == 0
    assert bob.search(pt("Haftung"), 3) == []


# --------------------------------------------------------------------------- meta store
def _record(document_id: str, content_hash: str = "h" * 64) -> DocumentRecord:
    return DocumentRecord(
        document_id=document_id,
        title="Urteil [PERSON_1]",
        kind="pdf",
        doc_type="judgment",
        valid_as_of="2024-03-01",
        version=1,
        supersedes=None,
        content_hash=content_hash,
        size_bytes=10,
        page_count=2,
        ocr_pages=0,
        empty_pages=0,
        chunk_count=3,
        languages="de",
        embedding_model="fake:v1",
        status="active",
        indexed_at="2026-12-04T10:00:00+00:00",
    )


def test_meta_store_roundtrip(data: DataPaths) -> None:
    meta = MetaStore(data.user("alice"))
    meta.add(_record("d1"))
    assert meta.get("d1") == _record("d1")
    assert meta.active_by_hash("h" * 64) == _record("d1")
    meta.mark_superseded("d1")
    assert meta.documents() == [] and meta.active_by_hash("h" * 64) is None
    assert len(meta.documents(include_superseded=True)) == 1
    meta.delete("d1")
    assert meta.get("d1") is None


def test_meta_store_rejects_unknown_document_type(data: DataPaths) -> None:
    import sqlite3
    from dataclasses import replace

    with pytest.raises(sqlite3.IntegrityError):
        MetaStore(data.user("alice")).add(replace(_record("d1"), doc_type="novel"))
