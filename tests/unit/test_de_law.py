# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""The de_law pack's patterns and allow-list, without NLP models. Synthetic values."""

import random

import pytest

from jura_bot.interfaces import RecognizerPack
from jura_bot.plugins.de_law import legal_terms, pack
from jura_bot.plugins.de_law import recognizers as r
from jura_bot.registry import recognizer_packs

pytestmark = pytest.mark.unit


def _tax_id(rng: random.Random) -> str:
    """A synthetic Steuer-ID with a valid check digit."""
    digits = [rng.randint(1, 9)] + [rng.randint(0, 9) for _ in range(9)]
    product = 10
    for d in digits:
        product = (((d + product) % 10 or 10) * 2) % 11
    check = 11 - product
    return "".join(map(str, digits)) + str(0 if check == 10 else check)


def test_tax_id_checksum() -> None:
    rng = random.Random(1)
    for _ in range(50):
        value = _tax_id(rng)
        assert r.valid_tax_id(value)
        wrong = value[:-1] + str((int(value[-1]) + 1) % 10)
        assert not r.valid_tax_id(wrong)
    assert not r.valid_tax_id("01234567890")


def _names(pattern: object, text: str) -> list[str]:
    return [m.group("name") or m.group("name2") for m in pattern.finditer(text)]  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Herr Yılmaz erschien nicht.", ["Yılmaz"]),
        ("vertreten durch Frau Dr. Ana-María García López", ["Ana-María García López"]),
        ("Der Kläger Hans Beispiel trägt vor", ["Hans Beispiel"]),
        ("Zeugin Олена Коваленко sagte aus", ["Олена Коваленко"]),
        ("The plaintiff Nguyen Van An appealed.", ["Nguyen Van An"]),
        ("Ms Ελένη Παπαδοπούλου", ["Ελένη Παπαδοπούλου"]),
        ("geb. Schulze", ["Schulze"]),
        # German nouns after a role are not names
        ("Der Klägerin steht Schadensersatz zu.", []),
        ("Die Beklagte Partei", []),
    ],
)
def test_legal_context_names(text: str, expected: list[str]) -> None:
    assert _names(r.LEGAL_CONTEXT_NAME, text) == expected


@pytest.mark.parametrize(
    ("pattern", "text", "hit"),
    [
        (r.CASE_NUMBER, "Az. 2 O 345/24", "2 O 345/24"),
        (r.CASE_NUMBER, "BGH VI ZR 123/19", "VI ZR 123/19"),
        (r.CASE_NUMBER, "BVerfG 1 BvR 2345/20", "1 BvR 2345/20"),
        (r.POSTCODE_CITY, "44787 Bochum", "44787 Bochum"),
        (r.POSTCODE_CITY, "60311 Frankfurt am Main", "60311 Frankfurt am Main"),
        (r.POSTCODE_CITY, "10000 Euro", None),
        (r.STREET_ADDRESS, "Musterstraße 12a", "Musterstraße 12a"),
        (r.STREET_ADDRESS, "Am Beispielweg 3", "Am Beispielweg 3"),
        (r.SOCIAL_SECURITY, "SV-Nr. 12 150385 M 123", "12 150385 M 123"),
        (r.DATE_OF_BIRTH, "geb. 03.04.1985", "03.04.1985"),
        (r.DATE_OF_BIRTH, "am 03.04.1985", None),
        (r.LICENSE_PLATE, "Kennzeichen BO-XY 123", "BO-XY 123"),
    ],
)
def test_patterns(pattern: object, text: str, hit: str | None) -> None:
    match = pattern.search(text)  # type: ignore[attr-defined]
    found = None if match is None else match.group(match.lastgroup or 0)
    assert found == hit


@pytest.mark.parametrize(
    ("entity", "text", "allowed"),
    [
        ("LOCATION", "vor dem Landgericht Köln", True),
        ("LOCATION", "das LG Köln", True),
        ("ORGANIZATION", "Finanzamt Bochum-Mitte", True),
        ("LOCATION", "Deutschland", True),
        ("ORGANIZATION", "BGB", True),
        ("PERSON", "Az", True),
        ("LOCATION", "wohnt in Bochum", False),
        ("ORGANIZATION", "Bäckerei Beispiel GmbH", False),
    ],
)
def test_allow_list(entity: str, text: str, allowed: bool) -> None:
    words = {
        "vor dem Landgericht Köln": "Köln",
        "das LG Köln": "Köln",
        "wohnt in Bochum": "Bochum",
    }
    target = words.get(text, text)
    start = text.index(target)
    assert legal_terms.is_allowed(entity, text, start, start + len(target)) is allowed


def test_pack_is_registered() -> None:
    assert isinstance(pack, RecognizerPack)
    assert "de_law" in [p.name for p in recognizer_packs()]
