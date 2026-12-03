# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
from pathlib import Path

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


@pytest.mark.req("REQ-GOV-006")
def test_storage_check_reports_configured_path_and_free_space(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    target = tmp_path / "not-created-yet" / "models"
    monkeypatch.setenv("OLLAMA_MODELS", str(target))
    checks = {c.name: c for c in cli._check_storage()}
    ollama = checks["Storage: Ollama models"]
    assert str(target) in ollama.detail  # a path that does not exist yet still works
    assert "OLLAMA_MODELS" in ollama.detail
    assert "GB free" in ollama.detail
    assert not ollama.required  # informational: never fails doctor


def test_storage_check_warns_when_disk_is_nearly_full(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("JURA_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(cli, "_free_gb", lambda _path: 1.0)
    data = {c.name: c for c in cli._check_storage()}["Storage: jura_bot data"]
    assert not data.ok
    assert "1.0 GB free" in data.detail


def test_storage_check_names_the_variable_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HF_HOME", raising=False)
    hf = {c.name: c for c in cli._check_storage()}["Storage: Hugging Face cache"]
    assert "set HF_HOME to move it" in hf.detail


def test_doctor_rejects_non_http_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OLLAMA_BASE_URL", "file:///etc/passwd")
    check = cli._check_ollama()
    assert not check.ok
    assert "invalid" in check.detail
