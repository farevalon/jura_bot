# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Usage ledger (``usage.db``): one row per model call, metadata only.

Locally the cost is 0; OpenRouter prices follow in phase 3.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from jura_bot.storage.db import connect
from jura_bot.storage.paths import DataPaths


@dataclass(frozen=True)
class Usage:
    model_id: str
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: int = 0
    cost: float = 0.0


class UsageLedger:
    def __init__(self, data: DataPaths) -> None:
        self._path = data.usage_db

    def record(
        self,
        user_id: str,
        *,
        purpose: str,
        usage: Usage,
        prompt_id: str,
        prompt_version: str,
        prompt_sha256: str,
        status: str = "ok",
    ) -> str:
        request_id = uuid.uuid4().hex
        with connect(self._path, "usage") as conn:
            conn.execute(
                "INSERT INTO usage_records VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    request_id,
                    datetime.now(UTC).isoformat(timespec="seconds"),
                    user_id,
                    purpose,
                    usage.model_id,
                    prompt_id,
                    prompt_version,
                    prompt_sha256,
                    usage.tokens_in,
                    usage.tokens_out,
                    usage.cost,
                    usage.latency_ms,
                    status,
                ),
            )
        return request_id

    def records(self, user_id: str) -> list[dict[str, Any]]:
        with connect(self._path, "usage") as conn:
            conn.row_factory = _dict_row
            return list(
                conn.execute(
                    "SELECT * FROM usage_records WHERE user_id = ? ORDER BY timestamp, request_id",
                    (user_id,),
                )
            )


def _dict_row(cursor: Any, row: tuple[Any, ...]) -> dict[str, Any]:
    return {col[0]: value for col, value in zip(cursor.description, row, strict=True)}
