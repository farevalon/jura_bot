# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""The curated model catalog (``model_catalog.toml``, ADR-0016) and installed Ollama models."""

from __future__ import annotations

import json
import tomllib
import urllib.request
from functools import cache
from importlib.resources import files
from typing import Any, Literal

Mode = Literal["local", "cloud"]


@cache
def catalog() -> dict[str, Any]:
    text = files("jura_bot").joinpath("llm", "model_catalog.toml").read_text(encoding="utf-8")
    return tomllib.loads(text)


def default_model(mode: Mode) -> str:
    return str(catalog()["defaults"][mode])


def suggestions(mode: Mode) -> list[dict[str, Any]]:
    return list(catalog().get(mode, []))


def installed_ollama_models(base_url: str, *, timeout: float = 2.0) -> list[str]:
    """Names of the models Ollama has pulled; empty if Ollama is not reachable."""
    return sorted(ollama_model_digests(base_url, timeout=timeout))


def ollama_model_digests(base_url: str, *, timeout: float = 2.0) -> dict[str, str]:
    """Model name -> content digest of the pulled models (pinning, #7); empty if unreachable."""
    if not base_url.startswith(("http://", "https://")):
        return {}
    try:
        with urllib.request.urlopen(f"{base_url}/api/tags", timeout=timeout) as response:  # noqa: S310  # nosec B310 - http(s) only, checked above
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError):
        return {}
    return {
        str(m["name"]): str(m.get("digest", ""))
        for m in payload.get("models", [])
        if "name" in m and not _remote(m)
    }


def _remote(model: dict[str, Any]) -> bool:
    """Ollama cloud models are listed like local ones but run on ollama.com (ADR-0024)."""
    from jura_bot.network import is_remote_ollama_model

    return bool(model.get("remote_host") or model.get("remote_model")) or is_remote_ollama_model(
        str(model["name"])
    )
