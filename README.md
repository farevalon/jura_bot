# jura_bot

[![License: EUPL-1.2](https://img.shields.io/badge/license-EUPL--1.2-blue)](LICENSE)
[![REUSE](https://img.shields.io/badge/REUSE-compliant-green)](https://reuse.software/)
![Status: pre-alpha](https://img.shields.io/badge/status-pre--alpha-orange)
[![CI](https://github.com/farevalon/jura_bot/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/farevalon/jura_bot/actions/workflows/ci.yml)
[![Docs](https://github.com/farevalon/jura_bot/actions/workflows/docs.yml/badge.svg?branch=main)](https://farevalon.github.io/jura_bot/)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue?logo=python&logoColor=white)](pyproject.toml)
[![uv](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json)](https://github.com/astral-sh/uv)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Checked with mypy](https://img.shields.io/badge/mypy-checked-2a6db2)](https://mypy-lang.org/)
[![pre-commit](https://img.shields.io/badge/pre--commit-enabled-brightgreen?logo=pre-commit)](https://github.com/pre-commit/pre-commit)
[![DCO](https://img.shields.io/badge/DCO-signed--off-blue)](CONTRIBUTING.md#developer-certificate-of-origin-dco)

**A privacy-first legal research assistant.** You ask a legal question or describe a case. jura_bot searches **your own documents** (statutes, judgments, contracts, guidelines) and returns a structured assessment, listing exactly which documents, pages and passages it relied on.

- **Pseudonymization is mandatory.** Names, addresses, IBANs, case numbers and other personal data are replaced with tokens such as `[PERSON_1]` before any language model or index sees them. Originals appear again only on your screen.
- **Verified citations.** Every quoted passage is checked against the source in code. Claims without support are flagged as *unbelegt* (not backed by a source). If your documents don't answer the question, jura_bot says so instead of guessing.
- **Local or cloud.**
  - **Local:** a Windows laptop with a desktop icon, using local models through [Ollama](https://ollama.com).
  - **Cloud:** a server for several users, reached over HTTPS, using [OpenRouter](https://openrouter.ai) with zero data retention.
- **PDF, scanned PDF (OCR) and TXT**, in German and English.

> **Status: pre-alpha, phase 1 of 7.** The foundation is in place, and so are the privacy core (pseudonymization, the encrypted per-user vault, the guard in front of every model), ingestion (`jura-bot ingest` indexes PDF and TXT files, with OCR for scans), the assessment (`jura-bot ask "…"` answers from your documents with citations verified in code) and the evaluation (`jura-bot eval run` measures name detection per name origin, retrieval, citations, refusals and prompt-injection resistance on synthetic data, and writes an [audit report](reports/evaluation/latest.md)). The app follows. See [ROADMAP.md](ROADMAP.md).
>
> **Not legal advice.** jura_bot is a research aid. Always check its output against the cited original sources. It is not intended for use by judicial authorities to decide cases (see [intended purpose](docs/ai-act/intended_purpose.md)). It is provided "as is", without warranty; read the full [disclaimer](DISCLAIMER.md).

## For non-developers (short version)

You don't need any technical knowledge to use jura_bot. In five steps:

1. **Get jura_bot.** On a laptop, an installer will put an icon on your desktop. On a server, your organisation gives you a web address and a login. *Both are still being built; until then a developer has to set it up for you.*
2. **Add your documents:** statutes, judgments, contracts, guidelines, as PDF (scans too) or text files, in German or English.
3. **Ask your question** in your own words, or describe the case.
4. **Read the assessment.** Every statement names the document, page and passage it is based on. A statement whose quote cannot be found in your documents is marked *unbelegt* (not backed by a source). If your documents do not answer the question, jura_bot says so.
5. **Check before you rely on it.** The answers are written with the help of artificial intelligence (AI), can be wrong, and are not legal advice.

**Privacy:** names and other personal details are replaced by placeholders such as `[PERSON_1]` before the AI reads anything, and appear again only on your screen. On a laptop, everything stays on your computer.

**Cost:** on a laptop, using jura_bot costs nothing beyond your own computer. On a server, your organisation pays the AI service per question, usually a fraction of a cent.

The detailed **[user guide](https://farevalon.github.io/jura_bot/user_guide/)** explains installation, asking good questions, managing your documents, privacy, limits and common questions.

## How it works

```mermaid
flowchart LR
  user(["Legal professional"]) -->|browser| app["Jura Bot"]
  admin(["Administrator"]) -->|"manage users, evals"| app
  app -->|"pseudonymized prompts only"| openrouter[("OpenRouter LLM API<br/>ZDR, no data collection")]
  app -->|"local inference / embeddings"| ollama[("Ollama<br/>LLM + embeddings")]
  docs[/"PDF, scanned PDF, TXT"/] --> user
```

| Cloud deployment | Local deployment |
|---|---|
| Browser → Caddy (HTTPS) → Streamlit app → Ollama (embeddings on the VM) + OpenRouter (pseudonymized prompts only) | Desktop icon → launcher → Streamlit on 127.0.0.1 → Ollama (LLM + embeddings) + Tesseract OCR |

The full diagrams are in [docs/architecture](docs/architecture/arc42.md).

## Installation

**Users:** a one-click Windows installer (desktop icon) and a server deployment reached by web address are planned for phases 6 and 5. See the [user guide](docs/user_guide/installation.md).

**Developers:** you need [uv](https://docs.astral.sh/uv/), [Ollama](https://ollama.com), and [Tesseract](https://github.com/tesseract-ocr/tesseract) with German and English (needed only for scanned PDFs).

```sh
git clone https://github.com/farevalon/jura_bot.git
cd jura_bot
uv sync --all-extras                        # Python 3.12 + all extras + dev tools
uv run jura-bot doctor --install-models     # installs the spaCy models, checks the environment
ollama pull qwen3:8b && ollama pull bge-m3  # local chat model and embeddings
```

The **[developer setup guide](docs/development/setup.md)** has step-by-step instructions for Windows, Linux and macOS, including how to keep models and caches off a full C: drive and how to fix common problems. On Windows, `scripts/setup-dev-windows.ps1` sets up the folders and environment variables for you (`-WhatIf` for a dry run, `-Undo` to revert).

### Installing as a library

The core can be used without Streamlit, so you can build your own interface on top of it. Optional extras add the rest:

```sh
pip install jura-bot                 # core (from phase 7 on PyPI)
pip install "jura-bot[ui,ocr]"       # + Streamlit UI and OCR
pip install "jura-bot[all]"          # everything: ui, ocr, cloud, export, eval
```

## Development

```sh
uv run pre-commit install --hook-type pre-commit --hook-type commit-msg
uv run pytest                       # unit, privacy and security tests (eval excluded)
uv run pytest -m privacy            # pseudonymization guarantees, which block a release
                                    # (needs the spaCy models; JURA_REQUIRE_NLP=1 fails instead of skipping)
uv run pytest tests/unit/test_cli.py::test_version_command -q   # a single test
uv run jura-bot eval run            # model evaluation on synthetic data (needs Ollama, 1-2 h)
                                    # -> reports/evaluation/latest.md (the audit record)
uv run ruff check . && uv run mypy src
uv run reuse lint                   # licence compliance
uv run mkdocs serve                 # documentation site at http://127.0.0.1:8000, reloads on save
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the DCO sign-off, the doc gate and the policy on AI-assisted contributions.

## Documentation

The documentation is one site on GitHub Pages, in the Read the Docs style: **<https://farevalon.github.io/jura_bot/>** ([ADR-0027](docs/architecture/adr/0027-one-documentation-site-on-github-pages.md)). It has two parts:

- **User guide**, for people who use jura_bot without technical knowledge: installation, asking questions, your documents, privacy, limits, FAQ.
- **Developer and compliance documentation:** setup, architecture, ADRs, security, testing, the API reference, the EU AI Act and data-protection documents, and models and evaluation.

Every page is also readable on GitHub under [`docs/`](docs/index.md).

| Topic | Where |
|---|---|
| Using and installing | [user guide](docs/user_guide/index.md) · [developer setup](docs/development/setup.md) |
| Requirements and design | [requirements](docs/requirements.md) · [initial design](docs/design/0001-initial-design.md) · [ADRs](docs/architecture/adr/README.md) · [arc42](docs/architecture/arc42.md) |
| EU AI Act and GDPR | [docs/ai-act](docs/ai-act/intended_purpose.md) · [DPIA](docs/governance/dpia.md) · [risk register](docs/governance/risk_register.md) |
| Security | [SECURITY.md](SECURITY.md) · [threat model](docs/security/threat_model.md) · [key management](docs/security/key_management.md) |
| AI engineering | [system card](docs/ai/system_card.md) · [prompt registry](docs/ai/prompt_registry.md) · [test strategy](docs/testing/test_strategy.md) |
| Project | [ROADMAP](ROADMAP.md) · [CHANGELOG](CHANGELOG.md) · [GOVERNANCE](GOVERNANCE.md) · [CONTRIBUTORS](CONTRIBUTORS.md) |

## Contributing

Institutions and individuals are welcome to contribute, for example plugins for other jurisdictions, translations, or synthetic evaluation data. Read [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md). **Never share real case data.**

This project is developed with the help of Claude (Anthropic) through Claude Code. A human maintainer reviews and signs off every change (see [CONTRIBUTORS.md](CONTRIBUTORS.md)).

## Citation and license

If you use jura_bot in research, please cite it using [CITATION.cff](CITATION.cff).

Licensed under the [European Union Public Licence v1.2](LICENSE) (EUPL-1.2). The project is [REUSE](https://reuse.software/) compliant, and third-party and model licenses are listed in [docs/licensing.md](docs/licensing.md).
