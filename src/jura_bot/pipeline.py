# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""The facade used by the CLI and the UI: ``Pipeline(settings, user_id)``.

Ingestion (arc42 §6): validate -> deduplicate -> extract text (OCR per page if needed)
-> **pseudonymize the whole document** -> chunk -> embed -> store; then metadata and a
metadata-only audit record. The uploaded bytes, the extracted text and the original
file name are never stored, embedded or logged (ADR-0004, data_model.md).

The assessment (``assess``, PR 1c) runs every model call through the
``PseudonymizationGuard``, whatever model is configured or injected.
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from functools import cached_property
from typing import TYPE_CHECKING, Literal, LiteralString

from jura_bot.config import Settings
from jura_bot.indexing.bm25 import Bm25Index
from jura_bot.indexing.chunking import Chunk, chunk_pages
from jura_bot.indexing.embeddings import OllamaEmbedder
from jura_bot.indexing.vectorstore import VectorStore
from jura_bot.ingestion.loaders import PageText, load
from jura_bot.ingestion.ocr import TesseractOcr
from jura_bot.ingestion.validate import validate_upload
from jura_bot.interfaces import ChatModel, Embedder, OcrEngine, RecognizerPack
from jura_bot.llm.client import GuardedChatModel, chat_model
from jura_bot.llm.guard import PseudonymizationGuard
from jura_bot.llm.usage import UsageLedger
from jura_bot.log import get_logger
from jura_bot.privacy.keys import FileKekProvider, KeyManager, KeyringKekProvider
from jura_bot.privacy.pseudonymizer import (
    Pseudonymizer,
    UnsupportedLanguageError,
    detect_languages,
)
from jura_bot.privacy.types import PseudonymizedText
from jura_bot.privacy.vault import Vault
from jura_bot.storage.audit import AuditLog
from jura_bot.storage.meta import DOC_TYPES, DocumentRecord, MetaStore
from jura_bot.storage.paths import LOCAL_USER, DataPaths

if TYPE_CHECKING:
    from jura_bot.rag.schemas import AssessmentResult

log = get_logger(__name__)

# Joins the pages of a document so that it is pseudonymized in one pass (names found on
# page 1 are also replaced when only the surname appears on page 7). U+2063 is neither a
# letter nor whitespace, so no name pattern can run across a page break.
PAGE_BREAK: LiteralString = "\n\n⁣\n\n"
WINDOW_CHARS = 200_000  # pages are pseudonymized in windows of about this size
LANGUAGE_SAMPLE_CHARS = 20_000


class IngestError(RuntimeError):
    """The document could not be indexed. ``code`` says why; the message has no content."""

    def __init__(self, code: str) -> None:
        super().__init__(f"document not indexed: {code}")
        self.code = code


@dataclass(frozen=True)
class IngestResult:
    document_id: str
    status: Literal["indexed", "duplicate"]
    version: int
    pages: int
    chunks: int
    ocr_pages: int = 0
    empty_pages: int = 0
    ocr_missing: bool = False
    languages: tuple[str, ...] = ()
    duration_ms: int = 0


def key_manager(settings: Settings) -> KeyManager:
    """KEK from a secret file in the cloud (or when configured), else the OS keyring."""
    data = DataPaths(settings.data_dir)
    if settings.kek_file is not None:
        return KeyManager(data, FileKekProvider(settings.kek_file))
    return KeyManager(data, KeyringKekProvider())


