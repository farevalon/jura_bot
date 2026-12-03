-- SPDX-FileCopyrightText: 2026 The jura_bot contributors
-- SPDX-License-Identifier: EUPL-1.2
-- Per-user vault (ADR-0009). Originals are stored ONLY as AES-256-GCM ciphertext.
-- lookup_hash = HMAC-SHA256(lookup key derived from the DEK, entity type + normalised
-- original): finds an existing token without decrypting anything.
-- AAD of every ciphertext = user_id | token (or "always") | key_version, so a row copied
-- to another user, token or key version fails to decrypt.
CREATE TABLE vault_entries (
    token        TEXT PRIMARY KEY,         -- e.g. PERSON_3 (shown as [PERSON_3])
    entity_type  TEXT NOT NULL,            -- token prefix, e.g. PERSON
    lookup_hash  BLOB NOT NULL UNIQUE,
    nonce        BLOB NOT NULL,
    ciphertext   BLOB NOT NULL,
    key_version  INTEGER NOT NULL,
    created_at   TEXT NOT NULL
);
CREATE TABLE token_counters (
    entity_type  TEXT PRIMARY KEY,
    last_number  INTEGER NOT NULL
);
-- Terms the user always wants pseudonymized (e.g. names the detectors miss).
CREATE TABLE always_pseudonymize (
    lookup_hash  BLOB PRIMARY KEY,
    entity_type  TEXT NOT NULL,
    nonce        BLOB NOT NULL,
    ciphertext   BLOB NOT NULL,
    key_version  INTEGER NOT NULL,
    created_at   TEXT NOT NULL
);
