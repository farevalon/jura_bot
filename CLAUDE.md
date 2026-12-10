# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

jura_bot is a privacy-first legal RAG assistant. A user asks a legal question; the app returns a structured assessment based only on that user's indexed documents (PDF, scanned PDF, TXT; German and English), with code-verified citations. It has two deployments built from one core:
- **local:** a Windows laptop, Ollama for the LLM and embeddings, started from a desktop icon;
- **cloud:** a Docker VM behind Caddy/HTTPS, several users, OpenRouter with zero data retention, embeddings computed on the VM.

**Status:** phase 1 of 7. PR 1a: `config.py`, `log.py`, `storage/`, `privacy/` (keys, vault, pseudonymizer), `llm/guard.py`, `interfaces.py`, `registry.py`, `plugins/de_law`. PR 1b: `pipeline.py` (`ingest`, documents, `reindex`), `ingestion/` (validation, loaders, OCR), `indexing/` (chunking, Ollama embeddings, embedded Chroma, BM25), `storage/meta.py`, CLI `ingest`/`documents`/`reindex`. PR 1c: `rag/` (prompts, schemas, norms, citations, retrieval, assessment), `llm/` (client, catalog, usage), `prompts/`, `i18n/`, `Pipeline.assess`, CLI `ask`. PR 1d: `eval/` (synthetic datasets `pii_corpus_v1` and `legal_qa_v1`, suites, thresholds, report), CLI `eval run`/`eval report`, `reports/evaluation/{latest.md,history.csv}` (first baseline 2026-12-05: 13 of 15 checks pass; the pseudonymization gaps were fixed on 2026-12-10, and the pseudonymization suite passes 4 of 4). `network.py`: local mode reaches only loopback (ADR-0024). **Evaluations are cloud-first** (OpenRouter, zero data retention); local model runs come at the end. In progress: the AGG dataset, the OpenRouter provider, the LLM judge and human review. Next: 1e app (Streamlit must run with `gatherUsageStats = false` and bind to `127.0.0.1`). **Find code fast:** `uv run python scripts/code_map.py` (or the "Code map" page of the developer docs). The architecture below is the target; build it phase by phase according to `ROADMAP.md` and the phase-1 plan.

## Invariants (never break these)

1. **Pseudonymization is mandatory in BOTH modes**, with no flag, config or env var to disable it.
   - Only `PseudonymizedText` may reach chat models, embeddings, the vector store and logs.
   - Re-identification happens only after the LLM step, with the owning user's vault.
   - Run the `pseudonymization-check` skill whenever you touch `ingestion/`, `privacy/`, `llm/`, `rag/`, `prompts/`, storage or logging.
2. **No real case data or personal data** anywhere in the repo: tests, fixtures, examples and issues use synthetic (Faker) data only.
3. **The core must not import Streamlit.** UI code lives in `ui/` and `apps/` (the `[ui]` extra). `tests/unit/test_cli.py` checks this.
4. **Logs carry no content.** Log ids, counts and timings, never text, names, file names or answers.
5. **Prompts are versioned files** in `src/jura_bot/prompts/` with a front-matter header. Bump the version on every change, and never edit prompts at runtime.
6. **No external tracing services** such as LangSmith (ADR-0013).
7. **Local mode stays on the machine** (ADR-0024): at runtime it connects only to loopback (Ollama on `127.0.0.1`). No telemetry, no downloads, no remote or Ollama cloud models; downloads are explicit set-up steps (`ollama pull`, `jura-bot doctor --install-models`). A new dependency that fetches anything on its own must be made offline in `network.py` and covered by `tests/security/test_local_offline.py`.

## Commands

Python 3.12, managed with **uv**. On this machine drive C: is nearly full, so prefix uv commands with `UV_CACHE_DIR=/d/.uv-cache`.

```sh
uv sync --all-extras                          # all extras + dev group
uv run jura-bot doctor [--install-models]     # environment check / install spaCy models
uv run pytest                                 # default run excludes -m eval
uv run pytest tests/unit/test_cli.py::test_version_command -q   # single test
uv run pytest -m privacy                      # pseudonymization guarantees (release-blocking)
JURA_REQUIRE_NLP=1 uv run pytest              # fail (not skip) when the spaCy models are missing, as CI does
uv run jura-bot eval run [--suite pseudonymization] [--models a,b] [--limit 3 --no-report]
                                              # model evaluation (needs Ollama; 1-2 h); writes reports/evaluation/latest.md
uv run jura-bot eval report reports/evaluation/runs/<ts>/results.json   # re-render the report only (no models)
uv run ruff check . && uv run ruff format --check . && uv run mypy src
uv run bandit -q -r src -c pyproject.toml
uv run reuse lint                             # every file needs SPDX info (headers in .py, REUSE.toml for the rest)
uv run mkdocs build --strict                  # developer docs (Read the Docs); broken links fail
uv run mkdocs build --strict -f mkdocs.public.yml   # public site (GitHub Pages)
uv run mkdocs serve [-f mkdocs.public.yml]    # live preview at http://127.0.0.1:8000
pwsh scripts/setup-dev-windows.ps1 -WhatIf    # Windows dev env on D: (dry run; -Undo reverts)
uv run python scripts/check_docs.py --base origin/main   # doc gate
```

New `.py` files start with:
```python
# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
```

## Architecture (target; details in docs/architecture/arc42.md)

Layers: `apps/{local,cloud}.py` → `ui/` → `pipeline.py` (facade: `ingest`, `assess`) → the core packages. Extension points are `typing.Protocol`s in `interfaces.py`, with plugins discovered through entry points by `registry.py`.

