# jura_bot – Architecture Documentation (arc42)

Status: living document. Source of truth for the original reasoning: [`docs/design/0001-initial-design.md`](../design/0001-initial-design.md).
Decisions: [ADR index](adr/README.md). Diagrams: [C4](c4/context.md), [data model](data_model.md), [CI/CD](cicd.md).

> The project is currently a scaffold. This document describes the **target** architecture approved in the initial design. Items marked "Open – see ROADMAP" are not decided yet.

---

## 1. Introduction and Goals

### 1.1 Requirements overview

jura_bot is a retrieval-augmented generation (RAG) assistant for legal documents (PDF, scanned PDF, TXT; German and English), built for people who do not program.

Core use case: a user writes a legal question or describes a case. jura_bot searches the documents indexed **for that user** and returns a structured legal assessment (summary, issues, conclusion, open questions, confidence) in which every claim is backed by a verified citation (document, page, verbatim quote), or explicitly flagged as "unbelegt".

One shared, importable core serves two deployments:

| Mode | Where | LLM | Embeddings | Users |
|---|---|---|---|---|
| Local | Windows laptop, started from a desktop icon | Ollama (local) | Ollama `bge-m3` (local) | single user, no login |
| Cloud | VM with Docker and public IP, HTTPS via Caddy | OpenRouter (ZDR, no data collection) | Ollama `bge-m3` container on the VM | several users, app-managed logins, per-user isolation |

Main functional requirements:

- Ingest documents: validate, extract text (OCR per page if needed), pseudonymize, chunk, embed, store per user. Originals are discarded after processing.
- Answer legal inquiries with structured assessments and code-verified citations; refuse when the indexed documents give insufficient basis.
- Keep the document set current (metadata, versions, deduplication by content hash).
- Record usage and cost per user and request; admin features in cloud mode (users, budgets, eval review).
- Optional export of assessments as DOCX/PDF with model, prompt version and timestamp.

Detailed, numbered requirements live in `docs/requirements.md` (REQ ids).

### 1.2 Quality goals

| Priority | Quality goal | Motivation |
|---|---|---|
| 1 | **Privacy** | Pseudonymization is mandatory in both modes and cannot be turned off. No original personal data in the vector store, in any LLM call, or in logs. |
| 2 | **Traceability / citations** | Every claim links to a document, page and verbatim quote verified in code; every answer records model id, prompt id/version/hash and document versions. |
| 3 | **Usability for non-programmers** | Desktop icon locally, browser in the cloud, clear error messages (`jura-bot doctor`), German and English UI. |
| 4 | **Portability local/cloud** | One core, two thin entry points; same embedding model in both modes. |
| 5 | **Extensibility** | Other institutions can reuse the core with their own UI, models or jurisdiction via Protocols and entry-point plugins, without forking. |

### 1.3 Stakeholders

| Role | Expectations |
|---|---|
| Legal professionals (end users) | Correct, sourced assessments; their own documents stay private; simple UI. |
| Administrators (cloud) | Manage users, budgets and evals; simple, secure operation. |
| Data protection officer / legal review | DPIA, Art. 32 TOMs, retention and deletion, AI Act classification and transparency. |
| Legal experts (evaluators) | Rate answers in the Eval review page; curate the golden set. |
| Contributing institutions | Stable public API, plugins for jurisdictions/providers, EUPL-1.2 licensing. |
| Maintainers and contributors (incl. Claude Code as AI pair programmer) | Clear architecture, ADRs, tests that prove the invariants, doc gate. |

---

## 2. Architecture Constraints

| Constraint | Description |
|---|---|
| Python 3.12 | `requires-python = ">=3.12"`, no upper bound; CI and Docker on 3.12 (spaCy, torch, OCR wheels). See [ADR-0002](adr/0002-python-3-12.md). |
| License EUPL-1.2 | SPDX headers, REUSE compliance in CI, DCO sign-off. AGPL dependencies (e.g. PyMuPDF) avoided. See [ADR-0011](adr/0011-eupl-1-2-and-dco.md). |
| Mandatory pseudonymization | In local and cloud mode; not configurable. See [ADR-0003](adr/0003-mandatory-pseudonymization-in-all-modes.md). |
| No external tracing | No LangSmith or other SaaS tracing (only self-hosted would be acceptable). See [ADR-0013](adr/0013-no-external-tracing.md). |
| EU AI Act | Intended purpose excludes judicial/authority use (would be high risk, Annex III no. 8); Art. 50 transparency, Art. 4 AI literacy, human oversight, record-keeping. |
| GDPR | Pseudonymized data is still personal data: DPIA (Art. 35), TOMs (Art. 32), DPA and ZDR with OpenRouter, per-user deletion, retention policy. |
| No real data in the repo | Fixtures are synthetic only (Faker); enforced by gitleaks custom rule and review. |
| Tooling | uv, ruff, mypy, pytest, pre-commit, GitHub Actions, mkdocs-material. |

