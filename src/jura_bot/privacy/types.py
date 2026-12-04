# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""``PseudonymizedText``: the only text type allowed to reach models, embeddings,
the vector store and logs (CLAUDE.md invariant 1).

Instances are minted only by :mod:`jura_bot.privacy.pseudonymizer` through the private
:func:`_mint`; the constructor refuses every other caller. A unit test checks that no
other module imports ``_mint``. Prompts are assembled with :meth:`PseudonymizedText.compose`,
whose template must be a literal string (checked by mypy), so raw text cannot be
smuggled into a prompt through the template.
"""

from __future__ import annotations

from typing import Final, LiteralString, final

_SENTINEL: Final = object()


class PrivacyViolationError(RuntimeError):
    """Content that is not (fully) pseudonymized was about to leave the privacy boundary.

    Messages never contain the offending content, only entity types and counts.
    """


@final
class PseudonymizedText:
    __slots__ = ("_text",)

    def __init__(self, text: str, *, _sentinel: object = None) -> None:
        if _sentinel is not _SENTINEL:
            raise TypeError("PseudonymizedText is created by the pseudonymizer only")
        self._text = text

    @property
    def text(self) -> str:
        return self._text

    def __str__(self) -> str:
        return self._text

    def __repr__(self) -> str:
        return f"PseudonymizedText(<{len(self._text)} chars>)"

    def __len__(self) -> int:
        return len(self._text)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, PseudonymizedText) and other._text == self._text

    def __hash__(self) -> int:
        return hash(("PseudonymizedText", self._text))

    def __add__(self, other: PseudonymizedText) -> PseudonymizedText:
        if not isinstance(other, PseudonymizedText):
            return NotImplemented
        return _mint(self._text + other._text)

    @staticmethod
    def compose(template: LiteralString, **parts: PseudonymizedText) -> PseudonymizedText:
        """Fill ``{name}`` fields of a literal template with pseudonymized parts."""
        for name, part in parts.items():
            if not isinstance(part, PseudonymizedText):
                raise PrivacyViolationError(f"prompt part {name!r} is not pseudonymized")
        return _mint(template.format(**{k: v.text for k, v in parts.items()}))

    def slice(self, start: int, end: int) -> PseudonymizedText:
        """A part of this text; a substring of pseudonymized text is still pseudonymized."""
        return _mint(self._text[start:end])

    def split(self, separator: LiteralString) -> list[PseudonymizedText]:
        if not separator:
            raise ValueError("empty separator")
        return [_mint(part) for part in self._text.split(separator)]

    @staticmethod
    def join(separator: LiteralString, parts: list[PseudonymizedText]) -> PseudonymizedText:
        if not all(isinstance(p, PseudonymizedText) for p in parts):
            raise PrivacyViolationError("join() accepts pseudonymized parts only")
        return _mint(separator.join(p.text for p in parts))


def _mint(text: str) -> PseudonymizedText:
    """Private: only the pseudonymizer (and this module) may call it."""
    return PseudonymizedText(text, _sentinel=_SENTINEL)
