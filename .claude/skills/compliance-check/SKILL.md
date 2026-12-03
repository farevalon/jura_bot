---
name: compliance-check
description: Before a jura_bot release or a phase-closing PR, verify that the AI Act, GDPR, security and engineering documentation is current and consistent with the code. Called by the release skill.
---

# Compliance check

Check each item and report it as current, stale or missing, with the reason.

1. **Intended purpose** (`docs/ai-act/intended_purpose.md`): does it still match what the app does? Did any feature move toward use by judicial authorities or automated decisions? If so, revisit `risk_classification.md`.
2. **Transparency** (`docs/ai-act/transparency.md`): are the AI notices shown everywhere the document says? Compare against `ui/i18n/` once it exists.
3. **Technical documentation** (`docs/ai-act/technical_documentation.md`): are the models, prompt versions and eval results up to date?
4. **Risk register and DPIA:**
   - Are the new data flows, processors and models covered?
   - Has the review date passed? Both are reviewed at every minor release and whenever a model or provider changes.
5. **Model cards and datasheets:** is there one for every model and dataset in use?
6. **Prompt registry:** do all prompt headers match `docs/ai/prompt_registry.md`, with the version bumped for every changed prompt?
7. **Security:**
   - Are new findings in `pentest_reports/` triaged?
   - Has the ASVS and LLM Top 10 status been updated?
8. **Architecture:** does every significant decision since the last release have an ADR? Does arc42 match the code structure?
9. **Requirements:** does every **must** requirement in `docs/requirements.md` have a linked test (`scripts/trace_matrix.py`)?
10. **Licensing:** does `uv run reuse lint` pass? Are new dependencies and models listed in `docs/licensing.md`, with no AGPL dependency?
11. **Sessions:** is every design-relevant Claude Code session since the last release exported to `docs/development/sessions/` and reviewed?

The banners on legal documents must stay. This skill checks consistency and does not replace legal review.
