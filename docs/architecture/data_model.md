# Data Model and Isolation

```mermaid
erDiagram
  USER ||--o{ DOCUMENT : owns
  USER ||--|| WRAPPED_DEK : "has one"
  USER ||--o{ VAULT_ENTRY : "has (own vault)"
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
    string user_id FK
    string title "pseudonymized"
    string type "statute, judgment, contract, guideline, commentary"
    date valid_as_of
    string version
    string content_hash "SHA-256, dedup"
    int page_count
    datetime indexed_at
  }
  CHUNK {
    string chunk_id PK
    string document_id FK
    int page
    string text "pseudonymized only"
    vector embedding "bge-m3"
    string embedding_model_id
  }
  VAULT_ENTRY {
    string token PK "e.g. PERSON_3"
    string entity_type
    bytes encrypted_original "AES-GCM with user DEK"
    bytes nonce
  }
  WRAPPED_DEK {
    string user_id PK
    bytes wrapped_key "wrapped by KEK"
    string kek_version
    datetime created_at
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
    string model_id
    string prompt_version
    string document_ids "ids and versions, no content"
  }
```

Field lists are indicative; the authoritative schema will be defined by the numbered SQL migrations in `src/jura_bot/migrations/`. Exact column names: Open – see ROADMAP.

## Where the data lives

| Entity | Store | Location |
|---|---|---|
| USER | SQLite `users.db` | shared (cloud only; local mode has no login) |
| DOCUMENT | SQLite `meta.db` | `DATA_DIR/users/<user_id>/meta.db` |
| CHUNK | Chroma, **one collection per user** | `DATA_DIR/users/<user_id>/chroma/` |
| VAULT_ENTRY | SQLite `vault.db`, values encrypted | `DATA_DIR/users/<user_id>/vault.db` |
| WRAPPED_DEK | stored wrapped by the KEK, next to the user data | per-user directory |
| USAGE_RECORD | SQLite usage ledger | shared |
| AUDIT_EVENT | SQLite audit log, metadata only | shared |

The KEK itself is never stored with the data: Windows Credential Manager via `keyring` locally, Docker secret (or OpenBao/KMS) in the cloud.

## Isolation

- **Per-user directory:** `storage/paths.py` is the only place that resolves paths, so every read/write is scoped to `DATA_DIR/users/<user_id>/`.
- **Per-user collection:** each user has an own Chroma collection; retrieval never crosses users ([ADR-0006](adr/0006-chroma-collection-per-user.md)).
- **Per-user vault and key:** each vault is encrypted with that user's DEK. Re-identification only replaces tokens present in the current user's vault, so user B cannot re-identify user A's tokens ([ADR-0009](adr/0009-envelope-encryption-for-vault.md)).
- **No originals elsewhere:** chunks, document titles, usage and audit records contain pseudonymized text or metadata only; uploaded originals are discarded after ingestion.
- **Deletion:** deleting a user removes the directory, collection and vault; deleting the wrapped DEK crypto-shreds the vault, including copies in backups.
- **Re-index:** the embedding model id is stored per collection; a mismatch blocks queries until re-indexed.
