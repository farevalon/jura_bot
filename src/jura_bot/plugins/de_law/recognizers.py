# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Pattern recognizers for German legal documents (and English honorific contexts).

All patterns use the ``regex`` module (Unicode classes such as ``\\p{Lu}`` so names
from any Latin, Cyrillic or Greek script are matched, plus variable-length
look-behinds). Examples in tests are synthetic.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

import regex
from presidio_analyzer import EntityRecognizer, RecognizerResult
from presidio_analyzer.predefined_recognizers import CreditCardRecognizer

Validator = Callable[[str], bool]


@dataclass(frozen=True)
class Rule:
    entity: str
    pattern: regex.Pattern[str]
    score: float
    group: int | str = 0
    validator: Validator | None = None


class RegexRecognizer(EntityRecognizer):
    """Applies :class:`Rule` objects; the matched ``group`` becomes the entity span."""

    def __init__(self, name: str, rules: Sequence[Rule], language: str) -> None:
        self._rules = list(rules)
        super().__init__(
            supported_entities=sorted({r.entity for r in rules}),
            name=name,
            supported_language=language,
        )

    def load(self) -> None:
        pass

    def analyze(self, text: str, entities: list[str], nlp_artifacts: Any = None) -> list[Any]:
        results = []
        for rule in self._rules:
            if entities and rule.entity not in entities:
                continue
            for match in rule.pattern.finditer(text):
                start, end = match.span(rule.group)
                if start < 0 or end <= start:
                    continue
                if rule.validator and not rule.validator(match.group(rule.group)):
                    continue
                results.append(RecognizerResult(rule.entity, start, end, rule.score))
        return results


# --------------------------------------------------------------------------- checks
def valid_tax_id(value: str) -> bool:
    """German Steuer-Identifikationsnummer: 11 digits, ISO 7064 MOD 11,10 check digit."""
    digits = [int(c) for c in value if c.isdigit()]
    if len(digits) != 11 or digits[0] == 0:
        return False
    product = 10
    for digit in digits[:10]:
        total = (digit + product) % 10 or 10
        product = (total * 2) % 11
    check = 11 - product
    return (0 if check == 10 else check) == digits[10]


# --------------------------------------------------------------------------- names
_NAME_PART = r"\p{Lu}[\p{L}\p{M}'’]*(?:-\p{Lu}[\p{L}\p{M}'’]*)?"
_PARTICLE = r"(?:von|van|vom|de|der|den|del|della|da|di|du|la|le|al|el|bin|ibn|zu|ten|ter|op)"
_NAME = rf"{_NAME_PART}(?:\s+(?:{_PARTICLE}\s+)*{_NAME_PART}){{0,3}}"
_NAME_2PLUS = rf"{_NAME_PART}(?:\s+(?:{_PARTICLE}\s+)*{_NAME_PART}){{1,3}}"
_TITLES = r"(?:(?:Dr|Prof|Dipl\.-Ing|Mag)\.?\s+)*"

# Honorifics: one name token suffices ("Herr Yılmaz").
_HONORIFIC = (
    r"(?:Herrn?|Frau|Fräulein|geb\.|geborene?|verw\.|vertreten\s+durch|"
    r"Mr\.?|Mrs\.?|Ms\.?|Miss|Mx\.?|née|n[ée]e)"
)
# Party and procedural roles: German capitalises every noun, so require 2+ name tokens
# ("die Klägerin Schadensersatz …" must not match).
_ROLE = (
    r"(?:Kläger(?:in|s|innen)?|Beklagte[nrm]?|Zeug(?:e|in|en|innen)|Antragsteller(?:in|s)?|"
    r"Antragsgegner(?:in|s)?|Erblasser(?:in|s)?|Betroffene[nr]?|Geschädigte[nr]?|"
    r"Angeklagte[nr]?|Beschuldigte[nr]?|Rechtsanwält(?:in)|Rechtsanwalt(?:s)?|RAin?|"
    r"Richter(?:in)?|Notar(?:in)?|Mieter(?:in)?|Vermieter(?:in)?|"
    r"plaintiff|defendant|claimant|respondent|appellant|applicant|witness|counsel)"
)
_NOT_NAMES = (
    "Herrn?|Frau|Dr|Prof|Mr|Mrs|Ms|Miss|Mx|"
    "Anspruch|Ansprüche|Schadensersatz|Schmerzensgeld|Recht|Rechte|Klage|Antrag|Berufung|"
    "Revision|Vertrag|Urteil|Gericht|Seite|Partei|Kosten|Zahlung|Frist|Kündigung|Miete|"
    "Gegenstand|Unterlassung|Auskunft|Herausgabe|Leistung|Zinsen|Euro|EUR"
)
LEGAL_CONTEXT_NAME = regex.compile(
    rf"(?:(?<=\b{_HONORIFIC}\s+{_TITLES})(?P<name>(?!(?:{_NOT_NAMES})\b){_NAME})"
    rf"|(?<=\b{_ROLE}\s+{_TITLES})(?P<name2>(?!(?:{_NOT_NAMES})\b){_NAME_2PLUS}))",
    regex.VERSION1,
)

