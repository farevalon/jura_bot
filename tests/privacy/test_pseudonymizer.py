# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Release-blocking pseudonymization guarantees (REQ-PRIV-001..003). Synthetic data only.

Recall *rates* on the golden corpus are measured by the evaluation suite (PR 1d,
REQ-PRIV-006); these tests assert hard guarantees on controlled inputs.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

import pytest
from faker import Faker
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from jura_bot.llm.guard import PseudonymizationGuard
from jura_bot.privacy.pseudonymizer import UnsupportedLanguageError
from jura_bot.privacy.types import PrivacyViolationError, _mint

pytestmark = [pytest.mark.privacy, pytest.mark.slow]

Make = Callable[..., Any]

# Locales whose names use cased scripts (Latin, Cyrillic, Greek). Arabic and Persian
# script names are a documented gap (ADR-0019), measured in the evaluation suite.
LOCALES = [
    "de_DE", "en_US", "en_GB", "tr_TR", "pl_PL", "uk_UA", "ru_RU", "ro_RO", "es_ES",
    "pt_PT", "fr_FR", "it_IT", "el_GR", "nl_NL", "cs_CZ", "hr_HR", "vi_VN",
]  # fmt: skip
TEMPLATES = [
    ("de", "Der Kläger, Herr {name}, verlangt Schadensersatz nach § 823 Abs. 1 BGB."),
    ("de", "Die Zeugin Frau {name} wurde vor dem Landgericht Köln vernommen."),
    ("de", "Die Beklagte, vertreten durch {name}, bestreitet den Anspruch."),
    ("en", "The plaintiff, Mr {name}, claims damages under Art. 82 GDPR."),
    ("en", "The witness Ms {name} gave evidence before the court."),
]

DOC = """Az.: 2 O 345/24
In dem Rechtsstreit des Herrn Hans Beispiel, Musterstraße 12, 44787 Bochum, Kläger,
gegen die Bäckerei Exempel GmbH, vertreten durch Ayşe Yılmaz, Beklagte,
hat das Landgericht Köln nach § 823 Abs. 1 BGB und Art. 6 DSGVO entschieden.
Die Zeugin Olena Kovalenko (geb. 03.04.1985) bestätigte, dass Beispiel am 12.01.2024
eine Zahlung über 10000 Euro auf das Konto DE89 3704 0044 0532 0130 00 leistete.
Telefon +49 234 1234567, E-Mail h.beispiel@example.org. Beispiel, Hans widersprach."""
ORIGINALS = [
    "Hans", "Beispiel", "Musterstraße", "44787", "Exempel", "Yılmaz", "Kovalenko",
    "1985", "DE89", "0532", "1234567", "example.org", "345/24",
]  # fmt: skip
KEPT = ["Landgericht Köln", "§ 823 Abs. 1 BGB", "Art. 6 DSGVO", "12.01.2024", "10000 Euro"]


@pytest.mark.req("REQ-PRIV-002")
def test_document_is_pseudonymized_and_legal_terms_kept(make_pseudonymizer: Make) -> None:
    out = make_pseudonymizer().pseudonymize(DOC).text
    for original in ORIGINALS:
        assert original not in out, f"leak of a synthetic {len(original)}-char original"
    for kept in KEPT:
        assert kept in out


@pytest.mark.req("REQ-PRIV-001")
def test_same_entity_same_token_and_idempotent(make_pseudonymizer: Make) -> None:
    p = make_pseudonymizer()
    out = p.pseudonymize(DOC).text
    tokens = re.findall(r"\[(PERSON_\d+)\]", out)
    # Hans Beispiel appears as full name, surname alone and "Beispiel, Hans"
    assert tokens.count("PERSON_1") == 3
    assert p.pseudonymize(DOC).text == out  # consistent across calls
    assert p.pseudonymize(out).text == out  # tokens are never re-pseudonymized