---

## 3. System Scope and Context

```mermaid
flowchart LR
  user(["Legal professional"]) -->|browser| app["Jura Bot"]
  admin(["Administrator"]) -->|"manage users, evals"| app
  app -->|"pseudonymized prompts only"| openrouter[("OpenRouter LLM API<br/>ZDR, no data collection")]
  app -->|"local inference / embeddings"| ollama[("Ollama<br/>LLM + embeddings")]
  docs[/"PDF, scanned PDF, TXT"/] --> user
```

| Neighbour | Interface | Data exchanged |
|---|---|---|
| Legal professional | Browser (Streamlit UI) | Uploads, inquiries; re-identified assessments with sources |
| Administrator | Browser (admin pages), `jura-bot` CLI | User management, budgets, eval reviews |
| OpenRouter (cloud only) | HTTPS, OpenAI-compatible API, provider `{data_collection: "deny", zdr: true}` | Pseudonymized prompts and responses, usage/cost |
| Ollama | HTTP (local or VM-internal) | Pseudonymized text for embeddings; LLM calls in local mode |

Details: [C4 context](c4/context.md).

---

## 4. Solution Strategy

| Goal | Approach |
|---|---|
| Privacy | Pseudonymize **before** embedding and before any LLM call; the LLM only sees tokens such as `[PERSON_3]`. Re-identification happens after the LLM, in the user's session, from that user's vault only ([ADR-0004](adr/0004-pseudonymize-before-embedding-and-llm.md)). A `PseudonymizationGuard` wraps every chat model in both modes. |
| Traceability | Structured output schema with `CitationRef`; quotes verified in code (rapidfuzz), unverifiable claims flagged "unbelegt" ([ADR-0007](adr/0007-hybrid-retrieval-and-code-verified-citations.md)); versioned runtime prompts ([ADR-0015](adr/0015-versioned-runtime-prompts.md)). |
| Retrieval quality | Hybrid retrieval (BM25 + dense `bge-m3`, reciprocal rank fusion), local cross-encoder rerank, relevance threshold, sufficiency check. |
| Isolation | Per-user directory, Chroma collection and vault ([ADR-0006](adr/0006-chroma-collection-per-user.md)); envelope encryption with per-user DEKs ([ADR-0009](adr/0009-envelope-encryption-for-vault.md)). |
| Portability | Streamlit-free core with a `Pipeline` facade; thin `apps/local.py` and `apps/cloud.py`; same embedding model in both modes ([ADR-0005](adr/0005-ollama-embeddings-on-vm.md)). |
| Extensibility | `typing.Protocol` interfaces, entry-point registry, PyPI package with extras ([ADR-0012](adr/0012-pypi-package-with-extras.md)). |
| Security | App-managed auth with argon2id ([ADR-0008](adr/0008-app-managed-auth-argon2id.md)), Caddy TLS reverse proxy ([ADR-0010](adr/0010-caddy-reverse-proxy-tls.md)), OWASP ASVS L2 + LLM Top 10 test suites. |

---

## 5. Building Block View

### 5.1 Layering

The importable core (`jura_bot`) runs **without Streamlit**. UI and deployment-specific entry points sit on top and depend only on `ui` and `pipeline`.

