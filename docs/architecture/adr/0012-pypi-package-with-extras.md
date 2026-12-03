# 0012 – Publish to PyPI as a package with extras

## Status

Accepted

## Date

2026-12-02

## Context

Other institutions should be able to reuse the core with their own UI, models or jurisdiction. Not every user of the core needs Streamlit, OCR or the cloud LLM client.

## Decision

- `jura-bot` is published on PyPI, built with `uv build`. The **core installs without Streamlit**.
- Extras:
  - `[ui]`: streamlit, plotly, pandas
  - `[ocr]`: pytesseract, pypdfium2
  - `[cloud]`: langchain-openai
  - `[export]`: python-docx, reportlab
  - `[eval]`, `[dev]` and `[all]`
- spaCy models are not PyPI dependencies; `jura-bot doctor --install-models` downloads them.
- The public API is exactly what `jura_bot/__init__.py` exports, and SemVer applies to it.

## Consequences

- A slim core that scripts and other UIs can use.
- The release workflow smoke-tests the wheel in a clean venv, checking that it imports without Streamlit.
- Deprecation policy: a warning for one minor release, removal in the next major.

## Alternatives considered

- One monolithic app with every dependency – heavy, and forces Streamlit on everyone who reuses the core.
- A separate package per component – more release overhead.

## Links

- [Initial design](../../design/0001-initial-design.md)
- [CI/CD](../cicd.md)
