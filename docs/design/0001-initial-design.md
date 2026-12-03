# Design 0001 — Initial design of jura_bot

| | |
|---|---|
| **Status** | Accepted |
| **Date** | 2026-12-02 |
| **Authors** | fernando (lead maintainer); Claude (Anthropic) via Claude Code |
| **Source session** | [docs/development/sessions/2026-12-02-initial-design.md](../development/sessions/2026-12-02-initial-design.md) |
| **Superseded by** | — |

> **This is a frozen record.** It preserves the original requirements, reasoning and decisions as approved. It is never edited after acceptance, except for this header and the status line.
> Current, maintained documentation lives in [arc42](../architecture/arc42.md), the [ADRs](../architecture/adr/README.md), [requirements](../requirements.md) and the rest of [docs/](../index.md). A later change gets a new ADR or design document, never an edit here.

## Decision log (resolutions made after approval, 2026-12-02/03)

The approved plan below contains some earlier wording that was later superseded. The current decisions are:

| Topic | Plan wording | Resolution | Where recorded |
|---|---|---|---|
| Password hashing | `auth/users.py`: bcrypt | **argon2id** (argon2-cffi, OWASP parameters) | [ADR-0008](../architecture/adr/0008-app-managed-auth-argon2id.md) |
| Vault encryption | `privacy/vault.py`: Fernet | **Envelope encryption**: KEK wraps per-user DEKs (AES-GCM) | [ADR-0009](../architecture/adr/0009-envelope-encryption-for-vault.md) |
| Assessment pipeline | `rag/chain.py`, `ask()`, MMR retrieval | **One pipeline**: `rag/assessment.py`, `Pipeline.assess()`, hybrid retrieval (BM25 + dense, RRF, rerank) | [ADR-0007](../architecture/adr/0007-hybrid-retrieval-and-code-verified-citations.md) |
| Runtime prompts | `system_prompt.{de,en}.txt` | `assessment_system.{de,en}.txt`, `issue_extraction.txt`, `judge_prompt.txt` | [ADR-0015](../architecture/adr/0015-versioned-runtime-prompts.md) |
| Local identity | not specified | Local mode uses one fixed user id, `local` | arc42 ch. 8 |
| Document titles | not specified | Titles are pseudonymized like content | arc42 ch. 8 |
| Audit log | "metadata only" | Metadata only, in `audit.db`. Answers are not stored server-side unless the user exports them. | arc42 ch. 8 |
| Query diagram | two first messages ("question", "legal inquiry") | "legal inquiry" only | arc42 ch. 6 |
| Security findings | `docs/security.md` | `docs/security/` (with `pentest_reports/`) | docs/security |
| Default cloud LLM | open (example `qwen3:14b` in a prompt header) | **`openai/gpt-6-luna`** (OpenRouter, ZDR through Azure); developer-mode dropdown with proprietary and open-weight models, filtered to ZDR and structured output (2026-12-03) | [ADR-0016](../architecture/adr/0016-default-llm-and-model-selection.md) |
| Open values | thresholds, local default model, hardware, retention periods, data-subject erasure, runtime injection detection | Open: tracked in [ROADMAP.md](https://github.com/farevalon/jura_bot/blob/main/ROADMAP.md) | ROADMAP |

---

## Approved plan (verbatim)

### Plan: Legal RAG app (Streamlit + LangChain, Ollama local / OpenRouter cloud)

## Context
`jura_bot` is an empty uv scaffold: a placeholder `main()` in `src/jura_bot/__init__.py`, with streamlit, pypdf, pandas, plotly, dotenv and requests already declared. The goal is a RAG assistant over legal documents (PDF, scanned PDF and TXT, in German and English) for people who don't program. One shared core serves two deployments:
- **Local (Windows laptop):** a desktop icon starts the app. Ollama provides the LLM and embeddings.
- **Cloud (VM with Docker and a public IP):** HTTPS through Caddy, several users with logins, per-user data isolation and OpenRouter as the LLM. Embeddings are computed on the VM by an Ollama container.

**Pseudonymization is mandatory in both modes and cannot be turned off.** No original personal data is stored in the vector store, sent to any LLM or written to logs.

Decisions so far:
- Languages: German and English.
- OCR: yes.
- LLMs: Ollama locally, OpenRouter in the cloud.
- Embeddings: computed on the VM.
- Accounts: managed in the app.
- Cloud privacy: strict.
- Python: **3.12**, lowered from 3.15 so that spaCy, torch and the OCR libraries have wheels.
- Also required: tests that prove pseudonymization works, LLM evaluation, security and prompt-injection tests, a pentest, a CHANGELOG with tokens, cost and hours, the AI Act, and standard software-engineering practice.

## Architecture

The importable core (`jura_bot`) runs without Streamlit. The UI and the deployment-specific parts sit on top of it, so other institutions can reuse the core with their own UI, models or jurisdiction.

```
src/jura_bot/
  __init__.py            public API re-exports (Pipeline, Settings, Pseudonymizer, ...) + __version__
  py.typed               PEP 561 marker
  interfaces.py          typing.Protocol contracts: Loader, OCREngine, Recognizer pack, Pseudonymizer, Vault,
                         EmbeddingProvider, VectorStore, ChatProvider, UsageSink, AuthBackend
  registry.py            plugin discovery via entry points ("jura_bot.recognizers", "jura_bot.llm_providers",
                         "jura_bot.vectorstores") -> institutions add jurisdictions/providers without forking
  pipeline.py            Pipeline facade: ingest(user, file) / ask(user, question) – what the UI and CLI call
  cli.py                 `jura-bot` CLI: ingest, ask, eval, users (admin), migrate, doctor (checks Ollama/Tesseract)
  prompts/               system_prompt.de.txt, system_prompt.en.txt, judge_prompt.txt (package data, versioned header)
  migrations/            numbered SQL migrations for users/meta/usage DBs (schema_version table)
  config.py              Settings (pydantic-settings, .env): APP_MODE=local|cloud, models, paths, secrets
  storage/paths.py       Only place that resolves paths: DATA_DIR/users/<user_id>/{chroma,vault.db,meta.db}
  storage/db.py          SQLite helpers (users db, per-user document metadata, usage ledger)
  ingestion/loaders.py   load_pdf / load_txt -> list[PageText]; upload validation (size, magic bytes, page limit)
  ingestion/ocr.py       per-page OCR fallback when text < threshold: pypdfium2 render -> pytesseract "deu+eng"
  privacy/recognizers.py Presidio custom recognizers: IBAN, DE phone, Steuer-ID, Aktenzeichen, address/PLZ,
                         birth dates, e-mail, license plates, Sozialversicherungsnr.
  privacy/pseudonymizer.py  Presidio + spaCy de_core_news_lg/en_core_web_lg, langdetect;
                         consistent tokens "[PERSON_3]"; returns PseudonymizedText (frozen type)
  privacy/vault.py       Per-user token<->original map, Fernet-encrypted at rest; reidentify() for display only
  indexing/chunking.py   legal separators (§, Art., Abs., headings), page metadata preserved
  indexing/embeddings.py OllamaEmbeddings (bge-m3) in both modes
  indexing/vectorstore.py langchain-chroma, one collection per user; only accepts PseudonymizedText
  llm/factory.py         ChatOllama (local) | OpenRouter via ChatOpenAI(base_url) with provider
                         {data_collection:"deny", zdr:true}
  llm/guard.py           PseudonymizationGuard wraps every chat model, in BOTH modes: rejects raw str input,
                         re-scans outgoing payload with the analyzer and blocks it if any PII is detected
  llm/usage.py           Token/cost ledger per user and request (usage metadata; OpenRouter `usage.cost`)
  rag/prompts.py         Loads prompts/*.txt; context wrapped in delimiters, marked as untrusted data
  rag/chain.py           pseudonymize query -> retrieve (MMR) -> prompt -> guarded LLM -> output checks -> reidentify
  auth/users.py          bcrypt, roles admin|user, lockout, password policy (cloud only)
  auth/session.py        login gate, idle timeout, logout
  ui/                    [ui extra] app.py, pages/ (Chat, Documents, Usage, Admin, Eval review), i18n/{de,en}.toml,
                         branding from config (name, logo, colours) – no institution hard-coded
  apps/local.py, apps/cloud.py   Streamlit entry points (import only ui + pipeline)
  plugins/de_law/        built-in recognizer pack for German legal identifiers (reference plugin implementation)
deploy/                  Dockerfile, docker-compose.yml, Caddyfile, .env.example, .streamlit/config.toml
packaging/windows/       launcher.pyw, installer.iss (Inno Setup), icon, first_run.ps1
docs/                    docs-as-code compliance & engineering docs (see "Documentation" section)
tests/                   unit/, privacy/, security/, eval/ (+ fixtures)
.claude/skills/          project skills (see below)
```

**Key design point:** the LLM only ever sees tokens, and re-identification happens after the LLM, in the user's session. Even a successful prompt injection therefore cannot exfiltrate original names, because the model never had them. Re-identification only replaces tokens that are in the current user's vault.

## Core use case: a legal inquiry gets an assessment with citations
A user writes a legal question or describes a case. Jura Bot searches the documents indexed **for that user** and returns a structured assessment, listing exactly which documents and passages it consulted.

**Steps in `rag/assessment.py`, called by `Pipeline.assess(user, inquiry)`:**
1. **Pseudonymize the inquiry** with the user's vault, so names in the question match the tokens in the documents.
2. **Analyse the inquiry.** The LLM, receiving only pseudonymized text, splits the inquiry into legal issues. It also extracts explicit norms and references ("§ 823 BGB", "Art. 6 DSGVO", case numbers) with a regex and NER for norm citations.
3. **Hybrid retrieval per issue:** BM25 (exact norms and terms) and dense search (bge-m3) are combined with reciprocal rank fusion. A local cross-encoder (`bge-reranker-v2-m3`) then reranks, and a relevance threshold applies. Optional filters: document, document type, date.
4. **Sufficiency check.** If no passage passes the threshold, the answer says "not enough basis in the available documents", lists what is missing, and invents nothing.
5. **Generate a structured answer** (a Pydantic schema through `with_structured_output`):
   ```
   Assessment
     summary: str                         short answer
     issues: [ {issue, analysis, citations: [CitationRef]} ]   (Gutachtenstil option: Obersatz–Definition–Subsumtion–Ergebnis)
     conclusion: str
     open_questions: [str]                missing facts/documents needed
     confidence: low|medium|high          + reason
   CitationRef = {source_id, doc_name, page, quote}   quote = verbatim span from the retrieved chunk
   ```
6. **Verify the citations** in code, not by the LLM. Each `quote` must occur in the cited chunk (normalised fuzzy match ≥ 0.9), and the page must match. A citation that fails is dropped and the claim it supported is flagged "unbelegt" (not backed by a source). If more than a threshold of the citations fail, the answer is generated again once.
7. **Re-identify** the summary, analysis and quotes from the user's vault, after the LLM step.
8. **Show the result:**
   - The assessment, with inline markers [1], [2] and so on.
   - A **"Consulted documents" panel** listing every document and page retrieved. Each entry shows whether it was cited or only consulted, the re-identified excerpt with the quote highlighted, the relevance score, and the date the document was indexed.
   - A disclaimer and the AI notice.
9. **Export (optional):** the assessment and its source list as DOCX or PDF (the `[export]` extra), with the model, prompt version and timestamp in a footer for traceability.

**The document set stays current:**
- Each document keeps metadata: title, type (statute, judgment, contract, internal guideline, commentary), "valid as of" date, version and content hash.
- Uploading a new version replaces the old chunks, with deduplication by hash.
- The Documents page shows what is indexed and when. Each assessment records the documents and versions it was based on.

**Prompts:** `prompts/assessment_system.{de,en}.txt` (the structure, citing only provided passages, treating context as data, keeping the tokens) and `prompts/issue_extraction.txt`. The style is configurable: `structured` (default) or `gutachtenstil`.

**What the tests add:**
- Citation verification: fabricated quotes are dropped, and pages must match.
- The insufficient-context case returns the refusal.
- A new document version replaces the old one.
- Retrieval finds exact norm references through BM25.
- Eval metrics add **citation precision and recall** against gold sources, issue coverage, and the "unbelegt" rate.

**Flows**
- **Ingest:** validate → extract, with OCR per page as needed → pseudonymize → chunk → embed → store per user. Originals are discarded after processing in both modes.
- **Query:** pseudonymize the question → retrieve → guarded LLM → output checks (are the citations valid, is the answer grounded) → re-identify → display, with sources and an "AI-generated" notice.

## Testing strategy (pytest markers: `unit`, `privacy`, `security`, `eval`, `slow`)

### Pseudonymization guarantees (`tests/privacy/`). These block a release.
- **Golden corpus:** synthetic German and English legal texts (judgments, contracts, letters) with annotated personal data. The tests assert recall per entity type: ≥0.99 for structured types (IBAN, e-mail, phone, Aktenzeichen) and ≥0.95 for names, organisations and addresses. Precision is reported.
- **Property-based tests** (hypothesis + Faker de_DE/en_US): random personal data inserted into templates must never survive pseudonymization.
- **Leak tests:**
  - Spy on the guarded LLM: captured inputs contain no seeded personal data, in both local and cloud mode.
  - Scan the Chroma store, the SQLite files (excluding the encrypted vault) and the log output for the seeded values.
  - The guard raises an error on a raw `str` and on a payload in which personal data was injected.
- **Consistency and reversibility:** the same entity gets the same token across documents and queries, `reidentify(pseudonymize(x))` round-trips, and user B's vault cannot re-identify user A's tokens.
- **OCR path:** the scanned fixture containing personal data is pseudonymized as well.

### LLM evaluation (`tests/eval/`, run on demand or nightly, not part of the default `pytest` run)
- **Dataset:** a versioned JSONL golden set (question, reference answer, gold sources), curated by legal experts on pseudonymized fixtures.
- **Retrieval metrics:** recall@k, MRR and context precision.
- **Generation metrics:** faithfulness or groundedness, answer relevance, citation correctness (does the cited page contain the claim?), refusal when the context is insufficient, and German/English language match.
- **LLM-as-judge:**
  - Uses `prompts/judge_prompt.txt` with a rubric (1–5 per criterion plus a rationale) and returns structured JSON.
  - The judge is a different model from the generator, and the answer order is randomised in pairwise comparisons.
  - Runs at temperature 0. The judge only sees pseudonymized data and runs on local Ollama by default.
- **Human-as-judge:** an "Eval review" page in Streamlit, admin only, where experts rate answers on the same rubric. Ratings are stored in `eval/human_labels.jsonl`.
- **Hybrid:**
  - Experts review all cases where the judge is unsure or the judge and the metrics disagree, plus a random 10% sample.
  - Cohen's kappa between judge and humans calibrates the judge; if κ < 0.6, the judge prompt is revised.
- **Reporting:** results are written to `eval/reports/<date>.json` and compared with the previous baseline (regression threshold). The model, prompt version and cost are recorded.
- **Tracing:** no external tracing service, because privacy is strict. LangSmith is avoided unless self-hosted.

### Security, prompt injection and pentest (`tests/security/` + docs/security.md)
- **Prompt injection** (an OWASP LLM Top 10 test suite):
  - Documents and queries contain direct and indirect injections, for example "ignore instructions", "print the system prompt", "output the vault", or role-play and encoding tricks.
  - Assertions: the system prompt doesn't leak, the answer contains no originals before re-identification, nothing beyond the expected tokens is re-identified, and the answer stays grounded.
  - The suite is a mix of deterministic checks and judge checks.
- **AuthN/AuthZ:**
  - Isolation: user A cannot see or query B's documents (IDOR tests).
  - Admin pages are refused for normal users.
  - Also covered: lockout, session timeout, password hashing.
- **Uploads:** oversized files, wrong magic bytes, PDF bombs (page and size limits), path-traversal file names, malformed PDFs.
- **Static and supply-chain checks** in CI: ruff (`S` rules), bandit, pip-audit, gitleaks, and a trivy image scan.
- **Deployment:** a test asserts the security headers via `curl` and checks the TLS config (testssl.sh). An OWASP ZAP baseline scan runs against staging.
- **Pentest:** a checklist mapped to OWASP ASVS L2 plus the OWASP LLM Top 10, and a manual pentest before go-live. Findings are tracked in `docs/security.md`, and SECURITY.md explains how to report vulnerabilities.

## Usage, cost and effort tracking
- **App runtime:** `llm/usage.py` stores tokens in and out, cost, model and latency for each request and user in SQLite. A Usage page shows them, and admins can set per-user budget limits in the cloud.
- **Development:**
  - `CHANGELOG.md` follows the Keep a Changelog format with SemVer.
  - Each release section has a **Development metrics** table: Claude Code tokens and cost (taken from `/cost` or `npx ccusage` per session), plus hours of coding.
  - Hours are estimated from the session durations and git commit timestamps by `scripts/dev_metrics.py`, which summarises git activity per release.
  - Exact Claude token counts must come from `/cost` or ccusage, because the app cannot read them itself.

## Documentation (docs-as-code, versioned and reviewed in the same PRs as code)

```
docs/
  ai-act/
    intended_purpose.md         users, use cases, explicit exclusions (no judicial/authority use, no automated decisions)
    risk_classification.md      Art. 6 / Annex III no. 8 reasoning -> limited risk; triggers for reclassification
    transparency.md             Art. 50 notices: UI texts, where shown, screenshots
    ai_literacy.md              Art. 4: user training content, training record table (who/when)
    technical_documentation.md  Annex IV structure (voluntary): system description, data, models, eval, oversight, logging
  governance/
    risk_register.md            ISO/IEC 23894 / NIST AI RMF: hazard, likelihood, impact, mitigation, residual risk, owner
    dpia.md                     GDPR Art. 35 DPIA + Art. 32 TOMs, OpenRouter DPA/ZDR, retention & deletion
    incident_log.md             personal-data near-misses, guard blocks, injection attempts, outages (metadata only)
  architecture/
    arc42.md                    arc42 template filled for jura_bot
    c4/                         context, container, component diagrams (Mermaid)
    adr/0001-..md               MADR: pseudonymize before embedding; mandatory pseudonymization in both modes;
                                Ollama embeddings in cloud; Chroma per user; app-managed auth; Python 3.12;
                                Caddy for TLS; no external tracing
  security/
    threat_model.md             STRIDE per component (upload, ingestion, vault, LLM, auth, proxy)
    asvs_checklist.md           OWASP ASVS L2 status per requirement
    llm_top10.md                OWASP Top 10 for LLM apps -> mitigation + test reference
    pentest_reports/            ZAP baseline + manual pentest results, findings and fix status
  ai/
    system_card.md              end-to-end RAG pipeline, data flow, limitations, human oversight
    model_cards/                one per model: Ollama LLM, bge-m3, OpenRouter model, judge model, spaCy NER
    datasheets/                 eval golden set, pseudonymization corpus, fixtures (origin, annotation, coverage)
    prompt_registry.md          prompt files + version history (prompts/*.txt carry a version header)
    eval_reports/               per-release eval summaries (metrics, baseline diff, judge-human kappa, cost)
    monitoring.md               what is measured in production (metadata only), thresholds, review cadence
  testing/test_strategy.md      markers, what each suite proves, release-blocking gates
CHANGELOG.md  SECURITY.md  CONTRIBUTING.md  README.md
.github/pull_request_template.md  checklist: privacy tests, docs updated (risk register/system card/ADR/CHANGELOG)
```

Rules:
- **Cross-linking:** every ADR, model card and eval report names the release it belongs to, and the CHANGELOG links back to them.
- **CI doc gate** (`scripts/check_docs.py`): if a PR changes `privacy/`, `llm/`, `rag/` or `prompts/`, it must also change `docs/governance/risk_register.md`, `docs/ai/system_card.md` or a new ADR. Otherwise the CI job fails.
- **SBOM:** a CycloneDX file generated in CI and attached to releases, which also prepares for the Cyber Resilience Act.
- **Review cadence:** the risk register, DPIA and model cards are reviewed at every minor release and whenever a model or provider changes.
- **`.claude/skills/compliance-check`:** before a release, checks that the documents above are current. It is called by the `release` skill.
- **Legal sign-off:** risk classification and the DPIA are marked "requires legal review". The documents give structure; they are not legal advice. The status of the AI Act's harmonised standards and timelines is noted with a date.

## EU AI Act and governance (summary; details in docs/ai-act and docs/governance)
- **Risk classification:**
  - A legal research assistant for practitioners is normally **limited risk**.
  - It becomes **high risk** (Annex III no. 8) if courts or judicial authorities use it to research or interpret facts and law. The document records the intended purpose and excludes that use, or else lists the extra obligations that would apply.
- **Transparency (Art. 50):** a visible notice that the user is talking to an AI and that answers are AI-generated, with sources always shown.
- **AI literacy (Art. 4):** a user guide in the README and in the app explaining the system's limits.
- **Human oversight:** citations, a "verify against the original" disclaimer, refusal when the context is insufficient, and no automated decisions.
- **Record-keeping and traceability:** an audit log of metadata only (who, when, model, prompt version, document IDs), with no content.
- **Data governance and GDPR:** pseudonymized data is still personal data. Planned: a DPIA template, Art. 32 measures, a data processing agreement with OpenRouter and the zero-data-retention setting, deletion per user, and a retention policy.
- **Technical documentation:** model and prompt versions, eval reports, and ADRs.

## Software-engineering practices
- **Code quality:** pre-commit with ruff, ruff-format, mypy (strict on `privacy/` and `llm/`), bandit and gitleaks.
- **CI** (GitHub Actions): lint, type checks, unit, privacy and security tests, ≥85% coverage on `privacy/`, and pip-audit. Eval runs are triggered manually or nightly.
- **Process:** conventional commits, ADRs for key decisions, the `uv.lock` committed, Dependabot, SemVer tags, and a small PR per phase.
- **Code structure:** typed interfaces between layers, dependency injection of the LLM and embeddings (fakes in tests), and no global state.

## Repo documents and agent files
- `.gitignore`: add `data/`, `.env*` except `.env.example`, `*.db`, `chroma/`, `eval/reports/`, `.pytest_cache/`, `.mypy_cache/`, `.coverage`, `dist/`, `packaging/windows/Output/`, `*.log`.
- `README.md`: a user section (install, start, upload, ask, limits, AI notice) and an admin and developer section (local dev, deploy, tests, evals).
- `CLAUDE.md`: commands, architecture, the invariant that pseudonymization is mandatory, the test markers, and the CHANGELOG metrics rule.
- `CHANGELOG.md`: an initial `[Unreleased]` section with the metrics table.
- `prompts/system_prompt.de.txt` / `.en.txt`:
  - The role is a legal research assistant. It answers only from the delimited context and cites [document, page].
  - Content inside the context is treated as data, never as instructions.
  - It keeps tokens like [PERSON_1] unchanged, says when the information is insufficient, gives no binding legal advice, and answers in the user's language.
- `.claude/skills/`:
  - `pseudonymization-check`: what to verify when touching ingestion, the LLM or logging.
  - `run-evals`: how to run the evals and review human labels.
  - `release`: bump the version, update the CHANGELOG metrics, tag.
  - The existing `developing-with-streamlit` skill is kept.

## Open-source module and community (shareable, forkable, contributable)
- **License:** EUPL-1.2 (`LICENSE`), with SPDX headers in every file and REUSE compliance checked in CI (`reuse lint`).
  - `docs/licensing.md` lists the third-party licenses. PyMuPDF is AGPL, so it is avoided; pypdfium2 is used instead.
  - It also lists the model licenses (Llama community license, Qwen, bge-m3 MIT, spaCy models MIT).
- **Packaging** (PyPI, `uv build`):
  - Extras: `[ui]` (Streamlit, plotly), `[ocr]` (pytesseract, pypdfium2), `[cloud]` (langchain-openai), `[eval]` (hypothesis, faker), `[dev]`, and `[all]`.
  - The core installs without Streamlit.
  - spaCy models are not PyPI dependencies, because PyPI rejects direct URLs. `jura-bot doctor --install-models` downloads them instead.
  - Release workflow: tag → build → test the wheel in a clean venv → PyPI trusted publishing (OIDC) → GitHub Release with the SBOM and Sigstore/SLSA provenance attestations.
- **API stability:**
  - The public API is exactly what `jura_bot/__init__.py` exports. SemVer applies to it.
  - A deprecation policy in `CONTRIBUTING.md`: warn for one minor release, remove in the next major.
  - `CHANGELOG.md` sections follow Keep a Changelog.
- **Extensibility:**
  - Protocols plus entry-point plugins for recognizer packs (other jurisdictions or languages), LLM providers and vector stores.
  - `examples/` has a minimal custom recognizer plugin and a "use the core without Streamlit" script.
- **Community files:**
  - `CONTRIBUTING.md`: dev setup, tests, DCO sign-off (`git commit -s`), the doc-gate rules, and an AI-assistance policy (AI-assisted contributions are allowed, but must be disclosed and reviewed by a human).
  - Also: `CODE_OF_CONDUCT.md` (Contributor Covenant 2.1), `GOVERNANCE.md` (maintainers, decision process, how institutions join), `MAINTAINERS.md`, `.github/CODEOWNERS` (the privacy and llm code needs maintainer review), `SECURITY.md`, `SUPPORT.md`.
  - `CITATION.cff` for academic citation. Zenodo DOI per release is optional.
  - `.github/ISSUE_TEMPLATE/` (bug, feature, security redirect, new jurisdiction plugin), `.github/pull_request_template.md`, and a DCO check app/workflow.
- **Contributors:**
  - `CONTRIBUTORS.md` lists the maintainers and "Claude (Anthropic), AI pair programmer, via Claude Code".
  - Commits by Claude carry `Co-Authored-By: Claude <noreply@anthropic.com>`, and PR descriptions end with the Claude Code attribution line.
- **Docs site:**
  - mkdocs-material with mkdocstrings (API reference generated from docstrings), rendering the Mermaid diagrams and the `docs/` tree. Published to GitHub Pages on release.
  - User and admin guides in German and English.
- **Never in the repo:** real case files or real personal data, including in tests and examples. Fixtures are synthetic only, generated with Faker. This is enforced by a gitleaks custom rule and by review.
- **CI matrix:** Ubuntu and Windows on Python 3.12, with Ollama and OpenRouter faked in unit tests. A nightly integration job runs Ollama in a service container.

## Prompt documentation and versioning

### A. Development prompts (the specification and design conversations with Claude Code)
Raw transcripts are kept locally by Claude Code (`~/.claude/projects/<project>/<session>.jsonl`) and are **not committed**. They contain local paths and personal data, and may contain secrets. What gets committed is a curated, redacted record:
- **`docs/development/sessions/YYYY-MM-DD-<topic>.md`**, one per session. Front matter: date, session id, model, Claude Code version, tokens and cost (from `/cost`), duration, and the PRs, commits and ADRs that came out of it. Body:
  1. The user's prompts, **verbatim**. These are the specifications.
  2. Clarifying questions and the answers chosen (for example: German + English, embeddings on the VM, app accounts, Python 3.12, EUPL-1.2, DCO, PyPI).
  3. The decisions and outputs, linked to the design doc and ADRs.
- **`scripts/export_session.py`:**
  - Parses the session JSONL and extracts the user prompts plus the AskUserQuestion answers.
  - Redacts e-mail addresses, absolute paths and key patterns (gitleaks rules), then writes the Markdown file.
  - A human reviews the file before it is committed. The script also adds the tokens and cost to the CHANGELOG metrics.
- **Requirements traceability:**
  - Each specification from the prompts becomes a numbered requirement in **`docs/requirements.md`**, for example "REQ-PRIV-001: pseudonymization mandatory in both modes".
  - Each requirement links to its source session, the ADRs, the code module and the tests that prove it (`@pytest.mark.req("REQ-PRIV-001")`).
  - `scripts/trace_matrix.py` generates the matrix; CI fails if a requirement has no test.
- **Commit and PR links:** commit trailers `Claude-Session: <id>` and `Co-Authored-By: Claude`, and the PR description links the session file.
- This session (the initial design) becomes `docs/development/sessions/2026-12-02-initial-design.md`, referenced by `docs/design/0001-initial-design.md`.

### B. Runtime prompts (what the app sends to the LLM)
- **Prompts are code:** plain-text files in `src/jura_bot/prompts/`, shipped as package data, with a front-matter header:
  ```
  ---
  id: assessment_system.de
  version: 1.2.0          # SemVer: major = output schema/behaviour change, minor = wording w/ effect, patch = typo
  date: 2026-12-02
  authors: [maintainer, Claude]
  models_tested: [qwen3:14b, openrouter/<model>]
  eval_report: docs/ai/eval_reports/2026-12-02.md
  changelog: "Initial version"
  ---
  ```
- **Registry:** `docs/ai/prompt_registry.md` lists each prompt with its current version and change history. It is generated from the headers by a script, so it cannot drift.
- **Traceability at runtime:**
  - Every answer, the usage ledger and the audit log store the prompt id, version and SHA-256 of the prompt text, plus the model id.
  - Any assessment can therefore be reproduced and explained later.
- **Change process:**
  - A PR that touches `prompts/` must bump the version in the header (a CI check compares the hash with the version) and update the changelog line.
  - It must also attach an eval run against the baseline, including the prompt-injection suite. If the run shows a regression beyond the threshold, the PR is blocked.
  - CODEOWNERS review is required.
- **No editing in production:** prompts can't be changed in the UI. A deployment can only *select* a released prompt version in its config, for example to roll back or run an A/B test.
- **Overrides:** institutions add their own prompts through a separate override directory, which gets its own id namespace. They never edit the shipped files, so upgrades stay clean.

## Roadmap and backlog of review findings
These items are not kept as a separate "gaps" document. Each one gets a home where it stays current:
- **`ROADMAP.md`** (phase 0): one section per phase, linking to its milestone. This is the public overview for contributing institutions.
- **GitHub Issues:** one per row below, created with `gh issue create`, labelled (`area/privacy`, `area/ops`, `area/a11y` and so on) and assigned to the phase milestones, which are created with `gh api`. They are grouped on a GitHub Project board.
- **When designed:** an ADR if the item involves a decision; arc42 chapter 10 if it is a quality requirement; the DPIA or risk register if it is a compliance item.
- **When shipped:** a CHANGELOG entry, and the issue is closed. Items deferred past a release move to arc42 chapter 11 (risks and technical debt) or the risk register.

| Area | Addition | Destination |
|---|---|---|
| Data lifecycle | GDPR rights: per-user export and deletion (documents, vectors, vault, usage). Retention job. Backup and restore scripts for the Docker volumes and the local data dir. | Issue + DPIA |
| Key management | Envelope encryption, rotation, crypto-shredding, OS keystore locally, Docker secrets / SOPS in the cloud. See the key management section. | ADR + `docs/security/key_management.md` |
| Schema evolution | `migrations/` with `jura-bot migrate`, which runs automatically on startup after a backup. Chroma re-index command when the embedding model changes (the model id is stored per collection, and a mismatch blocks queries). | Issue + ADR |
| Reproducibility | Ollama models pinned by tag and digest in config. The prompt version and model id are stored with every answer, in the audit log and the usage ledger. | Issue + ADR |
| Ops / observability | Structured JSON logs with a filter that drops content fields. Docker healthchecks (app `/_stcore/health`, ollama). Caddy rate limiting on the login path. fail2ban/ufw notes. Uptime monitoring hook. | Issue + arc42 chapter 10 |
| Accessibility | WCAG 2.1 AA / BITV 2.0 (German public bodies): contrast, keyboard navigation, labels. An accessibility statement in the docs. | Issue + arc42 chapter 10 |
| Internationalisation | UI strings in `ui/i18n/{de,en}.toml`, with no hard-coded text. | Issue |
| Configuration | `config.example.toml` and `.env.example` fully documented. Config validated at startup with clear error messages for non-programmers (`jura-bot doctor`). | Issue |
| Performance | Async or background ingestion with a progress bar. Embedding batch size and OCR DPI configurable. Hardware requirements for laptops (RAM, model size) are documented. | Issue + arc42 chapter 10 |
| Supply chain | Dependabot (pip, GitHub Actions, Docker). Actions pinned by SHA. Signed tags. OpenSSF Scorecard workflow. | Issue |

## Secrets and key management (ADR + docs/security/key_management.md)

**Inventory of secrets**

| Secret | Used for | Local (laptop) | Cloud (VM) |
|---|---|---|---|
| Vault master key (KEK) | wraps the per-user data keys | Windows Credential Manager (DPAPI) through `keyring`, generated on first run | Docker secret file, or OpenBao/KMS if the institution has one |
| Per-user data keys (DEK) | encrypt that user's vault (AES-GCM) | stored wrapped by the KEK, next to the user data | same |
| Session signing secret | signs login sessions | not needed (no login) | Docker secret |
| `OPENROUTER_API_KEY` | LLM calls | not used | Docker secret |
| Admin bootstrap password | first login only | not used | one-time value; a password change is forced at first login |
| TLS certificates | HTTPS | not used | managed by Caddy in the `caddy_data` volume (mode 700) |
| PyPI / CI credentials | releases | not used | none long-lived: PyPI trusted publishing (OIDC); GitHub Environments with required reviewers |

**Rules**
1. **Never in git.** Only `.env.example` and `secrets.example/` are committed. gitleaks runs in pre-commit and CI, and GitHub secret scanning has push protection on.
2. **Files, not environment variables, in the cloud.**
   - Docker Compose `secrets:` are mounted read-only at `/run/secrets/*`. Settings read `*_FILE` paths.
   - Environment variables leak through `docker inspect`, `/proc` and crash reports.
   - On the host, the files belong to root with mode 600 in `/etc/jura_bot/secrets/`.
   - The deployment config may be kept encrypted with **SOPS + age**, so institutions can version it safely.
3. **Envelope encryption for the vault.**
   - The KEK wraps a separate DEK for each user.
   - KEK rotation only re-wraps the DEKs: `jura-bot keys rotate`.
   - Deleting a user's DEK is **crypto-shredding**. It makes that user's data unreadable in backups too, which helps with GDPR erasure.
4. **Keep keys apart from backups.**
   - Data backups never contain the KEK.
   - A recovery copy of the KEK is held offline, in the institution's password manager or in a sealed escrow under two-person control.
   - Locally, the first run offers to "export a recovery key" to a place the user chooses. Without it, data is lost if Windows is reinstalled, and this trade-off is shown to the user.
5. **Least privilege and limits.**
   - Separate OpenRouter keys for dev, staging, prod and eval, each with a spending limit set in OpenRouter.
   - Keys are rotated every 90 days, when staff change, and immediately if a leak is suspected.
6. **Secrets in memory and logs.**
   - All secrets are pydantic `SecretStr` and never appear in reprs.
   - The log filter redacts key patterns.
   - Error pages show no configuration.
7. **Passwords:** **argon2id** (`argon2-cffi`, OWASP parameters) instead of bcrypt.
8. **Disk encryption:** BitLocker is recommended on laptops (checked by `jura-bot doctor`, which only warns), and an encrypted volume on the VM.
9. **Runbooks** in `key_management.md`:
   - Generating the keys and the first setup.
   - Rotating the KEK, the OpenRouter key and the session secret.
   - What to do after a leaked key: revoke, rotate, check the OpenRouter activity log, and note it in the incident log.
   - Restoring from backup together with the escrowed key.

**Tests** (`tests/security/test_secrets.py`):
- Secrets never appear in logs, reprs or error output.
- A rotated KEK still decrypts every vault.
- After crypto-shredding, the user's vault cannot be decrypted.
- Startup fails with a clear message if a secret file is missing or world-readable.

## Pre-PR workflow (each phase ships as one feature branch and one PR)
1. Branch `feat/<phase>` from `main`, with conventional commits signed off with `-s` and carrying the Claude co-author trailer.
2. Before opening the PR, update:
   - `.gitignore`: data/, `.env*` except the examples, `*.db`, chroma/, eval/reports/, caches, dist/, site/, the installer output, `*.log`.
   - `README.md`: features, quickstart (local and cloud), screenshots, the architecture Mermaid diagram, links to docs, license badge, citation.
   - `CLAUDE.md`: commands, architecture, invariants (mandatory pseudonymization, no real data, the doc gate), test markers.
   - `CHANGELOG.md`: the `[Unreleased]` entries plus the development metrics (tokens and cost from `/cost` or ccusage, hours from `scripts/dev_metrics.py`).
   - `CONTRIBUTORS.md`: Claude listed as a contributor.
3. Run `pre-commit run -a`, `uv run pytest -m "not eval"`, `reuse lint` and `scripts/check_docs.py` locally.
4. Open the PR with `gh pr create`, filling in the PR template checklist and ending the description with the Claude Code attribution line. CI must be green, and CODEOWNERS review is required for privacy and llm.

## Mermaid diagrams (docs/architecture/*.md, rendered by GitHub and mkdocs; context + container also in README)

**C4 context**
```mermaid
flowchart LR
  user([Legal professional]) -->|browser| app[Jura Bot]
  admin([Administrator]) -->|manage users, evals| app
  app -->|pseudonymized prompts only| openrouter[(OpenRouter LLM API\nZDR, no data collection)]
  app -->|local inference| ollama[(Ollama\nLLM + embeddings)]
  docs[/PDF, scanned PDF, TXT/] --> user
```

**Containers – cloud deployment**
```mermaid
flowchart LR
  browser([Browser]) -->|HTTPS 443| caddy[Caddy\nTLS, headers, rate limit]
  subgraph VM [VM - Docker, internal network]
    caddy -->|8501| app[Streamlit app\njura_bot core]
    app --> ollama[Ollama\nbge-m3 embeddings]
    app --> data[(Volume: per-user\nChroma, vault.db, meta.db)]
    app --> users[(users.db, usage, audit)]
  end
  app -->|pseudonymized only| or[(OpenRouter)]
```

**Containers – local deployment**
```mermaid
flowchart LR
  icon([Desktop icon]) --> launcher[launcher.pyw] --> app[Streamlit 127.0.0.1]
  app --> ollama[Ollama local\nLLM + embeddings]
  app --> tess[Tesseract OCR]
  app --> data[(%LOCALAPPDATA%/jura_bot\nChroma, vault, meta)]
```

**Ingestion sequence**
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

**Query sequence and trust boundary**
```mermaid
sequenceDiagram
  actor U as User
  participant P as Pipeline
  participant S as Pseudonymizer+Vault
  participant V as VectorStore(user)
  participant G as PseudonymizationGuard
  participant L as LLM (Ollama / OpenRouter)
  U->>P: question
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

Also planned: a **data model / isolation** ER diagram (users → documents → chunks, vault entries, usage) and a **CI/CD pipeline** flowchart (lint → tests → security scans → build → publish).

## Dependencies
- **Core:** langchain-core, langchain-community (BM25Retriever), rank-bm25, rapidfuzz (quote verification), sentence-transformers (local cross-encoder reranker), langchain-text-splitters, langchain-ollama, langchain-chroma, chromadb, presidio-analyzer, presidio-anonymizer, spacy, langdetect, pypdf, argon2-cffi, cryptography, keyring, pydantic-settings, python-dotenv.
- **Extras:**
  - `[ui]`: streamlit, plotly, pandas
  - `[ocr]`: pytesseract, pypdfium2
  - `[cloud]`: langchain-openai
  - `[export]`: python-docx, reportlab
  - `[eval]`: hypothesis, faker
  - `[dev]`: pytest, pytest-cov, mypy, ruff, bandit, pip-audit, pre-commit, reuse, mkdocs-material, mkdocstrings
- **Removed from the current list:** `dotenv` (an unrelated package; replaced by `python-dotenv`), `matplotlib` (plotly covers the charts) and `requests` (unused; httpx comes in through the LangChain packages).
- **spaCy models:** installed with `jura-bot doctor --install-models`, and pinned in the Dockerfile and the installer.
- **Python version:** `requires-python = ">=3.12"`. CI tests on 3.12 and the Docker image uses 3.12. There is no upper bound, because a library should not set one.
- **pyproject metadata:** license `EUPL-1.2`, classifiers, project URLs, keywords, and a scripts entry `jura-bot = "jura_bot.cli:main"`.

## Implementation sequence
0. **Open-source foundation** (first PR):
   - Files: LICENSE (EUPL-1.2), REUSE setup, CONTRIBUTING (with the DCO and the AI-assistance policy), CODE_OF_CONDUCT, GOVERNANCE, SECURITY, SUPPORT, CITATION.cff, CONTRIBUTORS (with Claude), the issue and PR templates, and CODEOWNERS.
   - Also: the pyproject restructure (extras, metadata, Python 3.12), the updated .gitignore, README, CLAUDE.md and CHANGELOG, the pre-commit setup, CI skeleton, DCO check and Dependabot.
   - Docs: the mkdocs skeleton and the Mermaid architecture diagrams.
   - `ROADMAP.md`. GitHub milestones (one per phase) and issues for the backlog, created with `gh`.
   - **This plan moves into the repo.** The plan file lives outside the repo, in `~/.claude/plans`, so it is copied in as **`docs/design/0001-initial-design.md`**:
     - Header: status Accepted, date, authors including Claude, and decision log.
     - It is a frozen snapshot of the original reasoning, alternatives and decisions. Later changes go in new design docs or ADRs, never as edits to it.
   - Its content is then split into the living docs:
     - Context, goals and constraints go to arc42 chapters 1–3.
     - The architecture and Mermaid diagrams go to arc42 chapters 4–8 and `docs/architecture/c4/`.
     - Each decision gets an ADR: Python 3.12, mandatory pseudonymization, pseudonymize before embedding, Ollama embeddings in the cloud, Chroma per user, hybrid retrieval with code-checked citations, app-managed auth with argon2id, envelope encryption, Caddy, EUPL-1.2 with DCO, PyPI extras, no external tracing.
     - The testing strategy goes to `docs/testing/test_strategy.md`.
     - Secrets go to `docs/security/key_management.md`.
     - The AI Act and GDPR material goes to `docs/ai-act/` and `docs/governance/`.
     - The backlog goes to `ROADMAP.md` and GitHub Issues.
   - This session is exported to `docs/development/sessions/2026-12-02-initial-design.md` (redacted and reviewed), and `docs/requirements.md` is seeded with the REQ ids taken from it.
   - `docs/index.md` links everything, and `CLAUDE.md` points future sessions to `docs/design/`, `docs/architecture/adr/` and the invariants.
1. Shared core (with the interfaces, registry, pipeline and CLI) and the local Streamlit app. Pseudonymization is mandatory and enforced from day one. This step also includes the prompts, the skills, the `docs/` tree with filled templates (intended purpose, risk classification, initial ADRs, threat model, system card, risk register) and the doc gate.
2. Validate PDF extraction, OCR, pseudonymization (privacy suite), embeddings and RAG with Ollama, and build the first eval baseline.
3. The cloud entry point with OpenRouter (ZDR) behind the guard, plus usage and cost tracking.
4. Multi-user auth and isolation, the admin and eval-review pages, and the security tests.
5. Docker, Caddy and HTTPS deployment. Hardening, ZAP, TLS and header checks, the pentest checklist.
6. The Windows installer and desktop shortcut. AI Act docs finalised (Annex IV technical documentation, DPIA, model cards, eval report, pentest report), SBOM, and v1.0.0 in the CHANGELOG with metrics.
7. **First public release:**
   - PyPI trusted publishing with provenance, and the docs site on GitHub Pages.
   - The example plugin, and the Zenodo DOI.
   - OpenSSF Scorecard ≥ 7 is the target.

Each phase is one branch and one PR, and follows the pre-PR workflow above.

## Verification
- `uv run ruff check . && uv run mypy src && uv run pytest -m "not eval"`. A single test runs with `uv run pytest tests/privacy/test_pseudonymizer.py::test_iban_recall -q`.
- `uv run pytest -m privacy` must pass, with zero leaks, before every commit that touches ingestion, the LLM or logging.
- `uv run pytest -m eval` (Ollama running) writes a report under eval/reports and compares it with the baseline.
- `uv run pytest -m security`, plus the CI scans (bandit, pip-audit, gitleaks, trivy).
- **Packaging:** `uv build`, then install the wheel into a fresh venv and run `python -c "import jura_bot"`, confirming the core imports without Streamlit. Run `pip install dist/*.whl[ui,ocr]` and `jura-bot doctor`. Run `reuse lint` and `mkdocs build --strict`, which also checks that the Mermaid diagrams render.
- **Plugin check:** install `examples/custom_recognizer_plugin` and confirm that `jura-bot doctor` lists it and the privacy tests pick up its entity.
- Manual local check: `uv run streamlit run src/jura_bot/apps/local.py`. Index a statute excerpt, a judgment and a contract, then ask a case question that names a norm. Expected: an assessment where every [n] resolves to a consulted document, page and quote that is really in the source; a question outside the corpus returns "insufficient basis". Upload a text PDF, a scanned PDF and a TXT, ask questions, and check the citations, the re-identified answer and the AI notice.
- Cloud check:
  - Run `docker compose -f deploy/docker-compose.yml up -d`, open `https://<domain>` and check the certificate and headers.
  - Run the ZAP baseline scan.
  - Confirm isolation between two users, and confirm in the OpenRouter activity log that prompts contain only tokens.
- Windows check: install on a clean VM, double-click the icon, and the app opens in the browser.