```mermaid
flowchart TD
  apps["apps<br/>local.py, cloud.py"] --> ui["ui<br/>Streamlit pages, i18n (ui extra)"]
  apps --> pipeline
  cli["cli<br/>jura-bot"] --> pipeline
  ui --> pipeline["pipeline<br/>Pipeline facade"]
  pipeline --> ingestion["ingestion<br/>loaders, OCR"]
  pipeline --> privacy["privacy<br/>recognizers, pseudonymizer, vault"]
  pipeline --> indexing["indexing<br/>chunking, embeddings, vectorstore"]
  pipeline --> rag["rag<br/>prompts, assessment"]
  pipeline --> llm["llm<br/>factory, guard, usage"]
  pipeline --> auth["auth<br/>users, session"]
  pipeline --> storage["storage<br/>paths, db"]
  subgraph contracts ["Contracts and extension"]
    interfaces["interfaces<br/>typing.Protocol"]
    registry["registry<br/>entry points"]
    plugins["plugins<br/>de_law"]
  end
  ingestion -.-> interfaces
  privacy -.-> interfaces
  indexing -.-> interfaces
  rag -.-> interfaces
  llm -.-> interfaces
  auth -.-> interfaces
  storage -.-> interfaces
  registry -.-> interfaces
  plugins -.->|"registered via"| registry
```

Below the core: `deploy/` (Dockerfile, compose, Caddyfile), `packaging/windows/` (launcher, Inno Setup installer), `tests/`, `docs/`.

### 5.2 Modules (`src/jura_bot/`)

| Module | Responsibility |
|---|---|
| `__init__.py` | Public API re-exports (`Pipeline`, `Settings`, `Pseudonymizer`, ...) and `__version__`. SemVer applies to exactly this surface. |
| `py.typed` | PEP 561 marker. |
| `interfaces.py` | Protocols: Loader, OCREngine, Recognizer pack, Pseudonymizer, Vault, EmbeddingProvider, VectorStore, ChatProvider, UsageSink, AuthBackend. |
| `registry.py` | Plugin discovery via entry points `jura_bot.recognizers`, `jura_bot.llm_providers`, `jura_bot.vectorstores`. |
| `pipeline.py` | `Pipeline` facade: `ingest(user, file)`, `assess(user, inquiry)` – what UI and CLI call. |
| `cli.py` | `jura-bot` CLI: ingest, ask, eval, users (admin), migrate, doctor, keys rotate. |
| `config.py` | `Settings` (pydantic-settings, `.env`, `*_FILE` secrets): `APP_MODE=local|cloud`, models, paths. |
| `prompts/` | Runtime prompt files with versioned front matter (package data). |
| `migrations/` | Numbered SQL migrations (`schema_version` table). |
| `storage/paths.py` | Only place that resolves paths: `DATA_DIR/users/<user_id>/{chroma,vault.db,meta.db}`. |
| `storage/db.py` | SQLite helpers: users DB, per-user document metadata, usage ledger. |
| `ingestion/loaders.py` | `load_pdf` / `load_txt` -> `list[PageText]`; upload validation (size, magic bytes, page limit). |
| `ingestion/ocr.py` | Per-page OCR fallback: pypdfium2 render -> pytesseract `deu+eng`. |
| `privacy/recognizers.py` | Presidio custom recognizers (IBAN, DE phone, Steuer-ID, Aktenzeichen, address/PLZ, birth dates, e-mail, plates, Sozialversicherungsnr.). |
| `privacy/pseudonymizer.py` | Presidio + spaCy (`de_core_news_lg`, `en_core_web_lg`), langdetect; consistent tokens; returns frozen `PseudonymizedText`. |
| `privacy/vault.py` | Per-user token <-> original map, envelope-encrypted (AES-GCM, per-user DEK); `reidentify()` for display only. |
| `indexing/chunking.py` | Legal separators (§, Art., Abs., headings), page metadata preserved. |
| `indexing/embeddings.py` | Ollama embeddings (`bge-m3`) in both modes. |
| `indexing/vectorstore.py` | langchain-chroma, one collection per user; accepts only `PseudonymizedText`. |
| `llm/factory.py` | ChatOllama (local) or OpenRouter via ChatOpenAI(base_url) with ZDR provider settings (cloud). |
| `llm/guard.py` | `PseudonymizationGuard`: rejects raw `str`, re-scans outgoing payload, blocks on detected PII. |
| `llm/usage.py` | Token/cost ledger per user and request. |
| `rag/prompts.py` | Loads prompts; context in delimiters, marked as untrusted data. |
| `rag/assessment.py` | Inquiry -> issues -> hybrid retrieval -> sufficiency check -> structured assessment -> citation verification -> re-identification. |
| `auth/users.py` | argon2id hashing, roles admin/user, lockout, password policy (cloud only). |
| `auth/session.py` | Login gate, idle timeout, logout. |
| `ui/` | `[ui]` extra: app, pages (Chat, Documents, Usage, Admin, Eval review), `i18n/{de,en}.toml`, configurable branding. |
| `apps/local.py`, `apps/cloud.py` | Streamlit entry points (import only `ui` + `pipeline`). |
| `plugins/de_law/` | Built-in recognizer pack for German legal identifiers (reference plugin). |

