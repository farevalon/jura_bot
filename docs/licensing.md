# Licensing

> **Requires legal review.** This document provides structure, not legal advice. Status of AI Act harmonised standards/timelines last checked: 2026-12-02.

## Project license

Jura Bot is licensed under the **European Union Public Licence v. 1.2 (EUPL-1.2)**, see `LICENSE`.

## REUSE

The repository follows the [REUSE specification](https://reuse.software/). Copyright and license information is declared through SPDX headers or `REUSE.toml`. CI runs `reuse lint`, and a PR fails if a file has no license information.

## Third-party policy

1. **Compatible licenses only** for runtime dependencies shipped with or required by the package: permissive (MIT, BSD, Apache-2.0, ISC, PSF) or weak copyleft that EUPL-1.2 can accommodate (for example MPL-2.0 for dev/test tools). Anything else needs a maintainer decision recorded in an ADR.
2. **Avoid AGPL dependencies.** For example, PyMuPDF is AGPL-3.0 (or commercial); **pypdfium2 is used instead** for rendering pages for OCR.
3. Dev-only tools (not shipped in the wheel or the Docker image) may have other licenses, but are still listed.
4. New dependencies: the license is checked in the PR; this table is updated in the same PR. The CycloneDX SBOM per release lists the licenses of the resolved dependency tree.
5. Models are not Python dependencies. Their licenses are recorded here and in the model cards ([ai/model_cards/](ai/model_cards/README.md)). Institutions must check the license of every model they configure.

## Planned dependencies

"verify" means the license must be confirmed from the package metadata of the pinned version before release (TODO phase 6, from the SBOM).

### Core

| Package | License |
|---|---|
| langchain-core | MIT |
| langchain-community | MIT |
| langchain-text-splitters | MIT |
| langchain-ollama | MIT |
| langchain-chroma | MIT |
| chromadb | Apache-2.0 |
| rank-bm25 | Apache-2.0 (verify) |
| rapidfuzz | MIT |
| sentence-transformers | Apache-2.0 |
| presidio-analyzer | MIT |
| presidio-anonymizer | MIT |
| spacy | MIT |
| langdetect | Apache-2.0 |
| pypdf | BSD-3-Clause |
| argon2-cffi | MIT |
| cryptography | Apache-2.0 OR BSD-3-Clause |
| keyring | MIT |
| pydantic-settings | MIT |
| python-dotenv | BSD-3-Clause |
| torch (transitive, via sentence-transformers / spaCy) | BSD-3-Clause (verify) |

### Extras

| Extra | Package | License |
|---|---|---|
| `ui` | streamlit | Apache-2.0 |
| `ui` | plotly | MIT |
| `ui` | pandas | BSD-3-Clause |
| `ocr` | pytesseract | Apache-2.0 |
| `ocr` | pypdfium2 | Apache-2.0 OR BSD-3-Clause (verify; bundles PDFium binaries with their own notices) |
| `cloud` | langchain-openai | MIT |
| `export` | python-docx | MIT |
| `export` | reportlab | BSD-style (verify) |
| `eval` | hypothesis | MPL-2.0 |
| `eval` | faker | MIT |

### Dev (not shipped)

| Package | License |
|---|---|
| pytest | MIT |
| pytest-cov | MIT |
| mypy | MIT |
| ruff | MIT |
| bandit | Apache-2.0 |
| pip-audit | Apache-2.0 |
| pre-commit | MIT |
| reuse | verify (GPL-3.0-or-later expected; dev tool only) |
| mkdocs-material | MIT |
| mkdocstrings | ISC |

### External programs (not Python dependencies)

| Program | Use | License |
|---|---|---|
| Ollama | local LLM and embedding runtime | MIT |
| Tesseract OCR (+ `deu`, `eng` traineddata) | OCR | Apache-2.0 |
| Caddy | reverse proxy, TLS | Apache-2.0 |

## Models

| Model | Use | License | Notes |
|---|---|---|---|
| bge-m3 (BAAI) | embeddings | MIT | |
| bge-reranker-v2-m3 (BAAI) | reranker | verify (Apache-2.0 expected) | |
| spaCy `de_core_news_lg` | NER (German) | MIT (verify per version) | Trained on third-party corpora; check the model's own license notes |
| spaCy `en_core_web_lg` | NER (English) | MIT (verify per version) | Same |
| Llama models (Meta), if chosen for Ollama | generator / judge | Llama Community License | Not an OSI open-source license: acceptable-use policy, attribution ("Built with Llama"), extra terms above a monthly-active-user threshold; check the version-specific license |
| Qwen models (Alibaba), if chosen (for example `qwen3:14b`) | generator / judge | verify per model and size | Many Qwen3 models are Apache-2.0; some earlier Qwen releases use the Qwen license |
| OpenRouter models | cloud generator | provider terms per model | Recorded in the model card; OpenRouter terms of service and DPA apply |

Concrete model choices: TODO (phase 2/3), see [ai/model_cards/](ai/model_cards/README.md).
