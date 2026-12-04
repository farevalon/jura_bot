# Transparency notices (AI Act Art. 50)

> **Requires legal review.** This document provides structure, not legal advice. Status of AI Act harmonised standards/timelines last checked: 2026-12-02.

The notices below are the source texts for the UI. In the code they live in `src/jura_bot/i18n/{de,en}.toml` under the keys given here. They must not be hard-coded. When a text changes, update this file and the i18n files in the same PR; `tests/unit/test_rag.py::test_notices_match_the_transparency_page` fails if they differ.

The language follows the UI language. Branding (the institution's name) comes from config; `{app_name}` is a placeholder.

## N1 — AI interaction notice (Art. 50(1))

**Where:** a banner at the top of the Chat page; shown before the first question of every session and kept visible (not dismissable for the session). Also on the login page (cloud) and the start page (local).
**Key:** `notice.ai_interaction`

- **DE:** „Sie nutzen {app_name}, ein KI-System. Antworten werden von einem Sprachmodell automatisch erzeugt und können Fehler enthalten. Prüfen Sie jede Aussage anhand der angegebenen Quellen."
- **EN:** "You are using {app_name}, an AI system. Answers are generated automatically by a language model and may contain errors. Check every statement against the sources shown."

## N2 — AI-generated label on every answer (Art. 50(1), Art. 50(2) as a precaution)

**Where:** directly above each answer or assessment in the chat; in the header of every DOCX/PDF export. The export footer also contains the model id, prompt id and version, and the timestamp.
**Key:** `notice.ai_generated`

- **DE:** „KI-generiert – keine Rechtsberatung. Modell: {model_id} · Prompt: {prompt_id} v{prompt_version} · {timestamp}"
- **EN:** "AI-generated – not legal advice. Model: {model_id} · Prompt: {prompt_id} v{prompt_version} · {timestamp}"

TODO (phase 6, legal review): decide on machine-readable marking for exports (for example document metadata properties).

## N3 — Disclaimer and human oversight

**Where:** below each assessment, next to the "Consulted documents" panel; in the export footer.
**Key:** `notice.disclaimer`

- **DE:** „Diese Einschätzung ist ein Entwurf zur Unterstützung Ihrer Recherche. Sie ersetzt keine Rechtsberatung und keine eigene Prüfung. Vergleichen Sie Zitate mit dem Originaldokument. Als „unbelegt" markierte Aussagen sind durch keine Quelle gestützt."
- **EN:** "This assessment is a draft to support your research. It does not replace legal advice or your own review. Compare quotes with the original document. Statements marked "unsupported" are not backed by any source."

## N4 — Insufficient basis (refusal)

**Where:** instead of an assessment, when no passage passes the relevance threshold.
**Key:** `notice.insufficient_basis`

- **DE:** „In den verfügbaren Dokumenten findet sich keine ausreichende Grundlage für eine Antwort. Es fehlt: {missing}"
- **EN:** "There is not enough basis in the available documents to answer. Missing: {missing}"

## N5 — "Unbelegt" marker

**Where:** inline, next to each claim whose citation failed verification.
**Key:** `notice.unsupported_claim`

- **DE:** „unbelegt"
- **EN:** "unsupported"

## N6 — Excluded uses

**Where:** the About / Help page; the terms of use shown at first login (cloud) or first start (local).
**Key:** `notice.excluded_uses`

- **DE:** „{app_name} ist nicht für den Einsatz durch Gerichte oder Justizbehörden oder in deren Auftrag bestimmt, trifft keine automatisierten Entscheidungen und ersetzt keine Rechtsberatung."
- **EN:** "{app_name} is not intended for use by or on behalf of courts or judicial authorities, makes no automated decisions and does not replace legal advice."

## N7 — Privacy notice at upload

**Where:** the Documents page, above the upload widget.
**Key:** `notice.upload_privacy`

- **DE:** „Personenbezogene Daten werden vor der Verarbeitung pseudonymisiert. Das Sprachmodell sieht nur Platzhalter wie [PERSON_1]. Laden Sie nur Dokumente hoch, die Sie für diesen Zweck verarbeiten dürfen."
- **EN:** "Personal data is pseudonymized before processing. The language model only sees placeholders such as [PERSON_1]. Upload only documents you are allowed to process for this purpose."

Cloud mode, additional sentence (key `notice.upload_privacy_cloud`):
- **DE:** „Die pseudonymisierten Texte werden über OpenRouter an einen Modellanbieter ohne Datenspeicherung übermittelt."
- **EN:** "The pseudonymized texts are sent through OpenRouter to a model provider with zero data retention."

## Placement overview

| Notice | Chat | Documents | Login/Start | About | Export |
|---|---|---|---|---|---|
| N1 | yes | — | yes | yes | — |
| N2 | yes (each answer) | — | — | — | yes |
| N3 | yes | — | — | yes | yes |
| N4 | when it applies | — | — | — | yes |
| N5 | inline | — | — | — | inline |
| N6 | — | — | yes (terms) | yes | — |
| N7 | — | yes | — | — | — |

## Evidence

| Notice | Screenshot (local) | Screenshot (cloud) | Test |
|---|---|---|---|
| N1–N7 | TODO (phase 1) | TODO (phase 5) | TODO (phase 1): UI test asserting that the i18n keys are rendered; `@pytest.mark.req` id to be assigned in `docs/requirements.md` |

Screenshots are stored next to this file under `transparency/` once the UI exists.