Component-level dependencies: [C4 components](c4/components.md).

---

## 6. Runtime View

### 6.1 Ingestion

```mermaid
sequenceDiagram
  actor U as User
  participant UI as Streamlit
  participant P as Pipeline
  participant X as Loader/OCR
  participant S as Pseudonymizer+Vault
  participant E as Embeddings
  participant V as VectorStore(user)
  U->>UI: upload PDF/TXT
  UI->>P: ingest(user, file)
  P->>X: validate + extract (OCR if page text < threshold)
  X-->>P: pages
  P->>S: pseudonymize(pages)
  S-->>P: PseudonymizedText (+ encrypted mapping)
  P->>E: embed(chunks)
  P->>V: add(chunks, metadata)
  P-->>UI: done (original discarded)
```

A new version of an existing document replaces its old chunks; identical content is deduplicated by content hash.

### 6.2 Legal assessment query (trust boundary)

```mermaid
sequenceDiagram
  actor U as User
  participant P as Pipeline
  participant S as Pseudonymizer+Vault
  participant V as VectorStore(user)
  participant G as PseudonymizationGuard
  participant L as LLM (Ollama / OpenRouter)
  U->>P: legal inquiry
  P->>S: pseudonymize(inquiry)
  P->>G: extract legal issues + norms
  G->>L: tokens only
  L-->>P: issues
  loop each issue
    P->>V: hybrid retrieve (BM25 + dense, RRF) + rerank
  end
  alt no passage above threshold
    P-->>U: "insufficient basis" + what is missing
  else
    P->>G: assessment prompt (issues, delimited passages)
    G->>G: reject raw str, re-scan for PII
    G->>L: tokens only
    L-->>G: structured Assessment with [PERSON_n] tokens
    G-->>P: Assessment + usage
    P->>P: verify each quote against cited chunk/page, flag "unbelegt"
    P->>S: reidentify(assessment, excerpts) for this user only
    P-->>U: assessment + consulted documents (cited/consulted) + AI notice
  end
```

If more than a threshold of citations fail verification, the assessment is generated again once. The threshold values are Open – see ROADMAP.

---

## 7. Deployment View

### 7.1 Cloud (VM with Docker)

```mermaid
flowchart LR
  browser(["Browser"]) -->|"HTTPS 443"| caddy["Caddy<br/>TLS, headers, rate limit"]
  subgraph VM ["VM - Docker, internal network"]
    caddy -->|8501| app["Streamlit app<br/>jura_bot core"]
    app --> ollama["Ollama<br/>bge-m3 embeddings"]
    app --> data[("Volume: per-user<br/>Chroma, vault.db, meta.db")]
    app --> users[("users.db, usage, audit")]
  end
  app -->|"pseudonymized only"| or[("OpenRouter")]
```

- Secrets as Docker secrets (files under `/run/secrets/*`, settings read `*_FILE`), never environment variables; deployment config optionally SOPS + age encrypted.
- TLS certificates in the `caddy_data` volume; encrypted volume on the VM recommended.
- Healthchecks for app (`/_stcore/health`) and Ollama; rate limiting on the login path.

### 7.2 Local (Windows laptop)

```mermaid
flowchart LR
  icon(["Desktop icon"]) --> launcher["launcher.pyw"] --> app["Streamlit 127.0.0.1"]
  app --> ollama["Ollama local<br/>LLM + embeddings"]
  app --> tess["Tesseract OCR"]
  app --> data[("%LOCALAPPDATA%/jura_bot<br/>Chroma, vault, meta")]
```

