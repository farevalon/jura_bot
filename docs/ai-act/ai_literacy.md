# AI literacy (AI Act Art. 4)

> **Requires legal review.** This document provides structure, not legal advice. Status of AI Act harmonised standards/timelines last checked: 2026-12-02.

Art. 4 requires providers and deployers to take measures so that the people operating and using an AI system have a sufficient level of AI literacy. Jura Bot supports this with a user guide (README and in-app help) and the training outline below. Each **deploying institution** is responsible for training its own staff and keeping its own records. The table at the end is the template.

## Target groups

| Group | Module set | Duration (guide value) |
|---|---|---|
| Users (legal professionals) | M1–M6 | TODO |
| Administrators | M1–M8 | TODO |
| Eval reviewers (legal experts) | M1–M6, M9 | TODO |
| Maintainers / contributors | M1–M9, plus `CLAUDE.md` invariants | TODO |

## Training outline

| Module | Content | Learning goal |
|---|---|---|
| M1 What Jura Bot is | RAG in plain words: search in your own documents, then an LLM writes an answer from the passages found. Local vs cloud mode. | Understands where answers come from. |
| M2 Limits of LLMs | Hallucinations, plausible-sounding errors, outdated or incomplete documents, OCR errors, no knowledge outside the indexed documents, possible language and jurisdiction limits. | Does not trust answers without checking. |
| M3 Reading an assessment | Inline markers [1], [2]; the "Consulted documents" panel (cited vs consulted); verbatim quotes; the "unbelegt" flag; the confidence level; "insufficient basis" answers. | Can check each claim against the source page. |
| M4 Human oversight | No automated decisions; every output is a draft; the user is responsible; checking against the original; when to stop using an answer. | Applies the "verify against the original" rule. |
| M5 Excluded uses | No use by or for courts/judicial authorities; no substitute for legal advice; no profiling; only documents you may process ([intended_purpose.md](intended_purpose.md)). | Recognises excluded uses. |
| M6 Privacy | Mandatory pseudonymization, what tokens like `[PERSON_1]` mean, what the LLM sees, re-identification only in your session, how to report suspected leaks or prompt-injection attempts ([../governance/incident_log.md](../governance/incident_log.md)). | Reports incidents; does not try to bypass pseudonymization. |
| M7 Administration (cloud) | Account lifecycle, roles, budgets, deleting users (crypto-shredding), key handling ([../security/key_management.md](../security/key_management.md)). | Runs the admin tasks safely. |
| M8 Operations | Monitoring metrics ([../ai/monitoring.md](../ai/monitoring.md)), incident handling, model and prompt version changes. | Recognises drift and incidents. |
| M9 Evaluation | Eval rubric (1–5 per criterion plus rationale), the Eval review page, consistency between raters. | Rates answers consistently. |

Materials: TODO (phase 6): user guide in German and English (docs site), short in-app help, a slide deck or video per module, a quiz for M2–M5.

## Training record

Metadata only. Do not record anything beyond what is needed to prove the training took place.

| Date | Person / role (pseudonymous ID allowed) | Group | Modules | Format (in person / e-learning / self-study) | Trainer | Version of materials | Confirmed by |
|---|---|---|---|---|---|---|---|
| TODO | | | | | | | |

Refresher: at least when a new major or minor release changes behaviour visible to users, when the model or provider changes, and TODO (institution) at a regular interval.