class Pipeline:
    def __init__(
        self,
        settings: Settings,
        user_id: str = LOCAL_USER,
        *,
        keys: KeyManager | None = None,
        embedder: Embedder | None = None,
        ocr: OcrEngine | None = None,
        packs: Sequence[RecognizerPack] | None = None,
        llm: ChatModel | None = None,
    ) -> None:
        self.settings = settings
        self.user_id = user_id
        self._data = DataPaths(settings.data_dir)
        self._paths = self._data.user(user_id)  # validates the user id
        self._keys = keys or key_manager(settings)
        self._embedder = embedder or OllamaEmbedder(
            settings.ollama_base_url,
            settings.embedding_model,
            batch_size=settings.embedding_batch_size,
        )
        self._ocr = ocr or TesseractOcr(
            languages=settings.ocr_languages,
            dpi=settings.ocr_dpi,
            tesseract_cmd=settings.tesseract_cmd,
        )
        self._packs = packs
        self._llm = llm
        self._bm25: Bm25Index | None = None
        self.meta = MetaStore(self._paths)
        self.audit = AuditLog(self._data)
        self.usage = UsageLedger(self._data)

    def __repr__(self) -> str:
        return f"Pipeline(user_id={self.user_id!r}, mode={self.settings.mode!r})"

    @cached_property
    def vault(self) -> Vault:
        return Vault(self._paths, self._keys)

    @cached_property
    def pseudonymizer(self) -> Pseudonymizer:
        return Pseudonymizer(self.vault, self._packs)

    @cached_property
    def store(self) -> VectorStore:
        return VectorStore(self._paths, self._embedder)

    # ------------------------------------------------------------------ assess
    def assess(
        self,
        inquiry: str,
        *,
        model_id: str | None = None,
        language: Literal["de", "en"] | None = None,
    ) -> AssessmentResult:
        """Structured assessment from the user's documents, re-identified for the owner."""
        from jura_bot.rag.assessment import Assessor
        from jura_bot.rag.retrieval import CrossEncoderReranker

        raw = self._llm if self._llm is not None and model_id is None else None
        model = raw or chat_model(self.settings, model_id)
        guarded = GuardedChatModel(model, PseudonymizationGuard(self.pseudonymizer))
        reranker = (
            CrossEncoderReranker(
                self.settings.reranker_model, local_files_only=self.settings.mode == "local"
            )
            if self.settings.use_reranker
            else None
        )
        return Assessor(self, guarded, usage=self.usage, reranker=reranker).assess(
            inquiry, language=language
        )

    # ------------------------------------------------------------------ ingest
    def ingest(
        self,
        name: str,
        data: bytes,
        *,
        doc_type: str | None = None,
        valid_as_of: str | None = None,
        replaces: str | None = None,
    ) -> IngestResult:
        started = time.perf_counter()
        if doc_type is not None and doc_type not in DOC_TYPES:
            raise ValueError(f"doc_type must be one of {DOC_TYPES}")
        if valid_as_of is not None:
            valid_as_of = date.fromisoformat(valid_as_of).isoformat()
        upload = validate_upload(name, data, max_bytes=self.settings.max_upload_mb * 1024 * 1024)

        previous = None
        if replaces is not None:
            previous = self.meta.get(replaces)
            if previous is None or previous.status != "active":
                raise IngestError("unknown_document")

        duplicate = self.meta.active_by_hash(upload.sha256)
        if duplicate is not None:
            self._audit("document.ingest", [duplicate.document_id], {}, started, "duplicate")
            return IngestResult(
                duplicate.document_id,
                "duplicate",
                duplicate.version,
                duplicate.page_count,
                duplicate.chunk_count,
            )

        loaded = load(
            upload,
            max_pages=self.settings.max_pages,
            ocr=self._ocr,
            min_chars=self.settings.ocr_min_chars,
        )
        text_pages = [p for p in loaded.pages if p.text.strip()]
        if not text_pages:
            raise IngestError("no_text_ocr_unavailable" if loaded.ocr_missing else "no_text")
        try:
            sample = " ".join(p.text for p in text_pages)[:LANGUAGE_SAMPLE_CHARS]
            languages = detect_languages(sample)
        except UnsupportedLanguageError as exc:
            raise IngestError("unsupported_language") from exc

        pages = self._pseudonymize_pages(text_pages, languages)
        # After the body: names already found in it are then also replaced in the title.
        title = self.pseudonymizer.pseudonymize(upload.title, languages)

        document_id = uuid.uuid4().hex
        chunks = chunk_pages(
            document_id,
            pages,
            size=self.settings.chunk_size,
            overlap=self.settings.chunk_overlap,
        )
        try:
            self.store.add(chunks)
        except Exception:
            self.store.delete_document(document_id)
            raise

        record = DocumentRecord(
            document_id=document_id,
            title=title.text,
            kind=upload.kind,
            doc_type=doc_type,
            valid_as_of=valid_as_of,
            version=previous.version + 1 if previous else 1,
            supersedes=previous.document_id if previous else None,
            content_hash=upload.sha256,
            size_bytes=upload.size,
            page_count=len(loaded.pages),
            ocr_pages=loaded.ocr_pages,
            empty_pages=loaded.empty_pages,
            chunk_count=len(chunks),
            languages="+".join(languages),
            embedding_model=self._embedder.model_id,
            status="active",
            indexed_at=datetime.now(UTC).isoformat(timespec="seconds"),
        )
        self.meta.add(record)
        document_ids = [document_id]
        if previous is not None:
            self.store.delete_document(previous.document_id)
            self.meta.mark_superseded(previous.document_id)
            document_ids.append(previous.document_id)
        self._bm25 = None

        counts = {
            "pages": record.page_count,
            "chunks": record.chunk_count,
            "ocr_pages": record.ocr_pages,
            "empty_pages": record.empty_pages,
        }
        duration_ms = self._audit("document.ingest", document_ids, counts, started, "indexed")
        log.info(
            "document.indexed",
            extra={
                "document_id": document_id,
                "pages": record.page_count,
                "chunks": record.chunk_count,
                "duration_ms": duration_ms,
            },
        )
        return IngestResult(
            document_id,
            "indexed",
            record.version,
            record.page_count,
            record.chunk_count,
            record.ocr_pages,
            record.empty_pages,
            loaded.ocr_missing,
            languages,
            duration_ms,
        )

    def _pseudonymize_pages(
        self, pages: list[PageText], languages: tuple[str, ...]
    ) -> list[tuple[int, PseudonymizedText]]:
        result: list[tuple[int, PseudonymizedText]] = []
        for window in _windows(pages, WINDOW_CHARS):
            joined = PAGE_BREAK.join(p.text for p in window)
            parts = self.pseudonymizer.pseudonymize(joined, languages).split(PAGE_BREAK)
            if len(parts) != len(window):  # a detected span ran across a page break
                parts = [self.pseudonymizer.pseudonymize(p.text, languages) for p in window]
            result.extend((p.number, part) for p, part in zip(window, parts, strict=True))
        return result

    # ------------------------------------------------------------------ documents
    def documents(self, *, include_superseded: bool = False) -> list[DocumentRecord]:
        return self.meta.documents(include_superseded=include_superseded)

    def display_title(self, record: DocumentRecord) -> str:
        """The title with originals restored: for the owning user's screen only."""
        return self.vault.reidentify(record.title)

    def delete_document(self, document_id: str) -> bool:
        started = time.perf_counter()
        record = self.meta.get(document_id)
        if record is None:
            return False
        self.store.delete_document(document_id)
        self.meta.delete(document_id)
        self._bm25 = None
        self._audit("document.delete", [document_id], {}, started, "deleted")
        log.info("document.deleted", extra={"document_id": document_id})
        return True

    # ------------------------------------------------------------------ index
    @property
    def needs_reindex(self) -> bool:
        return self.store.needs_reindex

    def reindex(self) -> int:
        """Re-embed every chunk with the configured model; returns the number of chunks.

        The stored chunks pass through the pseudonymizer again. That is idempotent for
        tokens, and it replaces anything a detector improvement now finds.
        """
        started = time.perf_counter()
        languages = {
            r.document_id: tuple(r.languages.split("+"))
            for r in self.meta.documents(include_superseded=True)
        }
        chunks: list[Chunk] = []
        for stored in self.store.stored_chunks():
            text = self.pseudonymizer.pseudonymize(stored.text, languages.get(stored.document_id))
            chunks.append(
                Chunk(stored.chunk_id, stored.document_id, stored.page, stored.index, text)
            )
        self.store.rebuild(chunks)
        self.meta.set_embedding_model(self._embedder.model_id)
        self._bm25 = None
        self._audit(
            "index.rebuild",
            [],
            {"chunks": len(chunks)},
            started,
            "rebuilt",
            model_id=self._embedder.model_id,
        )
        return len(chunks)

    def bm25(self) -> Bm25Index:
        if self._bm25 is None:
            self._bm25 = Bm25Index(self.store.stored_chunks())
        return self._bm25

    # ------------------------------------------------------------------ helpers
    def _audit(
        self,
        action: str,
        document_ids: list[str],
        counts: dict[str, int],
        started: float,
        status: str,
        **extra: str,
    ) -> int:
        duration_ms = int((time.perf_counter() - started) * 1000)
        self.audit.record(
            self.user_id,
            action,
            document_ids=document_ids,
            counts=counts,
            duration_ms=duration_ms,
            status=status,
            **extra,
        )
        return duration_ms


def _windows(pages: list[PageText], limit: int) -> list[list[PageText]]:
    windows: list[list[PageText]] = []
    current: list[PageText] = []
    size = 0
    for page in pages:
        if current and size + len(page.text) > limit:
            windows.append(current)
            current, size = [], 0
        current.append(page)
        size += len(page.text)
    if current:
        windows.append(current)
    return windows
