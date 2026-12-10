# Architecture Decision Records

ADRs use the [MADR](https://adr.github.io/madr/) format ([template](template.md)). The original reasoning behind them is in [`docs/design/0001-initial-design.md`](../../design/0001-initial-design.md). A new ADR supersedes an old one; accepted ADRs are never rewritten.

| ADR | Title | Status | Date |
|---|---|---|---|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | Accepted | 2026-12-02 |
| [0002](0002-python-3-12.md) | Python 3.12 | Accepted | 2026-12-02 |
| [0003](0003-mandatory-pseudonymization-in-all-modes.md) | Mandatory pseudonymization in all modes | Accepted | 2026-12-02 |
| [0004](0004-pseudonymize-before-embedding-and-llm.md) | Pseudonymize before embedding and before the LLM | Accepted | 2026-12-02 |
| [0005](0005-ollama-embeddings-on-vm.md) | Ollama embeddings on the VM, same model in both modes | Accepted | 2026-12-02 |
| [0006](0006-chroma-collection-per-user.md) | One Chroma collection per user | Accepted | 2026-12-02 |
| [0007](0007-hybrid-retrieval-and-code-verified-citations.md) | Hybrid retrieval and code-verified citations | Accepted | 2026-12-02 |
| [0008](0008-app-managed-auth-argon2id.md) | App-managed authentication with argon2id | Accepted | 2026-12-02 |
| [0009](0009-envelope-encryption-for-vault.md) | Envelope encryption for the vault | Accepted | 2026-12-02 |
| [0010](0010-caddy-reverse-proxy-tls.md) | Caddy as the reverse proxy for TLS | Accepted | 2026-12-02 |
| [0011](0011-eupl-1-2-and-dco.md) | License under EUPL-1.2 and use the DCO | Accepted | 2026-12-02 |
| [0012](0012-pypi-package-with-extras.md) | Publish to PyPI as a package with extras | Accepted | 2026-12-02 |
| [0013](0013-no-external-tracing.md) | No external tracing service | Accepted | 2026-12-02 |
| [0014](0014-openrouter-with-zdr-for-cloud-llm.md) | OpenRouter with zero data retention for the cloud LLM | Accepted | 2026-12-02 |
| [0015](0015-versioned-runtime-prompts.md) | Versioned runtime prompts | Accepted | 2026-12-02 |
| [0016](0016-default-llm-and-model-selection.md) | Default LLM (GPT-6 Luna) and model selection in developer mode | Accepted | 2026-12-03 |
| [0017](0017-documentation-site.md) | Publish versioned documentation with MkDocs Material, GitHub Pages and mike | Superseded in part by 0018 | 2026-12-03 |
| [0018](0018-separate-public-and-developer-docs.md) | Separate the public site (GitHub Pages) from the developer documentation (Read the Docs) | Superseded by 0027 | 2026-12-03 |
| [0019](0019-multinational-name-detection.md) | Detect names of any origin with a layered detector, measured per origin | Accepted | 2026-12-03 |
| [0020](0020-read-the-docs-theme-for-developer-docs.md) | Use the Read the Docs theme and structure for the developer documentation | Accepted; two-theme part superseded by 0027 | 2026-12-03 |
| [0021](0021-document-level-pseudonymization-at-ingestion.md) | Pseudonymize whole documents at ingestion and re-index from pseudonymized chunks | Accepted | 2026-12-04 |
| [0022](0022-assessment-pipeline-and-segment-wise-guard.md) | Assessment pipeline: segment-wise guard, re-pseudonymized reuse, no uncited answers | Accepted | 2026-12-04 |
| [0023](0023-evaluation-harness-and-audit-reports.md) | Evaluation harness: synthetic datasets, threshold checks, a committed audit report | Accepted | 2026-12-04 |
| [0024](0024-local-mode-stays-on-the-machine.md) | Local mode stays on the machine: no network access beyond loopback at runtime | Accepted | 2026-12-08 |
| [0027](0027-one-documentation-site-on-github-pages.md) | One documentation site on GitHub Pages in the Read the Docs style; a short user guide in the README | Accepted | 2026-12-10 |

To add an ADR, copy `template.md` to the next free number, add a row here and link it from [arc42 chapter 9](../arc42.md#9-architecture-decisions).