- `ingestion/`: loaders and per-page OCR fallback (pypdfium2 + Tesseract). Never PyMuPDF, which is AGPL.
- `privacy/`: Presidio + spaCy recognizers, consistent tokens `[PERSON_n]`, and a per-user vault using envelope encryption: a KEK wraps one AES-GCM DEK per user (ADR-0009).
- `indexing/`: chunking with legal separators, Ollama `bge-m3` embeddings, one Chroma collection per user.
- `rag/assessment.py`:
  - issue extraction;
  - hybrid retrieval (BM25 + dense, RRF) with a cross-encoder rerank;
  - a sufficiency check;
  - structured `Assessment` output;
  - **quote verification with rapidfuzz, in code**, flagging unsupported claims "unbelegt";
  - re-identification.
- `llm/`: provider factory, `PseudonymizationGuard` wrapping every model, and a usage/cost ledger.
- `auth/` (cloud only): argon2id passwords, roles admin/user.
- Name detection is layered (ADR-0019): one NER model per detected language, legal-context and pattern rules in `plugins/de_law`, propagation, the always-list. Write `regex` patterns with the Edit/Write tools, never through shell heredocs (escapes such as `\b` get mangled).
- Ingestion pseudonymizes the **whole document** in one pass (pages joined by `PAGE_BREAK`, which contains U+2063; no span may cross a format character) and chunks per page (ADR-0021). Tests use `FakeEmbedder`/`FakeOcr`/`make_pdf`/`FakeChatModel` from `tests/conftest.py`; pytest's temp dir is `.tmp/pytest`.
- The assessment (ADR-0022): build prompts only with `Prompt.render()` / `PseudonymizedText.compose()` from pseudonymized parts; text from the vector store or from a model goes through the pseudonymizer again before it enters a prompt. The guard re-scans each part (`segments()`) with that part's NER `languages`. User-facing notices come from `src/jura_bot/i18n/*.toml` (`t()`), never hard-coded.
- Write and patch code with the Write/Edit tools, not shell heredocs; `scripts/check_control_chars.py` (pre-commit) rejects control characters.
- `storage/paths.py` is the only place that resolves per-user paths. Every storage call takes `user_id`; local mode uses `user_id="local"`.

## Documentation rules

- **Two docs sites from one source** (ADR-0018):
  - **Public site** (GitHub Pages, `mkdocs.public.yml`, deployed by `.github/workflows/docs.yml`): the user guide, `ai-act/`, `governance/`, `ai/`, licensing and the security policy. Developer folders are excluded, and `scripts/mkdocs_hooks.py` rewrites links to them into Read the Docs URLs.
  - **Developer documentation** (Read the Docs, `mkdocs.yml` + `.readthedocs.yaml`): everything, one version per release.
  - **Adding a page:** put it in the `nav` of `mkdocs.yml`, and also in `mkdocs.public.yml` if it is public. The strict build fails otherwise.
  - **The user guide** (`docs/user_guide/`) is plain language for non-programmers: never name models, providers or libraries (`tests/unit/test_user_docs.py`), but always say that answers are AI-generated and not legal advice.
  - **Root files** (CHANGELOG, CONTRIBUTING, SECURITY) are included through `docs/project/*.md` and the hook, never copied.
  - **Two themes** (ADR-0020): the developer site uses MkDocs' `readthedocs` theme with a sidebar grouped like docs.readthedocs.io (Getting started, How-to guides, Explanation, Reference, Compliance, Project); the public site overrides it with Material (`overrides/material/`). Material-only Markdown (tabs, cards, details, Mermaid) gets a fallback in `docs/stylesheets/rtd.css` and `docs/javascripts/mermaid-rtd.mjs`; check both sites when you add such a feature.
  - **Keep the plugin set small:** Material reaches end of life on 2027-05-05.
- **Developer setup:** `docs/development/setup.md` is the single source; README and CONTRIBUTING only link to it.
- **Design records:** `docs/design/0001-initial-design.md` is **frozen**; never edit it. Record a new decision as a new ADR in `docs/architecture/adr/` (MADR template) and update arc42.
- **Doc gate:** a change to `privacy/`, `llm/`, `rag/` or `prompts/` must also update `docs/governance/risk_register.md`, `docs/ai/system_card.md`, or add an ADR. A change to `prompts/`, `llm/model_catalog.toml` or `eval/thresholds.toml` must also commit a new `reports/evaluation/latest.md` (`jura-bot eval run`, ADR-0023; the `run-evals` skill). CI enforces both.
- **Evaluation datasets** (`src/jura_bot/eval/datasets/`) are synthetic and versioned: never edit a released version (`*_v1`); add `*_v2` with its datasheet.
- **Requirements:** they live in `docs/requirements.md`. Link tests to them with `@pytest.mark.req("REQ-…")`.
- **Before any pull request:**
  - update `.gitignore`, `README.md`, `CLAUDE.md`, `CHANGELOG.md` (with development metrics) and `CONTRIBUTORS.md`;
  - export the session record with `scripts/export_session.py`.
  The `release` skill covers all of this.
- **Commits:**
  - use Conventional Commits, **signed off** (`git commit -s`, DCO), with a `Co-Authored-By: Claude <noreply@anthropic.com>` trailer;
  - ask the user before pushing or opening a PR.
- **Session transcripts:** never commit raw `*.jsonl` transcripts, only the curated, redacted records in `docs/development/sessions/`.

## Agent tooling

- `.claude/skills/`:
  - `pseudonymization-check`, `compliance-check`, `release` and `run-evals` belong to this project.
  - `developing-with-streamlit` is a symlink into `.venv`. If `.venv` is rebuilt, restore it with `uv run streamlit skills --yes`. Use it for any work in `ui/`.
- `.claude/settings.json` enables the project-scoped `openrouter` and `langchain-skills` plugins.
- `setup_project.py` is the original bootstrap script; it is not part of the app.
