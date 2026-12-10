# Requirements

Numbered requirements derived from the specification prompts. Sources are the session records in `docs/development/sessions/`; the design is in [design/0001](design/0001-initial-design.md).

Each requirement is linked to the tests that prove it with `@pytest.mark.req("<ID>")`. `scripts/trace_matrix.py` (phase 1) generates the traceability matrix, and CI fails if a requirement marked **must** has no test.

Source key: **P*n*** = prompt *n* and **Q*n*** = clarifying decision *n* in [2026-12-02-initial-design](development/sessions/2026-12-02-initial-design.md).

| ID | Requirement | Priority | Source | Design / ADR | Tests (phase) |
|---|---|---|---|---|---|
| **Functional** | | | | | |
| REQ-FUN-001 | A user submits a legal question or case description in natural language. | must | P8 | arc42 §6 | phase 1 |
| REQ-FUN-002 | The system answers from the user's indexed documents only, as a structured assessment. | must | P2, P8 | ADR-0007 | phase 1 |
| REQ-FUN-003 | Every assessment lists the consulted documents with page and quoted passage (citations). | must | P8 | ADR-0007 | phase 1 |
| REQ-FUN-004 | Citations are verified in code; unverifiable claims are flagged "unbelegt". | must | P8 (design) | ADR-0007 | phase 2 |
| REQ-FUN-005 | If the documents give insufficient basis, the system says so and does not invent an answer. | must | P8 (design) | ADR-0007 | phase 2 |
| REQ-FUN-006 | PDF and TXT documents can be uploaded and indexed. | must | P2 | arc42 §5 | phase 1 |
| REQ-FUN-007 | Scanned PDFs are processed with OCR (German and English). | must | P2, Q1 | arc42 §5 | phase 2 |
| REQ-FUN-008 | Documents can be replaced by newer versions; the index reflects the current version. | should | P8 | arc42 §8 | phase 2 |
| REQ-FUN-010 | The default cloud LLM is OpenAI GPT-6 Luna (OpenRouter, ZDR). | must | 2026-12-03 session | ADR-0016 | phase 3 |
| REQ-FUN-011 | In developer mode, a Settings dropdown offers other models, including open-weight models. In the cloud it lists only models that support ZDR and structured output; locally it lists the installed Ollama models. | must | 2026-12-03 session | ADR-0016 | phase 1, 3 |
| REQ-FUN-009 | German and English documents and questions are supported. | must | Q1 | arc42 §2 | phase 2 |
| **Privacy** | | | | | |
| REQ-PRIV-001 | Pseudonymization is mandatory in both local and cloud mode and cannot be disabled. | must | P3 | ADR-0003 | phase 1 |
| REQ-PRIV-002 | No original personal data reaches any LLM, the vector store or the logs. | must | P2, P3 | ADR-0004 | phase 2 |
| REQ-PRIV-003 | Re-identification happens only after the LLM step, only in the owning user's session. | must | design | ADR-0004 | phase 2 |
| REQ-PRIV-004 | Cloud embeddings are computed on the VM; no document text leaves the VM for indexing. | must | Q2 | ADR-0005 | phase 3 |
| REQ-PRIV-005 | Cloud LLM calls use OpenRouter with zero data retention and data collection denied. | must | P2 | ADR-0014 | phase 3 |
| REQ-PRIV-006 | Pseudonymization recall ≥ 0.99 for structured identifiers and ≥ 0.95 for names, organisations and addresses on the golden corpus. | must | P3 | test strategy, ADR-0023 | phase 1d: measured by `jura-bot eval run` (`pii_corpus_v1`, per entity type and name origin); harness tested in `tests/unit/test_eval_harness.py`; gate finalised in phase 2 |
| REQ-PRIV-007 | In local mode the app connects only to this machine (loopback) at runtime: no telemetry, tracing, remote models or downloads; downloads happen only in explicit set-up steps. | must | P3 | ADR-0024 | phase 1: `tests/security/test_local_offline.py` (socket guard over the local pipeline, per-library checks) |
| **Deployment & usability** | | | | | |
| REQ-DEP-001 | Local mode runs on a Windows laptop with Ollama and starts from a desktop icon. | must | P2 | arc42 §7 | phase 6 |
| REQ-DEP-002 | Cloud mode runs on a VM with Docker, behind a reverse proxy with HTTPS. | must | P2 | ADR-0010 | phase 5 |
| REQ-DEP-003 | Usable by non-programmers: no command line needed for normal use. | must | P2 | arc42 §10 | phase 6 |
| **Security** | | | | | |
| REQ-SEC-001 | The cloud supports multiple users with app-managed accounts. | must | P2, Q3 | ADR-0008 | phase 4 |
| REQ-SEC-002 | Each user's documents, vectors and vault are isolated from other users. | must | P2 | ADR-0006 | phase 4 |
| REQ-SEC-003 | Prompt-injection, security and penetration tests exist and pass before release. | must | P3 | llm_top10, ASVS | phase 4–5 |
| REQ-SEC-004 | Keys and secrets are managed according to docs/security/key_management.md. | must | P10 | ADR-0009 | phase 4 |
| **Quality, evaluation & traceability** | | | | | |
| REQ-QA-001 | LLM evaluation combines LLM-as-judge, human-as-judge and a hybrid calibration. | must | P3 | test strategy, ADR-0023 | phase 1d: code metrics, report and history (`jura-bot eval run`, `tests/unit/test_eval_harness.py`, `test_eval_metrics.py`); judge and human labels phase 2 |
| REQ-QA-002 | Every answer records model id, prompt id/version/hash for reproducibility. | must | P12 | ADR-0015 | phase 3 |
| REQ-QA-003 | Runtime token usage and cost are tracked per user and request. | must | P3 | arc42 §8 | phase 3 |
| REQ-QA-004 | Development tokens, cost and hours are recorded in CHANGELOG.md per release. | must | P3 | CONTRIBUTING | phase 0 (process) |
| REQ-QA-005 | Specification prompts of each session are recorded (curated, redacted) in the repository. | must | P12 | this file | phase 0 (process) |
| **Governance & openness** | | | | | |
| REQ-GOV-001 | Documentation follows EU AI Act recommendations (intended purpose, risk classification, transparency, AI literacy, technical documentation). | must | P3, P4 | docs/ai-act | phase 0–6 |
| REQ-GOV-002 | The project is an installable Python package that other institutions can share, fork and extend. | must | P6, Q7 | ADR-0012 | phase 7 |
| REQ-GOV-003 | Licensed under EUPL-1.2; contributions certified with DCO. | must | Q5, Q6 | ADR-0011 | phase 0 (CI) |
| REQ-GOV-004 | Architecture is documented with Mermaid diagrams. | must | P6 | arc42, c4 | phase 0 |
| REQ-GOV-005 | The documentation is published as one website on GitHub Pages in the Read the Docs style, with a user guide for non-coders and the developer and compliance documentation; the README has a short version of the user guide. The documentation of each release stays available with its git tag. | must | 2026-12-03 session; revised 2026-12-10 | ADR-0017, ADR-0027 | phase 1 (CI: strict build) |
| REQ-GOV-007 | The user guide explains how to use jura_bot and what it does in plain language, without naming models, providers, libraries or technical concepts; it still states that answers are AI-generated and not legal advice. | must | 2026-12-03 session | ADR-0018 | phase 1 (test) |
| REQ-GOV-006 | A developer setup guide and a Windows setup script let a contributor reach a passing `jura-bot doctor`, keeping the tools, models and caches on a chosen drive. | should | 2026-12-03 session | ADR-0017 | phase 1 (CI: script dry run) |
