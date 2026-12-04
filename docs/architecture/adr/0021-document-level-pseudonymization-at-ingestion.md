---
status: approved
---

# 0021 – Pseudonymize whole documents at ingestion and re-index from pseudonymized chunks

## Status

Accepted.

## Date

2026-12-04

## Context

PR 1b builds ingestion: upload → text → pseudonymization → chunks → embeddings → vector store (ADR-0004). Several choices decide whether originals can leak and whether tokens stay consistent:

- **Unit of pseudonymization.** Pseudonymizing page by page loses document-level propagation (ADR-0019): a surname alone on page 7 would not get the token of the full name on page 1, because aliases are built within one text.
- **Unit of chunking.** Citations need exactly one page per chunk (ADR-0007).
- **Model changes.** Vectors of two embedding models must never be mixed, and the originals are discarded after ingestion, so they cannot be re-read.
- **Upload handling.** File names and bytes are untrusted input (threat model).

## Decision

1. **Validate before parsing.** Type by magic bytes, size limit (default 50 MB), page limit checked before text extraction (default 1000), encrypted PDFs refused. The file name is never a path; only its stem is used, as a title that is pseudonymized before it is stored.
2. **Pseudonymize the whole document in one pass.** Pages are joined with a separator that contains U+2063 (an invisible format character). `_trim` in the pseudonymizer cuts every detected span at a format character, so no entity can run across a page break. The result is split back into pages; if the count ever differs, the pages are pseudonymized one by one (safe, less consistent). Very long documents are processed in windows of about 200,000 characters; originals already in the vault still propagate across windows.
3. **Pseudonymize the title after the body**, so names found in the text are also replaced in the title.
4. **Chunk per page** with legal separators (§, Art., numbered paragraphs, then blank lines, lines, sentences). Each chunk is a slice of its pseudonymized page and stays `PseudonymizedText`.
5. **Pin the embedding model** in the collection metadata. A different model blocks writes and queries (`ReindexRequiredError`) until `jura-bot reindex` re-embeds the **stored pseudonymized chunks**. They pass through the pseudonymizer again first: idempotent for tokens, and anything an improved detector now finds is replaced.
6. **Deduplicate and version** by the SHA-256 of the uploaded bytes: an identical upload returns the existing document; `replaces=<id>` indexes a new version, deletes the old chunks and keeps the old metadata row as `superseded`.
7. **Fail closed** with a reason code and no content: unsupported language, no text (and whether OCR was missing), invalid upload.
8. **Embedded Chroma only, telemetry off** (`PersistentClient`, `anonymized_telemetry=False`), one store per user directory (ADR-0006, issue #19).
9. **BM25 in memory**, built from the stored chunks and rebuilt after changes; nothing extra on disk.

## Consequences

- Positive: one person keeps one token across the whole document; originals are never needed after ingestion, even for a model change.
- Positive: every failure has a reason code that the UI can explain without showing content.
- Negative: the content hash of the original file is stored. Anyone who has the same file can confirm that it was uploaded (risk R17, accepted: the hash is per user and is deleted with the document).
- Negative: OCR errors produce misspelled names that propagation does not recognise (risk R16).
- Negative: re-indexing runs the pseudonymizer over every chunk, so it takes minutes for large collections.

## Alternatives considered

- **Pseudonymize page by page:** simpler, but breaks propagation across pages; rejected (kept only as the fallback).
- **Pseudonymize chunks:** worse still, and the overlap would pseudonymize text twice.
- **Keep the original text encrypted for re-indexing:** a second store of originals to protect; rejected, the pseudonymized chunks are enough.
- **Chunks across pages:** better context for long paragraphs, but a citation could not name one page; rejected.

## Links

- [ADR-0004](0004-pseudonymize-before-embedding-and-llm.md), [ADR-0006](0006-chroma-collection-per-user.md), [ADR-0007](0007-hybrid-retrieval-and-code-verified-citations.md), [ADR-0019](0019-multinational-name-detection.md)
- `src/jura_bot/pipeline.py`, `src/jura_bot/ingestion/`, `src/jura_bot/indexing/`
- Tests: `tests/unit/test_pipeline.py`, `tests/privacy/test_ingestion_privacy.py`, `tests/security/test_upload_and_store.py`