@pytest.mark.req("REQ-PRIV-003")
def test_reidentification_is_per_user(make_pseudonymizer: Make) -> None:
    alice = make_pseudonymizer("alice")
    out = alice.pseudonymize(DOC).text
    restored = alice._vault.reidentify(out)
    assert "Ayşe Yılmaz" in restored and "Olena Kovalenko" in restored
    bob = make_pseudonymizer("bob")
    assert bob._vault.reidentify(out) == out


@settings(
    max_examples=60,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture, HealthCheck.too_slow],
)
@given(
    locale=st.sampled_from(LOCALES),
    seed=st.integers(0, 10_000),
    template=st.sampled_from(TEMPLATES),
)
@pytest.mark.req("REQ-PRIV-002")
def test_multinational_names_in_legal_context(
    make_pseudonymizer: Make, locale: str, seed: int, template: tuple[str, str]
) -> None:
    fake = Faker(locale)
    fake.seed_instance(seed)
    name = f"{fake.first_name()} {fake.last_name()}"
    language, text = template
    out = make_pseudonymizer().pseudonymize(text.format(name=name), [language]).text
    leaked = [w for w in re.findall(r"[\w'’-]{3,}", name) if re.search(rf"\b{re.escape(w)}\b", out)]
    assert not leaked, f"{len(leaked)} name part(s) leaked for locale {locale}"


def test_always_list_and_known_terms_propagate(make_pseudonymizer: Make) -> None:
    p = make_pseudonymizer()
    p._vault.add_always("PERSON", "Quirin Zettelmeyer")
    out = p.pseudonymize("Ein Schreiben von quirin zettelmeyer liegt vor. ZETTELMEYER schweigt.")
    assert "ettelmeyer" not in out.text.lower()


@pytest.mark.req("REQ-PRIV-001")
def test_lone_surname_gets_the_full_names_token(make_pseudonymizer: Make) -> None:
    # Regression (PR 1b): an unlabelled copy of the detection used to win the tie, so
    # "Yilmaz" alone got a token of its own instead of Mehmet Yilmaz's.
    out = make_pseudonymizer().pseudonymize(
        "des Herrn Mehmet Yilmaz, Kläger.\n\nTatbestand\nYilmaz trägt vor.", ("de",)
    )
    assert out.text.count("[PERSON_1]") == 2 and "PERSON_2" not in out.text


def test_spans_never_cross_a_format_character(make_pseudonymizer: Make) -> None:
    out = make_pseudonymizer().pseudonymize("Kläger Hans Peter\n\n⁣\n\nZahlung.", ("de",))
    assert "⁣" in out.text and "Hans" not in out.text


def test_unsupported_language_fails_closed(make_pseudonymizer: Make) -> None:
    spanish = (
        "El demandante presentó una reclamación ante el tribunal por los daños sufridos "
        "durante el contrato de arrendamiento, alegando que el propietario no realizó las "
        "reparaciones necesarias en la vivienda durante varios meses consecutivos."
    )
    with pytest.raises(UnsupportedLanguageError):
        make_pseudonymizer().pseudonymize(spanish)


@pytest.mark.security
@pytest.mark.req("REQ-PRIV-002")
def test_guard_blocks_raw_text_and_planted_leaks(make_pseudonymizer: Make) -> None:
    p = make_pseudonymizer()
    guard = PseudonymizationGuard(p)
    safe = p.pseudonymize(DOC)
    assert guard.check(safe) is safe
    with pytest.raises(PrivacyViolationError):
        guard.check(DOC)  # a raw str
    planted = _mint(safe.text + " Rückfragen an Olena Kovalenko.")  # simulated bug
    with pytest.raises(PrivacyViolationError) as err:
        guard.check(planted)
    assert "Kovalenko" not in str(err.value)
    p._vault.add_always("PERSON", "Quirin Zettelmeyer")
    with pytest.raises(PrivacyViolationError):
        guard.check(_mint("[PERSON_1] schrieb an zettelmeyer."))
