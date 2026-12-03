# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
import pytest

import jura_bot
from jura_bot import cli

pytestmark = pytest.mark.unit


def test_version_is_exported() -> None:
    assert jura_bot.__version__
    assert "__version__" in jura_bot.__all__


def test_version_command(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["version"]) == 0
    assert capsys.readouterr().out.strip() == jura_bot.__version__


def test_core_import_does_not_require_streamlit() -> None:
    # ADR-0012: the core must stay importable without the [ui] extra.
    import sys

    assert "streamlit" not in sys.modules


def test_doctor_reports_unreachable_ollama(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:9")  # discard port, nothing listens
    rc = cli.main(["doctor"])
    out = capsys.readouterr().out
    assert "Ollama reachable" in out
    assert rc == 1


def test_doctor_rejects_non_http_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OLLAMA_BASE_URL", "file:///etc/passwd")
    check = cli._check_ollama()
    assert not check.ok
    assert "invalid" in check.detail
