# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Application settings.

Precedence (highest first): explicit arguments > environment variables (``JURA_*``) >
``.env`` file > TOML file (``JURA_CONFIG_FILE``) > defaults.

There is deliberately **no** setting that disables pseudonymization (ADR-0003); a unit
test guards this.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import (
    BaseSettings,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    TomlConfigSettingsSource,
)


def default_data_dir() -> Path:
    """``%LOCALAPPDATA%\\jura_bot`` on Windows, ``~/.local/share/jura_bot`` elsewhere."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / "jura_bot"
    return Path.home() / ".local" / "share" / "jura_bot"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="JURA_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    mode: Literal["local", "cloud"] = "local"
    data_dir: Path = Field(default_factory=default_data_dir)

    # Models (the chat model default comes from llm/model_catalog.toml when unset)
    ollama_base_url: str = "http://127.0.0.1:11434"
    chat_model: str | None = None
    embedding_model: str = "bge-m3"
    reranker_enabled: bool | None = None  # None: on in cloud, off locally (see property)

    # Interface
    ui_language: Literal["en", "de"] = "en"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # Secrets (cloud): paths to secret files, never the secret values themselves
    # (docs/security/key_management.md). The OpenRouter key file follows in phase 3.
    kek_file: Path | None = None

    @field_validator("ollama_base_url")
    @classmethod
    def _http_only(cls, value: str) -> str:
        if not value.startswith(("http://", "https://")):
            raise ValueError("ollama_base_url must start with http:// or https://")
        return value.rstrip("/")

    @model_validator(mode="after")
    def _cloud_needs_kek_file(self) -> Settings:
        if self.mode == "cloud" and self.kek_file is None:
            raise ValueError("cloud mode needs JURA_KEK_FILE (the vault master key file)")
        return self

    @property
    def use_reranker(self) -> bool:
        if self.reranker_enabled is not None:
            return self.reranker_enabled
        return self.mode == "cloud"

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        sources: list[PydanticBaseSettingsSource] = [init_settings, env_settings, dotenv_settings]
        toml_file = os.environ.get("JURA_CONFIG_FILE")
        if toml_file:
            sources.append(TomlConfigSettingsSource(settings_cls, toml_file=Path(toml_file)))
        sources.append(file_secret_settings)
        return tuple(sources)
