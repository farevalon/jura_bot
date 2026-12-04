# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Versioned runtime prompts (ADR-0015): package files with a front-matter header.

The SHA-256 covers the whole file, header included, so any change is visible in the
usage ledger and the audit log. Prompt templates are package data, never user input,
which is why they may serve as the literal template of
:meth:`~jura_bot.privacy.types.PseudonymizedText.compose`.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from functools import cache
from importlib.resources import files
from typing import LiteralString

from jura_bot.privacy.types import PseudonymizedText

_ID = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z]{2})?$")
_SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
REQUIRED = ("id", "version", "date", "authors", "models_tested", "eval_report", "changelog")


class PromptError(ValueError):
    """A prompt file is missing or its header is invalid."""


@dataclass(frozen=True)
class Prompt:
    id: str
    version: str
    sha256: str
    header: dict[str, str]
    body: str = field(repr=False)

    def render(self, **parts: PseudonymizedText) -> PseudonymizedText:
        """Fill ``{name}`` fields with pseudonymized parts.

        The template is trusted package data (reviewed, versioned), which is what
        ``compose`` requires of its literal template.
        """
        template: LiteralString = self.body  # mypy treats LiteralString as str
        return PseudonymizedText.compose(template, **parts)


def prompt_ids() -> list[str]:
    folder = files("jura_bot").joinpath("prompts")
    return sorted(e.name.removesuffix(".txt") for e in folder.iterdir() if e.name.endswith(".txt"))


@cache
def load_prompt(prompt_id: str) -> Prompt:
    if not _ID.match(prompt_id):
        raise PromptError("invalid prompt id")
    resource = files("jura_bot").joinpath("prompts", f"{prompt_id}.txt")
    if not resource.is_file():
        raise PromptError(f"prompt {prompt_id!r} not found")
    raw = resource.read_bytes()
    return parse_prompt(raw, expected_id=prompt_id)


def parse_prompt(raw: bytes, *, expected_id: str | None = None) -> Prompt:
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if not text.startswith("---\n"):
        raise PromptError("prompt file must start with a front-matter header")
    end = text.find("\n---\n", 4)
    if end < 0:
        raise PromptError("unterminated front-matter header")
    header: dict[str, str] = {}
    for line in text[4:end].splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        if not sep:
            raise PromptError("invalid header line")
        header[key.strip()] = value.strip().strip('"')
    missing = [k for k in REQUIRED if not header.get(k)]
    if missing:
        raise PromptError(f"prompt header misses {missing}")
    if expected_id is not None and header["id"] != expected_id:
        raise PromptError("header id does not match the file name")
    if not _SEMVER.match(header["version"]):
        raise PromptError("version must be SemVer (MAJOR.MINOR.PATCH)")
    return Prompt(
        id=header["id"],
        version=header["version"],
        sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
        header=header,
        body=text[end + len("\n---\n") :].strip() + "\n",
    )
