-- SPDX-FileCopyrightText: 2026 The jura_bot contributors
-- SPDX-License-Identifier: EUPL-1.2
-- Token and cost ledger (DATA_DIR/usage.db). Metadata only: no prompt or answer text.
CREATE TABLE usage_records (
    request_id     TEXT PRIMARY KEY,
    timestamp      TEXT NOT NULL,
    user_id        TEXT NOT NULL,
    purpose        TEXT NOT NULL,
    model_id       TEXT NOT NULL,
    prompt_id      TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    prompt_sha256  TEXT NOT NULL,
    tokens_in      INTEGER NOT NULL,
    tokens_out     INTEGER NOT NULL,
    cost           REAL NOT NULL,
    latency_ms     INTEGER NOT NULL,
    status         TEXT NOT NULL
);
CREATE INDEX usage_user_time ON usage_records (user_id, timestamp)
