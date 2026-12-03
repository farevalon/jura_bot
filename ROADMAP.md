# Roadmap

The public overview of planned work. Each phase is one milestone and one pull request; details are tracked in [GitHub Issues](https://github.com/farevalon/jura_bot/issues) under the matching milestone. The full design is in [docs/design/0001-initial-design.md](docs/design/0001-initial-design.md).

| Phase | Milestone | Content | Status |
|---|---|---|---|
| 0 | `phase-0-foundation` | License (EUPL-1.2), community files, packaging with extras, CI skeleton, docs (arc42, ADRs, AI Act, security), design record | in progress |
| 1 | `phase-1-core-local` | Core (interfaces, registry, pipeline, CLI), pseudonymizer and vault, ingestion, indexing, assessment pipeline, local Streamlit app, prompts, skills | planned |
| 2 | `phase-2-validation` | Validate PDF extraction, OCR, pseudonymization (privacy suite), embeddings and RAG with Ollama; first eval baseline | planned |
| 3 | `phase-3-cloud` | Cloud entry point, OpenRouter (ZDR) behind the guard, usage and cost tracking | planned |
| 4 | `phase-4-multi-user` | Authentication, isolation, admin and eval-review pages, security and prompt-injection tests, key management | planned |
| 5 | `phase-5-deploy` | Docker, Caddy, HTTPS, hardening, ZAP, TLS/header checks, pentest checklist | planned |
| 6 | `phase-6-windows` | Windows installer and desktop shortcut; AI Act documentation finalised; v1.0.0 | planned |
| 7 | `phase-7-release` | PyPI with provenance, docs site, example plugin, Zenodo DOI, OpenSSF Scorecard | planned |

## Backlog from the design review

Each item becomes an issue. Its design goes into the destination named here; once shipped it appears in the CHANGELOG. Items deferred past a release move to arc42 ch. 11 or the risk register.

| Area | Item | Phase | Destination |
|---|---|---|---|
| Data lifecycle | Per-user export and deletion; retention job; backup and restore scripts | 4–5 | DPIA |
| Data lifecycle | **Open:** retention periods (to be set by the deploying institution's DPO) | 4 | DPIA |
| Data lifecycle | **Open:** erasure of one data subject across a user's documents (the vault knows the token's occurrences) | 4 | ADR + DPIA |
| Key management | Envelope encryption, rotation, crypto-shredding, keyring locally, Docker secrets / SOPS in cloud | 1, 4 | ADR-0009, key_management.md |
| Schema evolution | `jura-bot migrate`; re-index on embedding-model change | 1–2 | ADR |
| Reproducibility | Ollama models pinned by tag and digest; prompt and model ids stored with every answer | 2–3 | ADR |
| Ops | JSON logs without content, healthchecks, login rate limiting (**open:** Caddy plugin vs. app-level), fail2ban/ufw notes | 5 | arc42 ch. 10 |
| Security | **Open:** runtime prompt-injection detector feeding the incident log | 4 | llm_top10.md |
| Security | **Open:** where trivy, ZAP and Scorecard run; definition of "staging" | 5 | cicd.md |
| Accessibility | WCAG 2.1 AA / BITV 2.0; accessibility statement | 1, 6 | arc42 ch. 10 |
| i18n | UI strings in `ui/i18n/{de,en}.toml` | 1 | — |
| Configuration | Documented examples; startup validation; `jura-bot doctor` | 1 | — |
| Performance | Background ingestion with progress; configurable batch size and OCR DPI | 2 | arc42 ch. 10 |
| Performance | **Open:** hardware targets (proposed: laptop ≥ 16 GB RAM; VM 4 vCPU / 16 GB, no GPU) | 2 | arc42 ch. 10 |
| Models | **Decided** (ADR-0016): the cloud default is `openai/gpt-6-luna`; developer-mode model dropdown with a ZDR filter. **Open:** the local default (proposed `qwen3:8b`), confirmed in phase 2 | 1–3 | ADR-0016, model cards |
| RAG | **Open:** relevance threshold, citation-failure retry ratio, fuzzy-match threshold (proposed 0.9) | 2 | ADR-0007 |
| Supply chain | Dependabot, SHA-pinned actions, signed tags, OpenSSF Scorecard | 0, 7 | — |
