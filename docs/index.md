# jura_bot

jura_bot answers legal questions from **your own documents** and returns a structured assessment with verified citations. **Pseudonymization is mandatory:** no original personal data ever reaches an AI model.

> **Not legal advice.** jura_bot is a research aid. Always check its output against the cited original sources. Read the full [disclaimer](project/disclaimer.md).

<div class="grid cards" markdown>

-   **Use jura_bot**

    ---

    How to install it, ask questions, read citations and manage your documents.

    [User guide](user_guide/index.md)

-   **Trust and compliance**

    ---

    For data-protection officers, deployers and auditors: EU AI Act, data protection and risks, models, prompts and evaluation.

    [EU AI Act](ai-act/intended_purpose.md) · [Data protection](governance/dpia.md) · [Models and evaluation](ai/system_card.md)

-   **Develop and extend**

    ---

    Architecture, decisions, security internals, testing, setup and the API, versioned per release.

    [Developer documentation](architecture/arc42.md)

</div>

## Where to find what

| You want to… | Read |
|---|---|
| Use jura_bot | [User guide](user_guide/index.md) · [Installation](user_guide/installation.md) · [Privacy](user_guide/privacy.md) |
| Check EU AI Act compliance | [Intended purpose](ai-act/intended_purpose.md) · [Risk classification](ai-act/risk_classification.md) · [Transparency](ai-act/transparency.md) · [AI literacy](ai-act/ai_literacy.md) · [Technical documentation](ai-act/technical_documentation.md) |
| Check data protection and risks | [DPIA](governance/dpia.md) · [Risk register](governance/risk_register.md) · [Incident log](governance/incident_log.md) |
| Understand models, prompts and evaluation | [System card](ai/system_card.md) · [Model cards](ai/model_cards/README.md) · [Datasheets](ai/datasheets/README.md) · [Prompt registry](ai/prompt_registry.md) · [Eval reports](ai/eval_reports/README.md) · [Monitoring](ai/monitoring.md) |
| Report a security issue | [Security policy](project/security.md) |
| Understand what the system must do and why | [Requirements](requirements.md) · [Initial design (frozen record)](design/0001-initial-design.md) · [ADRs](architecture/adr/README.md) |
| Understand the architecture | [arc42](architecture/arc42.md) · [C4 diagrams](architecture/c4/context.md) · [Data model](architecture/data_model.md) · [CI/CD](architecture/cicd.md) · [API reference](reference/api.md) |
| Review security internals | [Threat model](security/threat_model.md) · [Key management](security/key_management.md) · [ASVS checklist](security/asvs_checklist.md) · [OWASP LLM Top 10](security/llm_top10.md) |
| Contribute | [Developer setup](development/setup.md) · [Contributing](project/contributing.md) · [Test strategy](testing/test_strategy.md) · [Changelog](project/changelog.md) · [Session records](development/sessions/2026-12-02-initial-design.md) |
| Check licences | [Licensing](licensing.md) |

## Two sites, one source

| Site | For | Content |
|---|---|---|
| **Public site** (GitHub Pages) | users, deployers, data-protection officers, auditors | user guide, EU AI Act, data protection and risks, models and evaluation; always the current version |
| **Developer documentation** (Read the Docs) | contributors and reviewers | **everything**, including the public pages, kept for **every release** for audit |

Both are built from the same files ([ADR-0018](architecture/adr/0018-separate-public-and-developer-docs.md)). On the public site, links to developer pages lead to the developer documentation.

## How documentation is maintained

- **Docs as code:** documents are versioned and reviewed in the same pull requests as the code.
- **The design record is frozen.** Changes go into new ADRs and updates to arc42.
- **A CI doc gate** requires updating the risk register, the system card or an ADR whenever privacy, LLM, RAG or prompt code changes.
- **The user guide stays non-technical:** a test fails if it names models, providers or libraries.
- **Each specification session** with an AI assistant is exported as a curated, redacted record. Its prompts become numbered [requirements](requirements.md).

Every page shows when it last changed. A **status** badge marks pages that are still a *draft* or have been *approved*, and each page ends with a feedback widget that opens a GitHub issue. Nothing is tracked.
