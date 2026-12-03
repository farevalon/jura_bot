# Datasheet: <dataset name>

**Version:** <semver or date> · **Release:** <jura_bot version> · **Location:** <path> · **Last reviewed:** YYYY-MM-DD

Structure: *Datasheets for Datasets* (Gebru et al.).

## 1. Motivation

- For what purpose was the dataset created? Which test or metric uses it?
- Who created it (role), and on whose behalf?

## 2. Composition

- What do the instances represent (documents, questions, annotated spans)? How many, per language and document type?
- Which labels or annotations exist (entity types, gold sources, reference answers)?
- Does it contain personal data? **Must be synthetic only.** How was this ensured (Faker locales `de_DE` / `en_US`, templates)?
- Coverage: entity types per language, document types, scanned vs text, edge cases (OCR noise, hyphenation, tables).
- Known gaps, errors, redundancies.
- Splits (if any).

## 3. Collection process

- How was it generated (templates, Faker, LLM-assisted drafting — which model, which prompt)?
- Who curated it (for the eval golden set: legal experts)? Over what period?

## 4. Preprocessing, cleaning, labelling

- Annotation guidelines; tooling; inter-annotator agreement (if measured).
- For the eval set: the data is pseudonymized fixtures.

## 5. Uses

- Intended uses in Jura Bot; uses to avoid (for example training).
- Could its composition bias results (for example only German civil law)?

## 6. Distribution

- License of the dataset (project license unless stated otherwise).
- Shipped in the repo / package, or not?

## 7. Maintenance

- Owner (role); how to report errors; versioning policy; when the eval baseline must be re-run after a change.

## Change history

| Version | Date | Change |
|---|---|---|
