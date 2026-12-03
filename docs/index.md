# jura_bot documentation

jura_bot answers legal questions from **your own documents** and returns a structured assessment with verified citations. **Pseudonymization is mandatory:** no original personal data ever reaches a language model.

> **Not legal advice.** jura_bot is a research aid. Always check its output against the cited original sources.

## Where to find what

| You want to… | Read |
|---|---|
| Use jura_bot | [User guide](user_guide/index.md) · [Installation](user_guide/installation.md) |
| Set up a development environment | [Developer setup](development/setup.md) · [Contributing](project/contributing.md) |
| Understand what the system must do | [Requirements](requirements.md) |
| Understand why it is built this way | [Initial design (frozen record)](design/0001-initial-design.md) · [ADRs](architecture/adr/README.md) |
| Understand the architecture | [arc42](architecture/arc42.md) · [C4 diagrams](architecture/c4/context.md) · [Data model](architecture/data_model.md) · [CI/CD](architecture/cicd.md) |
| Check EU AI Act compliance | [Intended purpose](ai-act/intended_purpose.md) · [Risk classification](ai-act/risk_classification.md) · [Transparency](ai-act/transparency.md) · [AI literacy](ai-act/ai_literacy.md) · [Technical documentation](ai-act/technical_documentation.md) |
| Check data protection and risks | [DPIA](governance/dpia.md) · [Risk register](governance/risk_register.md) · [Incident log](governance/incident_log.md) |
| Review security | [Threat model](security/threat_model.md) · [Key management](security/key_management.md) · [ASVS checklist](security/asvs_checklist.md) · [OWASP LLM Top 10](security/llm_top10.md) |
| Understand models, prompts and evaluation | [System card](ai/system_card.md) · [Prompt registry](ai/prompt_registry.md) · [Model cards](ai/model_cards/README.md) · [Datasheets](ai/datasheets/README.md) · [Eval reports](ai/eval_reports/README.md) · [Monitoring](ai/monitoring.md) |
| Understand the tests | [Test strategy](testing/test_strategy.md) |
| See the specification sessions | [Session records](development/sessions/2026-12-02-initial-design.md) |
| Check licences | [Licensing](licensing.md) |

The [changelog](project/changelog.md), [contributing guide](project/contributing.md) and [security policy](project/security.md) are included from the repository root. The [README](https://github.com/farevalon/jura_bot#readme) and [ROADMAP](https://github.com/farevalon/jura_bot/blob/main/ROADMAP.md) are on GitHub.

Every page shows when it last changed. A **status** badge marks pages that are still a *draft* or have been *approved*, and each page ends with a feedback widget that opens a GitHub issue. Nothing is tracked.

## How documentation is maintained

- **Docs as code:** documents are versioned and reviewed in the same pull requests as the code.
- **The design record is frozen.** Changes go into new ADRs and updates to arc42.
- **A CI doc gate** requires updating the risk register, the system card or an ADR whenever privacy, LLM, RAG or prompt code changes.
- **Each specification session** with an AI assistant is exported as a curated, redacted record (`scripts/export_session.py`). Its prompts become numbered [requirements](requirements.md).