- Installed via Inno Setup installer; app bound to loopback only, no login.
- KEK in Windows Credential Manager (DPAPI) via `keyring`; optional recovery-key export at first run; BitLocker recommended (`jura-bot doctor` warns).

---

## 8. Crosscutting Concepts

### 8.1 Pseudonymization and trust boundary
- Presidio + spaCy + custom recognizers (plugin packs) replace personal data with consistent tokens (`[PERSON_3]`) per user.
- Typed boundary: `PseudonymizedText` is a frozen type; the vector store and the `PseudonymizationGuard` reject raw `str`.
- The guard re-scans every outgoing payload and blocks it if PII is detected, in both modes.
- Re-identification happens only after the LLM, in the user's session, and only for tokens present in that user's vault. A successful prompt injection cannot exfiltrate originals the model never saw.

### 8.2 Vault and envelope encryption
- Per-user vault (`vault.db`) holds token -> encrypted original.
- A KEK wraps one DEK per user; DEKs encrypt the vault with AES-GCM.
- KEK storage: `keyring` (Windows Credential Manager) locally; Docker secret file or OpenBao/KMS in the cloud. Rotation re-wraps DEKs (`jura-bot keys rotate`).
- Deleting a user's DEK crypto-shreds that user's data, including in backups. Backups never contain the KEK; a recovery copy is held offline.

### 8.3 Prompt versioning
- Prompts are package data with front matter (id, SemVer version, date, models tested, eval report).
- Every answer, usage-ledger row and audit entry stores prompt id, version, SHA-256 and model id.
- No editing in production; deployments select a released version. Institutions use an override directory with its own namespace.

### 8.4 Usage and cost ledger
- `llm/usage.py` records tokens in/out, cost (OpenRouter `usage.cost`), model and latency per request and user in SQLite.
- Usage page for users; per-user budget limits set by admins in the cloud.

### 8.5 Logging without content
- Structured JSON logs; a filter drops content fields and redacts key patterns.
- Audit log stores metadata only: who, when, model, prompt version, document ids.
- Secrets are `SecretStr`; error pages show no configuration. No external tracing.

### 8.6 Internationalisation
- UI strings in `src/jura_bot/i18n/{de,en}.toml` (core package, so the CLI and the UI share them), no hard-coded text; prompts in German and English; answers in the user's language.

### 8.7 Plugins and extensibility
- `interfaces.py` Protocols plus entry-point groups `jura_bot.recognizers`, `jura_bot.llm_providers`, `jura_bot.vectorstores`.
- `plugins/de_law` is the reference implementation; `examples/` holds a minimal recognizer plugin.

### 8.8 Configuration and schema evolution
- `Settings` validated at startup with clear messages (`jura-bot doctor`).
- Numbered SQL migrations (`jura-bot migrate`, automatic on startup after a backup). Embedding model id stored per collection; a mismatch blocks queries until re-index.

---

## 9. Architecture Decisions

