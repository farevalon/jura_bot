# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
import re
from pathlib import Path

import pytest

import jura_bot
from jura_bot.privacy.types import PrivacyViolationError, PseudonymizedText, _mint

pytestmark = [pytest.mark.unit, pytest.mark.privacy, pytest.mark.req("REQ-PRIV-001")]

SRC = Path(jura_bot.__file__).parent


def test_cannot_be_constructed_directly() -> None:
    with pytest.raises(TypeError):
        PseudonymizedText("Erika Mustermann")
    with pytest.raises(TypeError):
        PseudonymizedText("x", _sentinel=object())


def test_only_the_pseudonymizer_mints() -> None:
    allowed = {SRC / "privacy" / "types.py", SRC / "privacy" / "pseudonymizer.py"}
    offenders = [
        p.relative_to(SRC)
        for p in SRC.rglob("*.py")
        if p not in allowed and re.search(r"\b_mint\b|_SENTINEL", p.read_text(encoding="utf-8"))
    ]
    assert offenders == []


def test_compose_accepts_pseudonymized_parts_only() -> None:
    q = _mint("Was gilt für [PERSON_1]?")
    prompt = PseudonymizedText.compose("Frage: {question}", question=q)
    assert prompt.text == "Frage: Was gilt für [PERSON_1]?"
    with pytest.raises(PrivacyViolationError):
        PseudonymizedText.compose("Frage: {q}", q="Erika Mustermann")  # type: ignore[arg-type]
    with pytest.raises(PrivacyViolationError):
        PseudonymizedText.join("\n", [q, "raw"])  # type: ignore[list-item]
    assert "PERSON" not in repr(q)
    assert (q + q).text == q.text * 2
