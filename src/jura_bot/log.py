# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Logging without content (CLAUDE.md invariant 4).

Logs carry **event names, ids, counts and timings only**, never text, names, file names
or answers. :class:`ContentFilter` enforces this on every record:

* the message must be a fixed event name; ``%``-arguments are dropped, never interpolated;
* only allow-listed ``extra`` fields survive, and only with id-like or numeric values;
* exception messages are replaced by the exception type (messages may quote content).

Usage::

    log = get_logger(__name__)
    log.info("document.indexed", extra={"document_id": doc_id, "pages": 12, "duration_ms": 840})
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

ALLOWED_FIELDS = frozenset(
    {
        "user_id",
        "document_id",
        "request_id",
        "event_id",
        "model_id",
        "prompt_id",
        "prompt_version",
        "status",
        "language",
        "count",
        "pages",
        "chunks",
        "entities",
        "duration_ms",
        "tokens_in",
        "tokens_out",
        "error_type",
    }
)
_ID_LIKE = re.compile(r"^[A-Za-z0-9._:/@+-]{1,128}$")
_EVENT_NAME = re.compile(r"^[a-z0-9_.]{1,80}$")
_STANDARD_ATTRS = frozenset(vars(logging.makeLogRecord({})).keys()) | {"message", "asctime"}


def _safe(value: Any) -> Any:
    if isinstance(value, bool | int | float) or value is None:
        return value
    if isinstance(value, str) and _ID_LIKE.match(value):
        return value
    if isinstance(value, dict) and all(isinstance(k, str) and _ID_LIKE.match(k) for k in value):
        return {k: v for k, v in value.items() if isinstance(v, int | float)}
    return "[redacted]"


class ContentFilter(logging.Filter):
    """Strip anything that could carry document content from a log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        if record.args:
            record.args = ()
        if not isinstance(record.msg, str) or not _EVENT_NAME.match(record.msg):
            record.msg = "event.redacted"
        if record.exc_info and record.exc_info[0] is not None:
            record.error_type = record.exc_info[0].__name__
            record.exc_info = None
            record.exc_text = None
        record.stack_info = None
        for key in list(vars(record)):
            if key in _STANDARD_ATTRS:
                continue
            if key not in ALLOWED_FIELDS:
                delattr(record, key)
            else:
                setattr(record, key, _safe(getattr(record, key)))
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }
        payload.update({k: v for k, v in vars(record).items() if k in ALLOWED_FIELDS})
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: str = "INFO") -> None:
    """Install the JSON handler with the content filter on the ``jura_bot`` logger."""
    logger = logging.getLogger("jura_bot")
    logger.setLevel(level)
    if not any(isinstance(f, ContentFilter) for h in logger.handlers for f in h.filters):
        handler = logging.StreamHandler()
        handler.addFilter(ContentFilter())
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
    logger.propagate = False


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name if name.startswith("jura_bot") else f"jura_bot.{name}")
    if not any(isinstance(f, ContentFilter) for f in logger.filters):
        logger.addFilter(ContentFilter())  # also applies when a host app installs handlers
    return logger
