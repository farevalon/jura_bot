-- SPDX-FileCopyrightText: 2026 The jura_bot contributors
-- SPDX-License-Identifier: EUPL-1.2
-- Metadata-only audit log: ids, versions and counts, never content.
CREATE TABLE audit_events (
    event_id   TEXT PRIMARY KEY,
    timestamp  TEXT NOT NULL,  -- UTC, ISO 8601
    user_id    TEXT NOT NULL,
    action     TEXT NOT NULL,  -- e.g. assessment.created, document.deleted
    details    TEXT NOT NULL   -- JSON with allow-listed keys only (storage/audit.py)
);
CREATE INDEX audit_events_user ON audit_events (user_id, timestamp);
