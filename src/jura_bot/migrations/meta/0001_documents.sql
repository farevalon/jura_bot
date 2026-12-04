-- SPDX-FileCopyrightText: 2026 The jura_bot contributors
-- SPDX-License-Identifier: EUPL-1.2
-- Document metadata of one user (users/<user_id>/meta.db). The title is pseudonymized.
-- content_hash is the SHA-256 of the uploaded bytes (deduplication and audit).
CREATE TABLE documents (
    document_id     TEXT PRIMARY KEY,
    title           TEXT NOT NULL,
    kind            TEXT NOT NULL CHECK (kind IN ('pdf', 'txt')),
    doc_type        TEXT CHECK (doc_type IN ('statute', 'judgment', 'contract', 'guideline', 'commentary', 'other')),
    valid_as_of     TEXT,
    version         INTEGER NOT NULL DEFAULT 1,
    supersedes      TEXT REFERENCES documents (document_id) ON DELETE SET NULL,
    content_hash    TEXT NOT NULL,
    size_bytes      INTEGER NOT NULL,
    page_count      INTEGER NOT NULL,
    ocr_pages       INTEGER NOT NULL DEFAULT 0,
    empty_pages     INTEGER NOT NULL DEFAULT 0,
    chunk_count     INTEGER NOT NULL,
    languages       TEXT NOT NULL,
    embedding_model TEXT NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('active', 'superseded')),
    indexed_at      TEXT NOT NULL
);
CREATE INDEX documents_content_hash ON documents (content_hash);
CREATE INDEX documents_status ON documents (status)
