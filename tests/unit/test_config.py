# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
import os
from pathlib import Path

import pytest
from pydantic import ValidationError

from jura_bot.config import Settings

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for key in list(os.environ):
        if key.startswith("JURA_"):
            monkeypatch.delenv(key)
    monkeypatch.chdir(tmp_path)  # no stray .env


def test_defaults_are_local_without_reranker() -> None:
    s = Settings()
    assert s.mode == "local"
    assert s.use_reranker is False
    assert s.ui_language == "en"


def test_cloud_enables_reranker_and_requires_kek_file(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        Settings(mode="cloud")
    kek = tmp_path / "kek"
    assert Settings(mode="cloud", kek_file=kek).use_reranker is True
    assert Settings(mode="cloud", kek_file=kek, reranker_enabled=False).use_reranker is False


def test_precedence_init_over_env_over_toml(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    toml = tmp_path / "jura.toml"
    toml.write_text(
        'ui_language = "de"\nembedding_model = "from-toml"\nchat_model = "toml-chat"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("JURA_CONFIG_FILE", str(toml))
    monkeypatch.setenv("JURA_EMBEDDING_MODEL", "from-env")
    s = Settings(chat_model="from-init")
    assert s.ui_language == "de"  # TOML beats default
    assert s.embedding_model == "from-env"  # env beats TOML
    assert s.chat_model == "from-init"  # init beats everything


def test_ollama_url_must_be_http() -> None:
    with pytest.raises(ValidationError):
        Settings(ollama_base_url="file:///etc/passwd")
    local = Settings(ollama_base_url="http://127.0.0.1:11434/")
    assert local.ollama_base_url == "http://127.0.0.1:11434"
    # a non-loopback host is refused in local mode: tests/security/test_local_offline.py


@pytest.mark.privacy
@pytest.mark.req("REQ-PRIV-001")
def test_no_setting_can_disable_pseudonymization(monkeypatch: pytest.MonkeyPatch) -> None:
    suspicious = ("pseudonym", "anonym", "privacy", "redact", "pii", "vault")
    assert not [f for f in Settings.model_fields if any(w in f.lower() for w in suspicious)]
    monkeypatch.setenv("JURA_PSEUDONYMIZATION", "false")
    monkeypatch.setenv("JURA_DISABLE_PSEUDONYMIZATION", "1")
    assert not hasattr(Settings(), "pseudonymization")
