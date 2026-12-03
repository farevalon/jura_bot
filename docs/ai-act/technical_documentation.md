# Technical documentation (Annex IV structure, voluntary)

> **Requires legal review.** This document provides structure, not legal advice. Status of AI Act harmonised standards/timelines last checked: 2026-12-02.

Jura Bot is not classified as high risk ([risk_classification.md](risk_classification.md)), so Annex IV is not mandatory. It is followed voluntarily, to support traceability and a possible reclassification. Sections point to the living docs instead of copying them. It will be finalised in phase 6.

**Release:** TODO (phase 6) · **Date:** TODO · **Owner:** TODO

## 1. General description of the AI system

| Item | Content |
|---|---|
| (a) Intended purpose, provider, version | [intended_purpose.md](intended_purpose.md); provider: Jura Bot maintainers (see `MAINTAINERS.md`); version: `jura_bot.__version__`, see `CHANGELOG.md` |
| (b) Interaction with other hardware/software | Ollama (local LLM and embeddings), OpenRouter (cloud LLM), Tesseract (OCR), Chroma (vector store), SQLite, Caddy (TLS reverse proxy), Windows Credential Manager via `keyring` |
| (c) Versions of relevant software, update requirements | `uv.lock`; Ollama models pinned by tag and digest in config; prompt versions in [../ai/prompt_registry.md](../ai/prompt_registry.md); SBOM (CycloneDX) per release |
| (d) Forms in which it is placed on the market | PyPI package `jura-bot` with extras (`ui`, `ocr`, `cloud`, `export`, `eval`, `dev`, `all`); Docker deployment (`deploy/`); Windows installer (`packaging/windows/`) |
| (e) Hardware | Local: Windows laptop, RAM and model-size requirements TODO (phase 6); cloud: VM with Docker, TODO (phase 5) |
| (f) Screenshots / illustrations of the UI | TODO (phase 6), see [transparency.md](transparency.md) |
| (g) Instructions for use | README user section, user and admin guides (DE/EN) on the docs site — TODO (phase 6) |

## 2. Elements of the system and development process

| Item | Content |
|---|---|
| (a) Development methods, use of pre-trained systems | Uses pre-trained models only; no training or fine-tuning. See [../ai/model_cards/](../ai/model_cards/README.md). Development with AI assistance (Claude Code), with sessions recorded under `docs/development/sessions/` |
| (b) Design specifications, general logic, key choices | [../ai/system_card.md](../ai/system_card.md); arc42 (`docs/architecture/arc42.md`); ADRs (`docs/architecture/adr/`); initial design `docs/design/0001-initial-design.md`. Key choices: mandatory pseudonymization before embedding and before any LLM; guard around every chat model; hybrid retrieval (BM25 + bge-m3, RRF) with a local cross-encoder reranker; quotes verified in code; re-identification only after the LLM, per user |
| (c) System architecture | C4 diagrams in `docs/architecture/c4/`; per-user storage `DATA_DIR/users/<user_id>/{chroma,vault.db,meta.db}` |
| (d) Data requirements, datasheets | [../ai/datasheets/](../ai/datasheets/README.md): eval golden set, pseudonymization corpus, fixtures. All synthetic (Faker), no real personal data |
| (e) Human oversight measures (Art. 14 style) | Citations with verified quotes; "unbelegt" flags; confidence level; refusal when context is insufficient; disclaimer; no automated decisions; AI-literacy training |
| (f) Predetermined changes | Prompt versions can be selected in config (rollback / A/B) but not edited in production; model changes require eval and a review of the model cards |
| (g) Validation and testing procedures | [../testing/test_strategy.md](../testing/test_strategy.md); eval reports [../ai/eval_reports/](../ai/eval_reports/README.md) |
| (h) Cybersecurity measures | [../security/threat_model.md](../security/threat_model.md), [../security/asvs_checklist.md](../security/asvs_checklist.md), [../security/llm_top10.md](../security/llm_top10.md), [../security/key_management.md](../security/key_management.md), pentest reports |

## 3. Monitoring, functioning and control

- Capabilities and limits of performance: TODO (phase 2/6), from the eval reports (retrieval recall@k, MRR, context precision; faithfulness, citation precision/recall, refusal rate, language match).
- Expected accuracy for specific groups: German and English legal texts; other languages and jurisdictions are not evaluated.
- Foreseeable unintended outcomes and risks: [../governance/risk_register.md](../governance/risk_register.md).
- Human oversight measures: see 2(e).
- Input data specifications: PDF, scanned PDF, TXT; limits on size, page count and magic bytes. Concrete values TODO (phase 1).

## 4. Appropriateness of the performance metrics

Metrics and thresholds: [../testing/test_strategy.md](../testing/test_strategy.md). Rationale for each metric: TODO (phase 2).

## 5. Risk management

[../governance/risk_register.md](../governance/risk_register.md) (ISO/IEC 23894 / NIST AI RMF style), [../governance/dpia.md](../governance/dpia.md).

## 6. Relevant changes over the lifecycle

`CHANGELOG.md` (Keep a Changelog, SemVer), ADRs, prompt registry, model-card history.

## 7. Harmonised standards and other specifications applied

| Standard / specification | Status |
|---|---|
| Harmonised standards under the AI Act | TODO: none published and cited in the OJ as of the last check (2026-12-02) — verify |
| ISO/IEC 23894 (AI risk management), NIST AI RMF | Used as structure for the risk register |
| ISO/IEC 42001 | Not applied |
| OWASP ASVS 5.0 L2, OWASP Top 10 for LLM Applications 2025 | Applied (security checklists) |
| WCAG 2.1 AA / BITV 2.0 | Planned (accessibility) |

## 8. EU declaration of conformity

Not applicable (not high risk). Would be required if reclassified.

## 9. Post-market monitoring

[../ai/monitoring.md](../ai/monitoring.md), [../governance/incident_log.md](../governance/incident_log.md).

## Record-keeping (logging)

Audit log with metadata only: user id, timestamp, model id, prompt id, version and SHA-256, document ids and versions used. No content. The usage ledger stores tokens, cost, model and latency. Retention: TODO, see [../governance/dpia.md](../governance/dpia.md).
