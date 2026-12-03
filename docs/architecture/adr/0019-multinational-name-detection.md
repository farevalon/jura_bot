---
status: approved
---

# 0019 – Detect names of any origin with a layered detector, measured per origin

## Status

Accepted.

## Date

2026-12-03

## Context

jura_bot is used by people of many nationalities, so documents contain names from many languages and scripts (for example Turkish, Polish, Ukrainian, Arabic, Vietnamese). A name that is not detected reaches the language model (REQ-PRIV-002, risk R01).

A probe with synthetic German legal text in PR 1a showed:
- the German spaCy model (`de_core_news_lg`) finds common and many foreign names, but misses invented or rare names and some company names;
- running the **English** model on German text marks legal words such as "Kläger", "Zeugin" or "Az" as persons. A union of both languages therefore lowers precision without a reliable gain;
- German capitalises every noun, so a naïve "capitalised word after *Kläger*" rule would mark "Schadensersatz" as a name.

Installing more spaCy languages does not help: the document language decides the model, not the origin of the names in it.

## Decision

Pseudonymization uses **layers**, each catching what the others miss (`privacy/pseudonymizer.py`, `plugins/de_law`):

1. **One NER model per text**, chosen by language detection (German or English). Short, ambiguous text runs both models. Long text in another language **fails closed** (`UnsupportedLanguageError`) and is not indexed until a language pack exists.
2. **Legal-context rules**, Unicode-aware (`\p{Lu}` and so on, so Latin, Cyrillic and Greek names match): a name after an honorific (*Herr, Frau, Mr, Ms, geb., vertreten durch*) may be one word; after a party or procedural role (*Kläger, Beklagte, Zeugin, plaintiff, witness* …) it needs two or more words, and frequent legal nouns are excluded.
3. **Deterministic patterns** for structured identifiers, and companies recognised by their legal form (GmbH, AG, e.V., Ltd …).
4. **Document-level propagation**: once a name is detected, every other occurrence is replaced too, including the surname alone and "Surname, Given"; a surname shared by two people gets its own token. Originals already in the user's vault propagate to later documents.
5. **A per-user always-pseudonymize list**, stored encrypted in the vault, for names the detectors miss (editable in the app from PR 1e).
6. **Measurement per origin**: the evaluation suite (PR 1d) embeds Faker names from about 15 locales and reports recall per name origin, with a minimum per group (AI Act Art. 10 and 15). PR 1a already runs a Hypothesis test over 17 locales in legal contexts.

A **multilingual transformer NER** (for example a GLiNER PII model through Presidio) is **deferred**: it is evaluated in PR 1d against the per-origin recall. It is adopted only as an additional, local, optional detector if it raises recall for the weak groups without an unacceptable loss of precision or speed, and only after its licence and size have been checked.

## Consequences

- Positive: high recall in legal contexts independent of name origin; deterministic, testable rules; no extra model download.
- Positive: tokens stay consistent within and across documents, which helps the model reason about who did what.
- Negative: **names in scripts without capital letters** (Arabic, Persian, Chinese characters) rely on NER, propagation and the always-list only. This is the weakest group and is reported separately (risk R13).
- Negative: a surname alone is re-identified as the full name on screen ("Müller" is shown as "Hans Müller").
- Negative: some over-pseudonymization (risk R14), for example a common word that is also a known surname.

## Alternatives considered

- **Union of German and English NER on every text**: rejected after the probe (false positives on legal vocabulary).
- **More spaCy languages**: rejected; the document language, not the name origin, selects the model.
- **Transformer NER now**: deferred to the evaluation in PR 1d, so the decision rests on measured per-origin recall rather than on expectations.
- **Dictionary of first names and surnames**: rejected; no list covers every origin, and lists carry their own bias.

## Links

- [ADR-0003](0003-mandatory-pseudonymization-in-all-modes.md), [ADR-0004](0004-pseudonymize-before-embedding-and-llm.md), [ADR-0009](0009-envelope-encryption-for-vault.md)
- [Risk register](../../governance/risk_register.md) R01, R13, R14
- REQ-PRIV-001, REQ-PRIV-002, REQ-PRIV-006
- Tests: `tests/privacy/test_pseudonymizer.py`, `tests/unit/test_de_law.py`
