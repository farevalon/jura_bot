# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Detect personal data and replace it with consistent tokens such as ``[PERSON_3]``.

Pipeline for one text (ADR-0003, ADR-0004, ADR-0019):

1. **Language**: detect German or English and run *that* spaCy model only (running the
   English model on German text marks "Kläger" or "Az" as names). Short, ambiguous text
   is analysed in both languages. Long text in another language fails closed with
   :class:`UnsupportedLanguageError`; it is not indexed until a language pack exists.
2. **Detection**: spaCy NER + Presidio pattern recognizers + recognizer packs
   (``de_law``: Steuer-ID, Aktenzeichen, addresses, names in legal contexts …).
3. **Allow-list**: legal norms (``§ 823 Abs. 1 BGB``), courts, authorities, statutes,
   countries, very short spans and existing tokens stay readable.
4. **Propagation**: every other occurrence of a detected name is replaced too, also the
   surname alone, the ``Surname, Given`` form, terms from the user's always-list and
   originals already in the vault (consistency across documents).
5. **Overlaps**: the longest span wins, then the higher score (NER before context rules).
6. **Replacement** through the vault, then a re-scan (at most three passes).

Nothing here logs or raises with content.
"""

from __future__ import annotations

import threading
import unicodedata
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

import regex

from jura_bot.interfaces import RecognizerPack
from jura_bot.privacy.types import PseudonymizedText, _mint
from jura_bot.privacy.vault import TOKEN_TYPE, Vault

SUPPORTED_LANGUAGES = ("de", "en")
DEFAULT_LANGUAGE = "de"
SPACY_MODELS = {"de": "de_core_news_lg", "en": "en_core_web_lg"}
SCORE_THRESHOLD = 0.35
MAX_PASSES = 3
MIN_LETTERS_TO_REJECT = 150  # shorter text in another language is analysed in de+en

# URL and DATE_TIME are excluded on purpose: URLs produced false positives on e-mail
# fragments, and dates of events are needed for the legal assessment. Birth dates are
# detected with context by the de_law pack.
CORE_ENTITY_TOKENS = {
    "PERSON": "PERSON",
    "LOCATION": "LOCATION",
    "ORGANIZATION": "ORG",
    "EMAIL_ADDRESS": "EMAIL",
    "PHONE_NUMBER": "PHONE",
    "IBAN_CODE": "IBAN",
    "CREDIT_CARD": "CARD",
    "IP_ADDRESS": "IP",
    "CRYPTO": "CRYPTO_WALLET",
    "MEDICAL_LICENSE": "MEDICAL_LICENSE",
}
NAME_TYPES = frozenset({"PERSON", "LEGAL_CONTEXT_PERSON"})
TOKEN_SPAN = regex.compile(r"\[[A-Z][A-Z0-9_]{0,30}_\d{1,6}\]")
NORM = regex.compile(
    r"(?:§§?|Artt?\.|Artikel|Art)\s*\d+[a-z]?"
    r"(?:\s*(?:Abs\.?|Absatz|S\.|Satz|Nr\.?|Nummer|lit\.?|Buchst\.?|Hs\.?|Alt\.?|UAbs\.?)\s*\d+[a-z]?)*"
    r"(?:\s*(?:,|und|u\.|bis|-|–)\s*\d+[a-z]?)*"
    r"(?:\s+\p{Lu}[\p{L}-]*)?"
)
_WORD = regex.compile(r"[\p{L}\p{M}'’-]+")
# Separates the parties in a case caption: "A v. B", "A vs. B", "A gegen B", "A ./. B".
_CAPTION_SEPARATOR = regex.compile(r"\s+(?:v\.?|vs\.?|gegen|\./\.)\s+")
# Two-letter German and English words, name particles, abbreviations and Roman numerals.
# A two-letter surname equal to one of them (An, Do, Le, Ma) propagates only mid-sentence.
SHORT_WORDS = frozenset(
    {
        *("ab", "am", "an", "as", "at", "be", "by", "da", "de", "di", "do", "du", "eh"),
        *("el", "er", "es", "et", "go", "he", "hi", "ie", "if", "im", "in", "is", "it"),
        *("ja", "je", "la", "le", "me", "mr", "ms", "my", "nr", "no", "ob", "of", "oh"),
        *("ok", "on", "or", "so", "st", "to", "um", "up", "us", "vi", "we", "wo", "zu"),
        *("ii", "iv", "ix", "xi", "xv", "dr", "co", "eu", "uk"),
    }
)


class UnsupportedLanguageError(ValueError):
    """The text is in a language without a detection model (fails closed)."""


class NlpUnavailableError(RuntimeError):
    """A spaCy model is missing; run ``jura-bot doctor --install-models``."""


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    entity: str
    score: float
    token: str | None = None  # fixed token (propagated alias), else looked up in the vault


# --------------------------------------------------------------------------- engine
_ENGINES: dict[tuple[str, ...], Any] = {}
_ENGINE_LOCK = threading.Lock()


def _engine(packs: Sequence[RecognizerPack]) -> Any:
    key = tuple(p.name for p in packs)
    with _ENGINE_LOCK:
        if key not in _ENGINES:
            _ENGINES[key] = _build_engine(packs)
        return _ENGINES[key]


def _build_engine(packs: Sequence[RecognizerPack]) -> Any:
    import logging

    import spacy
    from presidio_analyzer import AnalyzerEngine, RecognizerRegistry
    from presidio_analyzer.nlp_engine import NerModelConfiguration, NlpEngineProvider

    from jura_bot.network import offline_suffix_list

    logging.getLogger("presidio-analyzer").setLevel(logging.ERROR)  # chatty, content-free
    offline_suffix_list()  # the e-mail recognizer must not download the suffix list
    # Presidio downloads a missing spaCy model on its own; jura_bot never downloads at
    # runtime (ADR-0024), so a missing model is an error with the set-up command.
    missing = [m for m in SPACY_MODELS.values() if not spacy.util.is_package(m)]
    if missing:
        raise NlpUnavailableError("spaCy models missing: run `jura-bot doctor --install-models`")
    mapping = NerModelConfiguration().model_to_presidio_entity_mapping
    config = {
        "nlp_engine_name": "spacy",
        "models": [{"lang_code": k, "model_name": v} for k, v in SPACY_MODELS.items()],
        "ner_model_configuration": {
            "labels_to_ignore": ["MISC"],
            "model_to_presidio_entity_mapping": mapping,
        },
    }
    try:
        nlp = NlpEngineProvider(nlp_configuration=config).create_engine()
    except OSError as exc:
        raise NlpUnavailableError(
            "spaCy models missing: run `jura-bot doctor --install-models`"
        ) from exc
    registry = RecognizerRegistry(supported_languages=list(SUPPORTED_LANGUAGES))
    registry.load_predefined_recognizers(languages=list(SUPPORTED_LANGUAGES), nlp_engine=nlp)
    for pack in packs:
        for language in pack.languages:
            if language in SUPPORTED_LANGUAGES:
                for recognizer in pack.recognizers(language):
                    registry.add_recognizer(recognizer)
    return AnalyzerEngine(
        registry=registry, nlp_engine=nlp, supported_languages=list(SUPPORTED_LANGUAGES)
    )


def detect_languages(text: str) -> tuple[str, ...]:
    """Languages to analyse ``text`` in; raises for long text in another language."""
    sample = text[:3000]
    letters = sum(c.isalpha() for c in sample)
    if letters < 20:
        return SUPPORTED_LANGUAGES
    from langdetect import DetectorFactory, LangDetectException, detect_langs

    DetectorFactory.seed = 0
    try:
        candidates = detect_langs(sample)
    except LangDetectException:
        return SUPPORTED_LANGUAGES
    top = candidates[0]
    if top.lang in SUPPORTED_LANGUAGES and top.prob >= 0.8:
        return (str(top.lang),)
    if top.lang not in SUPPORTED_LANGUAGES and top.prob >= 0.9 and letters >= MIN_LETTERS_TO_REJECT:
        raise UnsupportedLanguageError(f"unsupported document language: {top.lang}")
    return SUPPORTED_LANGUAGES  # uncertain: both models, favouring recall


# --------------------------------------------------------------------------- core
class Pseudonymizer:
    def __init__(self, vault: Vault, packs: Sequence[RecognizerPack] | None = None) -> None:
        if packs is None:
            from jura_bot.registry import recognizer_packs

            packs = recognizer_packs()
        self._vault = vault
        self._packs = list(packs)
        self._tokens = dict(CORE_ENTITY_TOKENS)
        for pack in self._packs:
            self._tokens.update(pack.entity_tokens())
        self._entities = sorted(self._tokens)

    def __repr__(self) -> str:
        return f"Pseudonymizer(packs={[p.name for p in self._packs]})"

    # ---- public API
    def pseudonymize(self, text: str, languages: Sequence[str] | None = None) -> PseudonymizedText:
        langs = tuple(languages) if languages else detect_languages(text)
        current = text
        for _ in range(MAX_PASSES):
            detected = self._detect(current, langs)
            # _propagated() returns every detection (names relabelled with their alias
            # token) plus further occurrences; passing the raw detections as well let an
            # unlabelled copy win a tie, so a lone surname got a token of its own.
            spans = _resolve(self._propagated(current, detected))
            if not spans:
                break
            current = self._replace(current, spans)
        return _mint(current, languages=langs)

    def residual_entities(self, text: str, languages: Sequence[str] | None = None) -> Counter[str]:
        """Entity types (no content) still detectable in already pseudonymized text."""
        try:
            langs = tuple(languages) if languages else detect_languages(text)
        except UnsupportedLanguageError:
            langs = SUPPORTED_LANGUAGES
        found = Counter(self._token_type(s.entity) for s in self._detect(text, langs))
        for span in self._known_spans(text):
            found[self._token_type(span.entity)] += 1
        return found

    def known_entities(self, text: str) -> Counter[str]:
        """Entity types (no content) of vault originals and always-list terms in ``text``."""
        return Counter(self._token_type(s.entity) for s in self._known_spans(text))

    # ---- detection
    def _detect(self, text: str, languages: Iterable[str]) -> list[Span]:
        engine = _engine(self._packs)
        protected = [m.span() for m in TOKEN_SPAN.finditer(text)]
        norms = [m.span() for m in NORM.finditer(text)]
        spans: list[Span] = []
        for language in languages:
            for r in engine.analyze(
                text=text,
                language=language,
                entities=self._entities,
                score_threshold=SCORE_THRESHOLD,
            ):
                found = Span(int(r.start), int(r.end), str(r.entity_type), float(r.score))
                for span in _split_caption(text, found):
                    if self._keep(text, span, protected, norms):
                        spans.append(_trim(text, span))
        return spans

    def _keep(
        self,
        text: str,
        span: Span,
        protected: list[tuple[int, int]],
        norms: list[tuple[int, int]],
    ) -> bool:
        value = text[span.start : span.end].strip()
        if len(value) <= 2 or not any(c.isalnum() for c in value):
            return False
        if _overlaps(span, protected):
            return False
        if span.entity in {"PERSON", "LOCATION", "ORGANIZATION", "LEGAL_CONTEXT_PERSON"} and (
            _overlaps(span, norms)
        ):
            return False
        return not any(p.is_allowed(span.entity, text, span.start, span.end) for p in self._packs)

    # ---- propagation
    def _propagated(self, text: str, detected: list[Span]) -> list[Span]:
        """Detected spans re-labelled with name aliases, plus every other occurrence."""
        aliases, terms = self._name_aliases(text, detected)
        relabelled = [
            Span(s.start, s.end, s.entity, s.score, aliases.get(_clean(text[s.start : s.end])))
            if s.entity in NAME_TYPES
            else s
            for s in detected
        ]
        for token, etype, original in self._vault.known_terms():
            if etype != "PERSON":
                terms.setdefault(original, Span(0, 0, etype, 0.5, token))
        for etype, term in self._vault.always_terms():
            terms.setdefault(term, Span(0, 0, etype, 0.9))
        # same-length duplicates: the relabelled detection wins (higher score)
        return [*relabelled, *self._find_terms(text, terms)]

    def _name_aliases(
        self, text: str, detected: list[Span]
    ) -> tuple[dict[str, str], dict[str, Span]]:
        """Map name forms to tokens so one person keeps one token within a text.

        Full names come first (in order of appearance, so numbering is deterministic).
        A single word (surname or given name) that belongs to exactly one full name
        gets that person's token; an ambiguous one gets its own.
        """
        ordered = [
            _clean(text[s.start : s.end])
            for s in sorted(detected, key=lambda s: s.start)
            if s.entity in NAME_TYPES
        ]
        ordered += [o for _, e, o in self._vault.known_terms() if e == "PERSON"]
        ordered += [t for e, t in self._vault.always_terms() if e == "PERSON"]
        names = [n for n in dict.fromkeys(ordered) if len(n) > 2]
        full = [n for n in names if len(_WORD.findall(n)) >= 2]

        aliases: dict[str, str] = {}
        terms: dict[str, Span] = {}
        owners: dict[str, set[str]] = {}
        for name in full:
            token = self._vault.token_for("PERSON", name)
            aliases[name] = token
            terms[name] = Span(0, 0, "PERSON", 0.5, token)
            words = _WORD.findall(name)
            terms[f"{words[-1]}, {' '.join(words[:-1])}"] = Span(0, 0, "PERSON", 0.5, token)
            for word in (words[0], words[-1]):
                # two-letter surnames are common (Lê, Vũ, Gu, Yi, Su); _find_terms matches
                # them case-sensitively and, if they are also ordinary words, mid-sentence only
                if len(word) >= 2:
                    owners.setdefault(word, set()).add(token)
        for name in full:  # surnames propagate; given names only alias detections
            surname = _WORD.findall(name)[-1]
            shared = owners.get(surname, set())
            if len(shared) == 1:
                terms.setdefault(surname, Span(0, 0, "PERSON", 0.5, aliases[name]))
            elif shared:  # several people share it: still replaced, with a token of its own
                token = self._vault.token_for("PERSON", surname)
                terms.setdefault(surname, Span(0, 0, "PERSON", 0.5, token))
        for name in names:
            if name in aliases:
                continue
            candidates = owners.get(name, set())
            aliases[name] = (
                next(iter(candidates))
                if len(candidates) == 1
                else self._vault.token_for("PERSON", name)
            )
            terms.setdefault(name, Span(0, 0, "PERSON", 0.5, aliases[name]))
        return aliases, terms

    def _known_spans(self, text: str) -> list[Span]:
        terms = {
            orig: Span(0, 0, etype, 1.0, tok) for tok, etype, orig in self._vault.known_terms()
        }
        terms.update({term: Span(0, 0, etype, 1.0) for etype, term in self._vault.always_terms()})
        return self._find_terms(text, terms)

    def _find_terms(self, text: str, terms: dict[str, Span]) -> list[Span]:
        """Whole-word occurrences of known terms.

        Terms of three or more characters match case-insensitively. Two-letter terms
        (short surnames) match only with the exact spelling, and one that is also an
        ordinary word (``An``, ``Do``, ``Le``) only inside a sentence, where the word
        itself would be lower-case.
        """
        variants: dict[str, Span] = {}
        short: dict[str, Span] = {}
        for term, span in terms.items():
            cleaned = _clean(term)
            if len(cleaned) > 2:
                variants.setdefault(cleaned.casefold(), span)
            elif len(cleaned) == 2 and cleaned.isalpha() and cleaned[0].isupper():
                short.setdefault(cleaned, span)
        matches: list[tuple[int, int, Span]] = []
        if variants:
            alternatives = sorted(variants, key=len, reverse=True)
            pattern = regex.compile(
                r"(?<![\p{L}\p{N}])(?:"
                + "|".join(regex.escape(t).replace(r"\ ", r"\s+") for t in alternatives)
                + r")(?![\p{L}\p{N}])",
                regex.IGNORECASE | regex.FULLCASE,
            )
            for m in pattern.finditer(text):
                hit = variants.get(_clean(m.group(0)).casefold())
                if hit is not None:
                    matches.append((m.start(), m.end(), hit))
        if short:
            pattern = regex.compile(
                r"(?<![\p{L}\p{N}\p{M}])(?:"
                + "|".join(regex.escape(t) for t in short)
                + r")(?![\p{L}\p{N}\p{M}])"
            )
            for m in pattern.finditer(text):
                term = m.group(0)
                if term.casefold() in SHORT_WORDS and _sentence_start(text, m.start()):
                    continue
                matches.append((m.start(), m.end(), short[term]))
        protected = [m.span() for m in TOKEN_SPAN.finditer(text)]
        found = []
        for start, end, hit in matches:
            candidate = Span(start, end, hit.entity, hit.score, hit.token)
            if not _overlaps(candidate, protected) and not any(
                p.is_allowed(candidate.entity, text, candidate.start, candidate.end)
                for p in self._packs
            ):
                found.append(candidate)
        return found

    # ---- replacement
    def _token_type(self, entity: str) -> str:
        token_type = self._tokens.get(entity, regex.sub(r"[^A-Z0-9_]", "_", entity.upper()))
        return token_type if TOKEN_TYPE.match(token_type) else "PII"

    def _replace(self, text: str, spans: list[Span]) -> str:
        ordered = sorted(spans, key=lambda s: s.start)
        tokens = [  # assigned in reading order, so numbering follows the text
            s.token
            or self._vault.token_for(self._token_type(s.entity), _clean(text[s.start : s.end]))
            for s in ordered
        ]
        parts: list[str] = []
        cursor = 0
        for span, token in zip(ordered, tokens, strict=True):
            parts.append(text[cursor : span.start])
            parts.append(f"[{token}]")
            cursor = span.end
        parts.append(text[cursor:])
        return "".join(parts)


# --------------------------------------------------------------------------- helpers
def _clean(value: str) -> str:
    return " ".join(value.split())


def _trim(text: str, span: Span) -> Span:
    """Drop surrounding whitespace, format characters and trailing punctuation.

    Format characters (category Cf, e.g. U+2063 that separates pages during ingestion)
    are never part of an entity, so a span cannot run across a page break.
    """
    start, end = span.start, span.end
    while start < end and not text[start].isalnum():
        if text[start] == "+" and start + 1 < end and text[start + 1].isdigit():
            break  # keep the "+" of an international phone number inside the token
        start += 1
    while end > start and (
        text[end - 1] in ",;:.)(]" or text[end - 1].isspace() or _is_format(text[end - 1])
    ):
        end -= 1
    if any(_is_format(c) for c in text[start:end]):  # cut at an inner separator
        end = start + next(i for i, c in enumerate(text[start:end]) if _is_format(c))
        while end > start and text[end - 1].isspace():
            end -= 1
    return Span(start, end, span.entity, span.score, span.token)


def _is_format(char: str) -> bool:
    return unicodedata.category(char) == "Cf"


def _overlaps(span: Span, regions: list[tuple[int, int]]) -> bool:
    return any(span.start < end and start < span.end for start, end in regions)


def _split_caption(text: str, span: Span) -> list[Span]:
    """Split a name or organisation span at the "v." of a case caption.

    NER may read "Wei Zhang v. Borough Council" as one person; the parties are separate
    entities, and the last word of the span ("Council") is not the person's surname.
    """
    if span.entity not in NAME_TYPES | {"ORGANIZATION"}:
        return [span]
    parts: list[Span] = []
    start = span.start
    for m in _CAPTION_SEPARATOR.finditer(text, span.start, span.end):
        parts.append(Span(start, m.start(), span.entity, span.score))
        start = m.end()
    parts.append(Span(start, span.end, span.entity, span.score))
    return [p for p in parts if p.end > p.start]


def _sentence_start(text: str, start: int) -> bool:
    """True if only whitespace or opening quotes separate ``start`` from a sentence end."""
    i = start - 1
    while i >= 0 and (text[i].isspace() or text[i] in "\"'„“‚‘«»(" or _is_format(text[i])):
        i -= 1
    return i < 0 or text[i] in ".!?:;\n"


def _resolve(spans: list[Span]) -> list[Span]:
    """Non-overlapping spans: longest first, then a person over another type, then score.

    NER sometimes labels a person as an organisation or a place ("Jun Yuan v. City
    Council"); when a name rule covers the same text, the person token wins, so the
    lone surname later in the text gets the same token.

    A span inside a kept span is dropped. A span that overlaps a kept span only in part
    widens it to the union: dropping it would leave its other part readable ("Taylor
    Land, TA8" from NER and "TA8 7NN Rossfort" from the postcode rule).
    """
    kept: list[Span] = []
    for span in sorted(
        spans,
        key=lambda s: (-(s.end - s.start), s.entity not in NAME_TYPES, -s.score, s.start),
    ):
        if span.end <= span.start:
            continue
        overlapping = [k for k in kept if span.start < k.end and k.start < span.end]
        if not overlapping:
            kept.append(span)
        elif not any(k.start <= span.start and span.end <= k.end for k in overlapping):
            first = overlapping[0]
            group = [*overlapping, span]
            merged = Span(
                min(s.start for s in group),
                max(s.end for s in group),
                first.entity,
                first.score,
                None,  # the union is a new original: it gets its own token
            )
            kept = [k for k in kept if k not in overlapping] + [merged]
    return kept