# --------------------------------------------------------------------------- patterns
TAX_ID = regex.compile(r"(?<!\d)[1-9]\d(?:\s?\d{3}){3}(?!\d)")
SOCIAL_SECURITY = regex.compile(r"(?<![\w])\d{2}\s?\d{6}\s?\p{Lu}\s?\d{3}(?![\w])")
CASE_NUMBER = regex.compile(
    r"(?<![\w/])(?:[IVX]{1,5}|\d{1,3})\s?(?:[A-Z][A-Za-z]{0,3})(?:\s?\([A-Za-z]{1,4}\))?"
    r"\s?\d{1,5}/\d{2}(?:\d{2})?(?![\w/])"
)
_NOT_CITY = (
    r"(?:Euro|EUR|Mark|DM|Stück|Personen|Einwohner|Tage|Jahre|Monate|Kilometer|Meter|Mitarbeiter)"
)
POSTCODE_CITY = regex.compile(
    rf"(?<!\d)\d{{5}}\s+(?!{_NOT_CITY}\b)\p{{Lu}}\p{{Ll}}+(?:[\s-](?:an\s+der\s+|am\s+|im\s+)?\p{{Lu}}\p{{Ll}}+)?"
)
_STREET_SUFFIX = (
    r"(?:straße|strasse|str\.|weg|gasse|allee|platz|ring|damm|ufer|chaussee|steig|pfad)"
)
_STREET_WORD = r"(?:Straße|Strasse|Str\.|Weg|Gasse|Allee|Platz|Ring|Damm|Ufer|Chaussee)"
STREET_ADDRESS = regex.compile(
    r"\b(?:(?:Am|An\s+der|Im|In\s+der|Auf\s+dem|Zum|Zur)\s+)?"
    rf"(?:\p{{Lu}}[\p{{L}}-]*{_STREET_SUFFIX}"
    rf"|\p{{Lu}}\p{{L}}+(?:-\p{{Lu}}\p{{L}}+)*\s+{_STREET_WORD})"
    r"\s+\d{1,4}\s?[a-zA-Z]?\b"
)
_LEGAL_FORM = (
    r"(?:GmbH\s*&\s*Co\.\s*KG|gGmbH|GmbH|mbH|AG|KGaA|KG|OHG|UG(?:\s*\(haftungsbeschränkt\))?|"
    r"e\.\s?V\.|eG|GbR|PartG(?:\s*mbB)?|SE|Ltd\.?|LLC|Inc\.?|plc|S\.A\.|S\.r\.l\.|B\.V\.|N\.V\.)"
)
COMPANY = regex.compile(
    rf"(?<![\p{{L}}])(?:\p{{Lu}}[\p{{L}}&'’.-]*\s+){{1,4}}{_LEGAL_FORM}(?![\p{{L}}])"
)
DATE_OF_BIRTH = regex.compile(
    r"(?<=\b(?:geb\.|geboren\s+am|Geburtsdatum:?|born\s+(?:on\s+)?|date\s+of\s+birth:?|DOB:?)\s*)"
    r"(?P<date>\d{1,2}\.\s?\d{1,2}\.\s?(?:19|20)?\d{2}|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4})",
    regex.IGNORECASE,
)
LICENSE_PLATE = regex.compile(
    r"(?<=\b(?:Kennzeichen|amtlichen\s+Kennzeichen|Kfz-Kennzeichen|licen[cs]e\s+plate)\s*:?\s*)"
    r"(?P<plate>\p{Lu}{1,3}[-\s]\p{Lu}{1,2}\s?\d{1,4}[EH]?)\b"
)


def recognizers(language: str) -> list[Any]:
    rules = [
        Rule("LEGAL_CONTEXT_PERSON", LEGAL_CONTEXT_NAME, 0.6, "name"),
        Rule("LEGAL_CONTEXT_PERSON", LEGAL_CONTEXT_NAME, 0.6, "name2"),
        Rule("DE_TAX_ID", TAX_ID, 0.7, validator=valid_tax_id),
        Rule("DE_SOCIAL_SECURITY", SOCIAL_SECURITY, 0.6),
        Rule("DE_CASE_NUMBER", CASE_NUMBER, 0.6),
        Rule("DE_POSTCODE_CITY", POSTCODE_CITY, 0.9),
        Rule("DE_COMPANY", COMPANY, 0.9),
        Rule("DE_STREET_ADDRESS", STREET_ADDRESS, 0.9),
        Rule("DATE_OF_BIRTH", DATE_OF_BIRTH, 0.8, "date"),
        Rule("DE_LICENSE_PLATE", LICENSE_PLATE, 0.7, "plate"),
    ]
    result: list[Any] = [RegexRecognizer(f"de_law_{language}", rules, language)]
    if language == "de":  # Presidio ships no German credit-card recognizer
        result.append(
            CreditCardRecognizer(
                supported_language="de",
                context=["kreditkarte", "karte", "kartennummer", "visa", "mastercard"],
            )
        )
    return result
