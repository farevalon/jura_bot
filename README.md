# jura_bot

[![License: EUPL-1.2](https://img.shields.io/badge/license-EUPL--1.2-blue)](LICENSE)
[![REUSE](https://img.shields.io/badge/REUSE-compliant-green)](https://reuse.software/)
![Status: pre-alpha](https://img.shields.io/badge/status-pre--alpha-orange)

**A privacy-first legal research assistant.** You ask a legal question or describe a case. jura_bot searches **your own documents** (statutes, judgments, contracts, guidelines) and returns a structured assessment, listing exactly which documents, pages and passages it relied on.

- **Pseudonymization is mandatory.** Names, addresses, IBANs, case numbers and other personal data are replaced with tokens such as `[PERSON_1]` before any language model or index sees them. Originals appear again only on your screen.
- **Verified citations.** Every quoted passage is checked against the source in code. Claims without support are flagged as *unbelegt* (not backed by a source). If your documents don't answer the question, jura_bot says so instead of guessing.
- **Local or cloud.**
  - **Local:** a Windows laptop with a desktop icon, using local models through [Ollama](https://ollama.com).
  - **Cloud:** a server for several users, reached over HTTPS, using [OpenRouter](https://openrouter.ai) with zero data retention.
- **PDF, scanned PDF (OCR) and TXT**, in German and English.

> **Status: pre-alpha, phase 1 of 7.** The foundation is in place, and so are the privacy core (pseudonymization, the encrypted per-user vault, the guard in front of every model) ingestion (`jura-bot ingest` indexes PDF and TXT files, with OCR for scans) and the assessment (`jura-bot ask "…"` answers from your documents with citations verified in code) and the evaluation (`jura-bot eval run` measures name detection per name origin, retrieval, citations, refusals and prompt-injection resistance on synthetic data, and writes an [audit report](reports/evaluation/latest.md)). The app follows. See [ROADMAP.md](ROADMAP.md).
>
> **Not legal advice.** jura_bot is a research aid. Always check its output against the cited original sources. It is not intended for use by judicial authorities to decide cases (see [intended purpose](docs/ai-act/intended_purpose.md)). It is provided "as is", without warranty; read the full [disclaimer](DISCLAIMER.md).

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
uv run mkdocs serve                 # developer docs at http://127.0.0.1:8000, reloads on save
uv run mkdocs serve -f mkdocs.public.yml   # public site preview
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the DCO sign-off, the doc gate and the policy on AI-assisted contributions.

## Documentation

The documentation is published as two sites from the same files ([ADR-0018](docs/architecture/adr/0018-separate-public-and-developer-docs.md)):

- **Public site, for users, deployers and auditors:** <https://farevalon.github.io/jura_bot/>. It has the user guide, EU AI Act, data protection and risks, and models and evaluation.
- **Developer documentation:** <https://jura-bot.readthedocs.io/>. It has everything, including architecture, ADRs, security internals, testing and the API, with one version per release kept for audit.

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
