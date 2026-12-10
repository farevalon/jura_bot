# Contributing to jura_bot

Thank you for helping. jura_bot is meant to be shared, forked and extended by other institutions. This guide explains how to contribute safely.

## Ground rules (non-negotiable)

1. **Pseudonymization is mandatory in every mode.** No change may send, store or log original personal data. Any change to `privacy/`, `llm/`, `rag/`, `ingestion/` or logging must keep `uv run pytest -m privacy` green.
2. **Never commit real case files or real personal data**, including in tests, examples and issues. Fixtures are synthetic only, generated with Faker.
3. **No secrets in git.** gitleaks runs in pre-commit and in CI.

## Development setup

Follow the [developer setup guide](docs/development/setup.md) (Windows, Linux and macOS; on Windows, `scripts/setup-dev-windows.ps1` does the environment part). In short:

```sh
uv sync --all-extras          # Python 3.12 venv with all extras + dev tools
uv run pre-commit install --hook-type pre-commit --hook-type commit-msg
uv run jura-bot doctor --install-models
```

Preview the documentation site with `uv run mkdocs serve`; it reloads when you save a file. The README keeps a short version of the user guide ("For non-developers"): update it when the user guide changes. Pages in `docs/user_guide/` are for non-programmers: describe what jura_bot does in plain language and never name models, providers or libraries. `tests/unit/test_user_docs.py` checks this.

Checks to run before opening a pull request:

```sh
uv run pre-commit run --all-files
uv run pytest                  # default run excludes the eval marker
uv run reuse lint
uv run python scripts/check_docs.py --base origin/main
```

## Developer Certificate of Origin (DCO)

All commits must be signed off. This certifies that you wrote the change or otherwise have the right to submit it under the project license ([developercertificate.org](https://developercertificate.org/)):

```sh
git commit -s -m "feat(privacy): add IBAN recognizer"
```

A CI check rejects pull requests that contain commits without `Signed-off-by:`. Inbound contributions are licensed under the project license (EUPL-1.2).

## Commits and pull requests

- [Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`, `ci:`, with an optional scope, e.g. `feat(rag): ...`.
- One topic per pull request. Fill in the pull-request template checklist.
- Before opening a pull request, update `CHANGELOG.md` (`[Unreleased]`), and update `README.md`, `CLAUDE.md` and `.gitignore` if your change affects them.
- **Doc gate:** a pull request that changes `privacy/`, `llm/`, `rag/` or `prompts/` must also update `docs/governance/risk_register.md`, `docs/ai/system_card.md`, or add an ADR. CI enforces this.
- **Prompt changes:** bump the version in the prompt header and attach an eval run (see [docs/ai/prompt_registry.md](docs/ai/prompt_registry.md)).
- Changes to `privacy/`, `llm/` and `prompts/` need a review from a maintainer listed in `.github/CODEOWNERS`.

## Architecture decisions

Significant decisions are recorded as ADRs in [docs/architecture/adr/](docs/architecture/adr/), using the template there. To change an accepted decision, write a new ADR that supersedes it; don't edit the old one.

## AI-assisted contributions

AI-assisted contributions are welcome. This project is itself developed with Claude Code. Conditions:

- **Disclose it.** Add a `Co-Authored-By:` trailer for the AI tool (for example `Co-Authored-By: Claude <noreply@anthropic.com>`), and mention it in the pull-request description.
- **A human is responsible.** The human who signs off (DCO) has reviewed, understood and tested the change.
- **Specifications are recorded.** For design-relevant sessions, add a curated, redacted session record to `docs/development/sessions/` (see `scripts/export_session.py`). Never commit raw transcripts.

## API stability and deprecation

The public API is what `jura_bot/__init__.py` exports, and Semantic Versioning applies to it. A deprecated feature emits a `DeprecationWarning` for at least one minor release and is removed in the next major release.

## Extending jura_bot

New jurisdictions, recognizers, LLM providers and vector stores are added as plugins through entry points. They don't need a fork (see `examples/`, from phase 1). Use the "New jurisdiction plugin" issue template to propose one.

## Reporting security issues

Do not open a public issue. See [SECURITY.md](SECURITY.md).
