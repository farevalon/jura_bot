# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""User-facing texts in German and English (``en.toml``, ``de.toml``).

The ``notice.*`` keys are the AI Act transparency notices; their wording comes from
``docs/ai-act/transparency.md`` and must never be hard-coded elsewhere.
"""

from __future__ import annotations

import tomllib
from functools import cache
from importlib.resources import files

LANGUAGES = ("en", "de")
APP_NAME = "jura_bot"


@cache
def messages(language: str) -> dict[str, str]:
    if language not in LANGUAGES:
        raise ValueError(f"language must be one of {LANGUAGES}")
    text = files("jura_bot").joinpath("i18n", f"{language}.toml").read_text(encoding="utf-8")
    return {str(k): str(v) for k, v in tomllib.loads(text).items()}


def t(key: str, language: str, **values: object) -> str:
    """The text for ``key``, with ``{placeholders}`` filled (``app_name`` by default)."""
    template = messages(language)[key]
    return template.format(**{"app_name": APP_NAME, **values})
