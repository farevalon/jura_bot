# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Metadata-only audit log (``DATA_DIR/audit.db``).

Records *who did what with which model and prompt version, based on which documents*:
ids, versions and counts only, never text (CLAUDE.md invariant 4). Values are validated:
free text is rejected, not truncated.
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import UTC, datetime
from typing import Any

from jura_bot.storage.db import connect
from jura_bot.storage.paths import USER_ID_PATTERN, DataPaths

ALLOWED_DETAILS = frozenset(
    {"model_id", "prompt_id", "prompt_version", "document_ids", "counts", "duration_ms", "status"}
)
_ID_LIKE = re.compile(r"^[A-Za-z0-9._:/@+-]{1,128}$")
_ACTION = re.compile(r"^[a-z0-9_.]{1,64}$")


class AuditContentError(ValueError):
    """An audit record would contain something other than ids, versions or counts."""


def _check(key: str, value: Any) -> None:
    ok = (
        (isinstance(value, str) and bool(_ID_LIKE.match(value)))
        or (isinstance(value, int | float) and not isinstance(value, bool))
        or (
            key == "document_ids"
            and isinstance(value, list)
            and all(isinstance(v, str) and _ID_LIKE.match(v) for v in value)
        )
        or (
            key == "counts"
            and isinstance(value, dict)
            and all(_ID_LIKE.match(k) and isinstance(v, int) for k, v in value.items())
        )
    )
    if not ok:
        raise AuditContentError(f"audit detail {key!r} must be an id, version or count")


class AuditLog:
    def __init__(self, data: DataPaths) -> None:
        self._path = data.audit_db

    def record(self, user_id: str, action: str, **details: Any) -> str:
        if not USER_ID_PATTERN.fullmatch(user_id) or not _ACTION.match(action):
            raise AuditContentError("invalid user id or action name")
        unknown = set(details) - ALLOWED_DETAILS
        if unknown:
            raise AuditContentError(f"audit details not allowed: {sorted(unknown)}")
        for key, value in details.items():
            _check(key, value)
        event_id = uuid.uuid4().hex
        with connect(self._path, "audit") as conn:
            conn.execute(
                "INSERT INTO audit_events VALUES (?, ?, ?, ?, ?)",
                (
                    event_id,
                    datetime.now(UTC).isoformat(timespec="seconds"),
                    user_id,
                    action,
                    json.dumps(details, sort_keys=True),
                ),
            )
        return event_id

    def events(self, user_id: str) -> list[dict[str, Any]]:
        with connect(self._path, "audit") as conn:
            rows = conn.execute(
                "SELECT event_id, timestamp, action, details FROM audit_events "
                "WHERE user_id = ? ORDER BY timestamp",
                (user_id,),
            ).fetchall()
        return [
            {"event_id": e, "timestamp": t, "action": a, **json.loads(d)} for e, t, a, d in rows
        ]
