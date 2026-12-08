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

    # Ingestion (upload limits: docs/security/threat_model.md)
    max_upload_mb: int = Field(default=50, ge=1, le=500)
    max_pages: int = Field(default=1000, ge=1, le=10000)
    ocr_min_chars: int = Field(default=40, ge=0)  # pages with less extracted text are OCRed
    ocr_dpi: int = Field(default=300, ge=72, le=600)
    ocr_languages: str = Field(default="deu+eng", pattern=r"^[a-z_]{3,16}(\+[a-z_]{3,16}){0,5}$")
    tesseract_cmd: Path | None = None  # default: tesseract on PATH

    # Indexing
    chunk_size: int = Field(default=1200, ge=200, le=8000)
    chunk_overlap: int = Field(default=150, ge=0, le=2000)
    embedding_batch_size: int = Field(default=32, ge=1, le=512)

    # Retrieval and assessment (thresholds calibrated against the eval baseline, ADR-0007)
    reranker_model: str = "BAAI/bge-reranker-v2-m3"
    retrieval_candidates: int = Field(default=30, ge=5, le=200)  # per search, before fusion
    retrieval_per_issue: int = Field(default=6, ge=1, le=30)
    max_passages: int = Field(default=12, ge=1, le=40)
    max_issues: int = Field(default=4, ge=1, le=10)
    issue_extraction_min_chars: int = Field(default=300, ge=0)  # shorter: one issue
    rrf_k: int = Field(default=60, ge=1)
    dense_max_distance: float = Field(default=0.65, gt=0, le=2)  # cosine distance
    rerank_min_score: float = Field(default=0.3, ge=0, le=1)
    citation_min_score: float = Field(default=90.0, ge=50, le=100)  # rapidfuzz partial_ratio
    citation_retry_ratio: float = Field(default=0.3, ge=0, le=1)
    llm_num_ctx: int = Field(default=16384, ge=2048)
    llm_timeout_s: float = Field(default=600.0, gt=0)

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

    @model_validator(mode="after")
    def _local_stays_local(self) -> Settings:
        """Local mode talks only to this machine (ADR-0024): Ollama on loopback, no cloud models."""
        from jura_bot.network import check_local_model, is_loopback_url

        if self.mode == "local":
            if not is_loopback_url(self.ollama_base_url):
                raise ValueError(
                    "local mode needs Ollama on this machine "
                    "(ollama_base_url must be http://127.0.0.1, ::1 or localhost)"
                )
            for model in (self.chat_model, self.embedding_model):
                if model:
                    check_local_model(model)
        return self

    @model_validator(mode="after")
    def _overlap_below_size(self) -> Settings:
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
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
