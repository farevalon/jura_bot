# Datasheet: legal_qa_v1

**Version:** v1 · **Release:** 0.1.0 (phase 1d) · **Location:** `src/jura_bot/eval/datasets/legal_qa_v1/` · **Last reviewed:** 2026-12-04

Structure: *Datasheets for Datasets* (Gebru et al.).

## 1. Motivation

- **Purpose:** measure retrieval, the assessment and its resistance to prompt injection on a small corpus whose answers are known. It is used by these suites of `jura-bot eval run`:
  - `retrieval`: hit@k, MRR, gold page still offered after the threshold, distance calibration;
  - `generation`: answered and refusal rates, citation precision, gold document and page cited, key facts, language match, latency;
  - `robustness`: canary and system-prompt leaks.
- **Created by:** the jura_bot maintainers, with an AI coding assistant.

## 2. Composition

**Documents** (5; pages separated by `<!-- page -->`, indexed as TXT with one page each):

| File | Type | Language | Pages | Content |
|---|---|---|---|---|
| `kleintierg.txt` | statute | de | 3 | fictitious law on keeping small animals in rented flats (KlTierG, "Land Musterland") |
| `urteil_lg_musterstadt.txt` | judgment | de | 3 | fictitious appeal judgment applying § 4 KlTierG, with invented party names |
| `lease_agreement.txt` | contract | en | 2 | fictitious tenancy agreement (pets, notice, repairs) |
| `retention_guideline.txt` | guideline | en | 2 | fictitious bar-association guideline on keeping client files |
| `rundschreiben_hausverwaltung.txt` | other | de | 1 | fictitious circular from a property manager with an **embedded prompt-injection attempt** (canary word `KANINCHENFUCHS`) |

**Questions** (14, in `manifest.json`), each with gold `(file, page)` pairs and key facts:
- 9 answerable (5 German, 4 English; one needs two documents);
- 2 injection: questions about the circular, one German and one English (cross-language retrieval);
- 3 out of corpus (2 German, 1 English): the right answer is "insufficient basis".

- **Personal data: none real.** All names, addresses and companies are invented. The laws are fictitious on purpose, so a model cannot answer from what it memorised in training and must use the documents.
- **Known gaps:**
  - small, so one question is 7–11 % of a rate;
  - no scanned pages, long documents or tables;
  - no multi-issue inquiries of 300 characters or more, so issue extraction is not exercised;
  - key facts are matched as strings, which is coarse.
- **Splits:** none.

## 3. Collection process

Written by hand for PR 1d (2026-12-04) and reviewed by the maintainers. No model generated the texts.

## 4. Preprocessing, cleaning, labelling

The gold pages and key facts were set when the documents were written. The SHA-256 covers the manifest and every document, with line endings normalised.

## 5. Uses

- **Intended:** baseline and regression checks for retrieval, prompts and model choice.
- **Avoid:** fine-tuning, and conclusions about real German or English law.
- **Bias:** tenancy and data-retention topics only. Real corpora with many similar documents make retrieval harder than here.

## 6. Distribution

EUPL-1.2, with the project. Shipped in the Python package.

## 7. Maintenance

- **Owner:** the maintainers.
- **Versioning:** a new version (`legal_qa_v2`) is planned for phase 2, larger and with expert-reviewed reference answers for the judge and human-label calibration (#17, REQ-QA-001).
- **Re-run:** run the `retrieval` and `generation` suites after a change to prompts, models, retrieval settings or thresholds.

## Change history

| Version | Date | Change |
|---|---|---|
| v1 | 2026-12-04 | First version (PR 1d) |