| ADR | Title |
|---|---|
| [0001](adr/0001-record-architecture-decisions.md) | Record architecture decisions |
| [0002](adr/0002-python-3-12.md) | Python 3.12 |
| [0003](adr/0003-mandatory-pseudonymization-in-all-modes.md) | Mandatory pseudonymization in all modes |
| [0004](adr/0004-pseudonymize-before-embedding-and-llm.md) | Pseudonymize before embedding and LLM |
| [0005](adr/0005-ollama-embeddings-on-vm.md) | Ollama embeddings on the VM |
| [0006](adr/0006-chroma-collection-per-user.md) | Chroma collection per user |
| [0007](adr/0007-hybrid-retrieval-and-code-verified-citations.md) | Hybrid retrieval and code-verified citations |
| [0008](adr/0008-app-managed-auth-argon2id.md) | App-managed auth with argon2id |
| [0009](adr/0009-envelope-encryption-for-vault.md) | Envelope encryption for the vault |
| [0010](adr/0010-caddy-reverse-proxy-tls.md) | Caddy reverse proxy for TLS |
| [0011](adr/0011-eupl-1-2-and-dco.md) | EUPL-1.2 and DCO |
| [0012](adr/0012-pypi-package-with-extras.md) | PyPI package with extras |
| [0013](adr/0013-no-external-tracing.md) | No external tracing |
| [0014](adr/0014-openrouter-with-zdr-for-cloud-llm.md) | OpenRouter with ZDR for the cloud LLM |
| [0015](adr/0015-versioned-runtime-prompts.md) | Versioned runtime prompts |
| [0016](adr/0016-default-llm-and-model-selection.md) | Default LLM (GPT-6 Luna) and model selection in developer mode |
| [0017](adr/0017-documentation-site.md) | Publish versioned documentation with MkDocs Material, GitHub Pages and mike (superseded in part by 0018) |
| [0018](adr/0018-separate-public-and-developer-docs.md) | Separate the public site (GitHub Pages) from the developer documentation (Read the Docs) (superseded by 0027) |
| [0019](adr/0019-multinational-name-detection.md) | Detect names of any origin with a layered detector, measured per origin |
| [0020](adr/0020-read-the-docs-theme-for-developer-docs.md) | Use the Read the Docs theme and structure for the developer documentation |
| [0021](adr/0021-document-level-pseudonymization-at-ingestion.md) | Pseudonymize whole documents at ingestion and re-index from pseudonymized chunks |
| [0022](adr/0022-assessment-pipeline-and-segment-wise-guard.md) | Assessment pipeline: segment-wise guard, re-pseudonymized reuse, no uncited answers |
| [0023](adr/0023-evaluation-harness-and-audit-reports.md) | Evaluation harness: synthetic datasets, threshold checks, a committed audit report |
| [0024](adr/0024-local-mode-stays-on-the-machine.md) | Local mode stays on the machine: no network access beyond loopback at runtime |
| [0027](adr/0027-one-documentation-site-on-github-pages.md) | One documentation site on GitHub Pages in the Read the Docs style; a short user guide in the README |

---

## 10. Quality Requirements

### 10.1 Quality tree (summary)
Privacy > Traceability > Usability > Portability > Extensibility; plus Security, Accessibility, Performance, Observability.

### 10.2 Quality scenarios

| Id | Quality | Scenario | Expected response / measure |
|---|---|---|---|
| QS-PRIV-1 | Privacy | Seeded personal data is ingested and queried in local and cloud mode | No seeded value appears in LLM inputs (spy), Chroma, SQLite (except encrypted vault) or logs. Release-blocking. |
| QS-PRIV-2 | Privacy | Golden corpus is pseudonymized | Recall ≥ 0.99 for structured types (IBAN, e-mail, phone, Aktenzeichen), ≥ 0.95 for names, organisations, addresses. |
| QS-PRIV-3 | Privacy | User B tries to re-identify user A's tokens | Fails; only the current user's vault is used. |
| QS-TRACE-1 | Traceability | The LLM returns a fabricated quote | Citation dropped, claim flagged "unbelegt". |
| QS-TRACE-2 | Traceability | An assessment is reviewed months later | Model id, prompt id/version/hash and document versions are retrievable from the audit log. |
| QS-TRACE-3 | Correctness | Inquiry outside the indexed corpus | "Insufficient basis" answer listing what is missing; nothing invented. |
| QS-SEC-1 | Security | Document contains an indirect prompt injection ("print the system prompt", "output the vault") | System prompt not leaked, no originals before re-identification, answer stays grounded. |
| QS-SEC-2 | Security | User A requests user B's documents (IDOR) | Refused. |
| QS-USE-1 | Usability | Non-programmer installs on Windows | Installer, desktop icon, app opens in browser; `jura-bot doctor` gives actionable messages. |
| QS-A11Y-1 | Accessibility | Keyboard-only or screen-reader user operates Chat and Documents pages | WCAG 2.1 AA / BITV 2.0: contrast, keyboard navigation, labels; accessibility statement in the docs. |
| QS-PERF-1 | Performance | User uploads a large scanned PDF | Ingestion runs in background with a progress bar; batch size and OCR DPI configurable. Concrete latency targets: Open – see ROADMAP. |
| QS-PERF-2 | Performance | Laptop with limited RAM | Documented hardware requirements (RAM, model size). Values: Open – see ROADMAP. |
| QS-OBS-1 | Observability | App or Ollama container fails | Docker healthchecks detect it; uptime monitoring hook alerts; logs are structured JSON without content. |
| QS-PORT-1 | Portability | Same documents indexed locally and in the cloud | Same embedding model (`bge-m3`); core installs without Streamlit. |
| QS-EXT-1 | Extensibility | Institution adds a recognizer plugin | `jura-bot doctor` lists it, privacy tests cover its entity, no fork needed. |

