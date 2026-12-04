# Data Model and Isolation

```mermaid
erDiagram
  USER ||--o{ DOCUMENT : owns
  USER ||--|| WRAPPED_DEK : "has one"
  USER ||--o{ VAULT_ENTRY : "has (own vault)"
  USER ||--o{ ALWAYS_PSEUDONYMIZE : "keeps"
  USER ||--o{ USAGE_RECORD : incurs
  USER ||--o{ AUDIT_EVENT : triggers
  DOCUMENT ||--o{ CHUNK : "split into"
  WRAPPED_DEK ||--o{ VAULT_ENTRY : encrypts
  AUDIT_EVENT }o--o{ DOCUMENT : "based on"

  USER {
    string user_id PK
    string username
    string password_hash "argon2id"
    string role "admin or user"
    int failed_logins
    datetime locked_until
    float budget_limit
    datetime created_at
  }
  DOCUMENT {
    string document_id PK
    string title "pseudonymized"
    string kind "pdf or txt"
    string doc_type "statute, judgment, contract, guideline, commentary, other"
    date valid_as_of
    int version
    string supersedes FK "previous version"
    string content_hash "SHA-256 of the upload, dedup"
    int size_bytes
    int page_count
    int ocr_pages
    int empty_pages
    int chunk_count
    string languages "de, en or de+en"
    string embedding_model
    string status "active or superseded"
    datetime indexed_at
  }
  CHUNK {
    string chunk_id PK "document_id:page:index"
    string document_id FK
    int page
    int index "position within the page"
    string text "pseudonymized only"
    vector embedding "bge-m3"
  }
  VAULT_ENTRY {
    string token PK "e.g. PERSON_3"
    string entity_type "token prefix"
    bytes lookup_hash UK "HMAC of type + normalised original"
    bytes nonce
    bytes ciphertext "AES-256-GCM; AAD = user, token, key version"
    int key_version
    datetime created_at
  }
  ALWAYS_PSEUDONYMIZE {
    bytes lookup_hash PK
    string entity_type
    bytes nonce
    bytes ciphertext "the term, encrypted"
    int key_version
  }
  WRAPPED_DEK {
    string user_id PK
    int dek_version
    json wraps "one AES-GCM wrap per KEK id"
  }
  USAGE_RECORD {
    string request_id PK
    string user_id FK
    datetime timestamp
    string model_id
    string prompt_id
    string prompt_version
    string prompt_sha256
    int tokens_in
    int tokens_out
    float cost
    int latency_ms
  }
  AUDIT_EVENT {
    string event_id PK
    string user_id FK
    datetime timestamp
    string action
    string details "JSON: model_id, prompt_id, prompt_version, document_ids, counts, duration_ms, status"
  }
```

The authoritative schema is the numbered SQL migrations in `src/jura_bot/migrations/<database>/NNNN_*.sql` (vault and audit since PR 1a, `meta` since PR 1b; users and usage follow with their phases, so their field lists are still indicative). The embedding model is stored once per Chroma collection, not per chunk. Every database has a `schema_version` table; `storage/db.py` applies pending migrations in a transaction on open and refuses a database written by a newer version.

## Where the data lives

| Entity | Store | Location |
|---|---|---|
| USER | SQLite `users.db` | shared (cloud only; local mode has no login) |
| DOCUMENT | SQLite `meta.db` | `DATA_DIR/users/<user_id>/meta.db` |
| CHUNK | Chroma, **one collection per user** | `DATA_DIR/users/<user_id>/chroma/` |
| VAULT_ENTRY, ALWAYS_PSEUDONYMIZE | SQLite `vault.db`, values encrypted, mode 600 | `DATA_DIR/users/<user_id>/vault.db` |
| WRAPPED_DEK | JSON file wrapped by the KEK, mode 600 | `DATA_DIR/keys/<user_id>.dek` (outside the user folder, so data backups can exclude it) |
| USAGE_RECORD | SQLite usage ledger | shared |
| AUDIT_EVENT | SQLite audit log, metadata only (free text is rejected) | `DATA_DIR/audit.db` |

The KEK itself is never stored with the data: Windows Credential Manager via `keyring` locally, Docker secret (or OpenBao/KMS) in the cloud.

## Isolation

- **Per-user directory:** `storage/paths.py` is the only place that resolves paths, so every read/write is scoped to `DATA_DIR/users/<user_id>/`.
- **Per-user collection:** each user has an own Chroma collection; retrieval never crosses users ([ADR-0006](adr/0006-chroma-collection-per-user.md)).
- **Per-user vault and key:** each vault is encrypted with that user's DEK. Re-identification only replaces tokens present in the current user's vault, so user B cannot re-identify user A's tokens ([ADR-0009](adr/0009-envelope-encryption-for-vault.md)).
- **No originals elsewhere:** chunks, document titles, usage and audit records contain pseudonymized text or metadata only; uploaded originals are discarded after ingestion.
- **Deletion:** deleting a user removes the directory, collection and vault; deleting the wrapped DEK crypto-shreds the vault, including copies in data backups, as long as `keys/` is backed up separately with short retention ([key management](../security/key_management.md), rule 4).
- **Re-index:** the embedding model id is stored per collection; a mismatch blocks queries until `jura-bot reindex` re-embeds the stored pseudonymized chunks (ADR-0021).
- **Versions:** uploading with `replaces=<id>` indexes a new version, deletes the old chunks and keeps the old row as `superseded`; an identical upload (same SHA-256) is not indexed twice.
