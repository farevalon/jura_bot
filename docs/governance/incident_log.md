# Incident log

> **Requires legal review.** This document provides structure, not legal advice. Status of AI Act harmonised standards/timelines last checked: 2026-12-02.

**Metadata only.** Never record content: no document text, no prompts, no answers, no personal data, no original names behind tokens, no secrets. Refer to users by internal user id or pseudonymous id, and to documents by document id.

The deploying institution keeps its own production log. This file in the repo records project-level incidents (for example from development, staging, eval or reports from institutions) and serves as the template.

## What to log

| Category | Examples |
|---|---|
| `pii-near-miss` | Guard blocked an outgoing payload; a privacy test or user found an unpseudonymized entity; personal data in a log line |
| `guard-block` | `PseudonymizationGuard` rejected a raw `str` or a payload with detected PII |
| `injection` | Prompt-injection attempt detected (in a document or a query) |
| `isolation` | Suspected cross-user access |
| `secret` | Suspected or confirmed key leak (see the runbook in [../security/key_management.md](../security/key_management.md)) |
| `outage` | Ollama, OpenRouter, OCR or app unavailable; degraded answers |
| `quality` | Systematically wrong citations, hallucinations that were reported |
| `misuse` | Use outside the intended purpose |

## Deadlines to check

- Personal-data breach: notify the supervisory authority within 72 hours unless unlikely to result in a risk (GDPR Art. 33); inform data subjects if high risk (Art. 34). The deploying institution, as controller, decides.
- Serious incidents under the AI Act (Art. 73) apply only to high-risk systems; noted in case of reclassification.

## Log

| ID | Detected (UTC) | Category | Severity (low/med/high/critical) | Mode (local/cloud/staging/CI) | Component | Release / model id / prompt id+version | Short description (no content) | Personal data affected? (yes/no/unknown) | Action taken | Notified (who, when) | Linked risk / issue | Closed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| INC-0001 | | | | | | | | | | | | |