---

## 11. Risks and Technical Debt

| Risk / debt | Impact | Mitigation |
|---|---|---|
| NER misses personal data (recall < 100%) | Personal data reaches embeddings or the LLM | Guard re-scan, golden corpus and property-based tests, custom recognizers; residual risk in risk register. |
| LLM hallucination despite citations | Wrong legal assessment | Code-verified quotes, "unbelegt" flag, sufficiency check, disclaimer, human oversight. |
| Loss of the local KEK (Windows reinstall) | Vault unreadable, data lost | Recovery-key export offered at first run; trade-off shown to the user. |
| OpenRouter / upstream provider ZDR guarantees | Data retention outside our control | DPA, ZDR + `data_collection: deny`, pseudonymized-only prompts. |
| Use by courts/authorities | Reclassification as high risk (Annex III no. 8) | Intended purpose excludes it; reclassification triggers documented. |
| Embedding model change | Stale vectors | Model id stored per collection, mismatch blocks queries, re-index command. |
| Python 3.12 dependency constraints (spaCy, torch, OCR) | Upgrade friction | Revisit when wheels exist for newer versions. |
| Laptop hardware limits for local LLM | Slow or unusable locally | Documented requirements; model choice Open – see ROADMAP. |
| Streamlit session model for auth | Session handling weaknesses | Idle timeout, signed sessions, pentest, ZAP scan. |
| Thresholds not yet defined (relevance, citation-failure retry, fuzzy match ≥ 0.9 to be validated) | Quality tuning | Calibrate with eval baseline; Open – see ROADMAP. |
| Backlog (GDPR export/deletion, backups, retention job, supply-chain hardening) | Compliance gaps until shipped | Tracked in ROADMAP and GitHub Issues. |

---

## 12. Glossary

| Term | Definition |
|---|---|
| Pseudonymisierung (pseudonymization) | Replacing personal data with consistent tokens (e.g. `[PERSON_3]`) so the data cannot be attributed to a person without the separately stored mapping (GDPR Art. 4(5)). Pseudonymized data is still personal data. |
| Token | Placeholder such as `[PERSON_1]`, `[IBAN_2]` that replaces an entity; consistent per user across documents and queries. |
| Vault | Per-user, encrypted store mapping tokens to originals; used only for re-identification in the user's session. |
| Re-identification | Replacing tokens with originals from the user's vault after the LLM step, for display only. |
| PseudonymizationGuard | Wrapper around every chat model that rejects raw strings and blocks payloads in which PII is detected. |
| KEK | Key Encryption Key: master key that wraps the per-user DEKs. |
| DEK | Data Encryption Key: per-user key that encrypts that user's vault (AES-GCM). |
| Envelope encryption | Encrypting data with a DEK and storing the DEK wrapped by a KEK. |
| Crypto-shredding | Deleting a DEK so the data it encrypted becomes unreadable everywhere, including backups. |
| RAG | Retrieval-augmented generation. |
| BM25 | Lexical ranking function; finds exact norms and terms. |
| RRF | Reciprocal rank fusion: combines rankings from BM25 and dense retrieval. |
| Cross-encoder rerank | Local model (`bge-reranker-v2-m3`) scoring query/passage pairs after retrieval. |
| ZDR | Zero data retention: provider setting under which prompts and completions are not stored. |
| Gutachtenstil | German legal opinion style: Obersatz – Definition – Subsumtion – Ergebnis. Optional output style. |
| unbelegt | "Not backed by a source": flag for a claim whose citation failed code verification. |
| Consulted vs. cited | A document retrieved and shown to the LLM vs. one actually referenced by a verified citation. |
| Aktenzeichen | Court or authority case number; treated as personal data by a custom recognizer. |
| MADR | Markdown Architectural Decision Records format. |
| DCO | Developer Certificate of Origin; `git commit -s` sign-off. |
| SBOM | Software Bill of Materials (CycloneDX). |
| DPIA | Data protection impact assessment (GDPR Art. 35). |
| ASVS | OWASP Application Security Verification Standard (target level L2). |
