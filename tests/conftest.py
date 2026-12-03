# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Shared fixtures. Every value in tests is synthetic (CLAUDE.md invariant 2)."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

import pytest

from jura_bot.privacy.keys import InMemoryKekProvider, KeyManager
from jura_bot.storage.paths import DataPaths

SPACY_MODELS = ("de_core_news_lg", "en_core_web_lg")


def _nlp_available() -> bool:
    import spacy.util

    return all(spacy.util.is_package(m) for m in SPACY_MODELS)


@pytest.fixture(scope="session")
def nlp_models() -> None:
    """Skip NLP tests without spaCy models, but fail in CI (``JURA_REQUIRE_NLP=1``)."""
    if not _nlp_available():
        if os.environ.get("JURA_REQUIRE_NLP") == "1":
            pytest.fail("spaCy models are required (JURA_REQUIRE_NLP=1)")
        pytest.skip("spaCy models not installed: uv run jura-bot doctor --install-models")


@pytest.fixture
def data(tmp_path: Path) -> DataPaths:
    return DataPaths(tmp_path / "data")


@pytest.fixture
def keys(data: DataPaths) -> KeyManager:
    return KeyManager(data, InMemoryKekProvider())


@pytest.fixture
def make_pseudonymizer(
    nlp_models: None, data: DataPaths, keys: KeyManager
) -> Callable[..., object]:
    from jura_bot.privacy.pseudonymizer import Pseudonymizer
    from jura_bot.privacy.vault import Vault

    def make(user_id: str = "alice") -> Pseudonymizer:
        return Pseudonymizer(Vault(data.user(user_id), keys))

    return make
