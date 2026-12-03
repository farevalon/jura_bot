# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
import io
import json
import logging

import pytest

from jura_bot.log import ContentFilter, JsonFormatter, get_logger

pytestmark = [pytest.mark.unit, pytest.mark.privacy]

NAME = "Erika Mustermann"  # synthetic placeholder name


@pytest.fixture
def captured() -> io.StringIO:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.addFilter(ContentFilter())
    handler.setFormatter(JsonFormatter())
    logger = logging.getLogger("jura_bot.test_log")
    logger.handlers = [handler]
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
    return stream


@pytest.mark.req("REQ-PRIV-002")
def test_content_never_reaches_the_log(captured: io.StringIO) -> None:
    log = get_logger("jura_bot.test_log")
    log.info("document.indexed", extra={"document_id": "d1", "pages": 3, "text": NAME})
    log.info("free text about %s", NAME)
    log.info(f"Hello {NAME}")
    log.info("document.indexed", extra={"document_id": NAME})
    try:
        raise ValueError(NAME)
    except ValueError:
        log.exception("ingest.failed")
    out = captured.getvalue()
    assert "Mustermann" not in out
    recs = [json.loads(line) for line in out.splitlines()]
    assert recs[0]["event"] == "document.indexed"
    assert recs[0]["document_id"] == "d1"
    assert recs[0]["pages"] == 3
    assert "text" not in recs[0]
    assert recs[1]["event"] == "event.redacted"
    assert recs[2]["event"] == "event.redacted"
    assert recs[3]["document_id"] == "[redacted]"
    assert recs[4]["error_type"] == "ValueError"


def test_get_logger_prefixes_namespace() -> None:
    assert get_logger("x").name == "jura_bot.x"
    assert get_logger("jura_bot.y").name == "jura_bot.y"
