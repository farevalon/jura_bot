# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Document metadata of one user (``meta.db``). Titles are pseudonymized."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Literal

from jura_bot.storage.db import connect
from jura_bot.storage.paths import UserPaths

DOC_TYPES = ("statute", "judgment", "contract", "guideline", "commentary", "other")
Status = Literal["active", "superseded"]


@dataclass(frozen=True)
class DocumentRecord:
    document_id: str
    title: str = field(repr=False)  # pseudonymized text, re-identified only for display
    kind: str
    doc_type: str | None
    valid_as_of: str | None
    version: int
    supersedes: str | None
    content_hash: str
    size_bytes: int
    page_count: int
    ocr_pages: int
    empty_pages: int
    chunk_count: int
    languages: str
    embedding_model: str
    status: Status
    indexed_at: str


_COLUMNS = tuple(DocumentRecord.__dataclass_fields__)


class MetaStore:
    def __init__(self, paths: UserPaths) -> None:
        self._path = paths.meta_db

    def add(self, record: DocumentRecord) -> None:
        placeholders = ", ".join("?" for _ in _COLUMNS)
        with connect(self._path, "meta") as conn:
            conn.execute(
                f"INSERT INTO documents ({', '.join(_COLUMNS)}) VALUES ({placeholders})",  # noqa: S608  # nosec B608 - fixed column names
                tuple(asdict(record).values()),
            )

    def get(self, document_id: str) -> DocumentRecord | None:
        rows = self._select("WHERE document_id = ?", (document_id,))
        return rows[0] if rows else None

    def documents(self, *, include_superseded: bool = False) -> list[DocumentRecord]:
        if include_superseded:
            return self._select("ORDER BY indexed_at, document_id", ())
        return self._select("WHERE status = 'active' ORDER BY indexed_at, document_id", ())

    def active_by_hash(self, content_hash: str) -> DocumentRecord | None:
        rows = self._select("WHERE content_hash = ? AND status = 'active'", (content_hash,))
        return rows[0] if rows else None

    def mark_superseded(self, document_id: str) -> None:
        with connect(self._path, "meta") as conn:
            conn.execute(
                "UPDATE documents SET status = 'superseded' WHERE document_id = ?", (document_id,)
            )

    def set_embedding_model(self, model_id: str) -> None:
        with connect(self._path, "meta") as conn:
            conn.execute("UPDATE documents SET embedding_model = ?", (model_id,))

    def delete(self, document_id: str) -> None:
        with connect(self._path, "meta") as conn:
            conn.execute("DELETE FROM documents WHERE document_id = ?", (document_id,))

    def _select(self, clause: str, params: tuple[object, ...]) -> list[DocumentRecord]:
        with connect(self._path, "meta") as conn:
            rows = conn.execute(
                f"SELECT {', '.join(_COLUMNS)} FROM documents {clause}",  # noqa: S608  # nosec B608 - fixed clauses
                params,
            ).fetchall()
        return [DocumentRecord(*row) for row in rows]
