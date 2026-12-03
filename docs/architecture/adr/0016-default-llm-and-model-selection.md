# 0016 – Default LLM (GPT-6 Luna) and model selection in developer mode

## Status

Accepted. Refines [ADR-0014](0014-openrouter-with-zdr-for-cloud-llm.md), which left the default cloud model open.

## Date

2026-12-03

## Context

ADR-0014 settled on OpenRouter with zero data retention (ZDR) but did not choose a model. The maintainer decided on OpenAI's GPT-6 Luna as the default. Developers and evaluators also need to compare other models, including open-weight ones, without editing configuration files. Two constraints apply:
- strict cloud privacy: only models that can run with ZDR may be offered;
- the assessment needs structured output (the `Assessment` schema, ADR-0007), so only models that support it may be offered.

The OpenRouter list checked on 2026-12-03 showed:
- **`openai/gpt-6-luna`** supports structured outputs and has a 1M-token context.
- On OpenRouter, its **ZDR endpoints are provided only by Azure**. With `zdr: true`, OpenRouter therefore routes every call to Azure.
- Many open-weight models also have ZDR endpoints with structured-output support: Mistral, Qwen, DeepSeek, Gemma, GLM, Kimi and others.

## Decision

1. **The default cloud LLM is `openai/gpt-6-luna`** (OpenRouter, `zdr: true`, `data_collection: "deny"`). It is used for issue extraction and for generating the assessment. The judge model for LLM-as-judge evaluation must differ from the generator (test strategy) and stays local Ollama by default.
2. **Developer mode** is a toggle on the Settings page.
   - **Cloud:** visible only to admins.
   - **Local:** visible to the single local user.
   - When it is on, a **model dropdown** appears. Normal users always get the configured default.
3. **What the dropdown offers:**
   - **Cloud:** entries from the curated catalog `src/jura_bot/llm/model_catalog.toml`. The list is filtered at runtime against OpenRouter's live `/api/v1/models` and `/api/v1/endpoints/zdr`, so it shows **only models that currently have a ZDR endpoint and support structured outputs**.
     - Entries are grouped as *Proprietary* and *Open-weight*. They show the live price and context length, and nothing about prices is stored in the repository.
     - Admins can also enter any OpenRouter model id. It passes the same ZDR and structured-output checks before it can be used.
   - **Local:** the models installed in Ollama (`ollama list`). They are open-weight by nature, and the `local_suggested` entries in the catalog are offered as pull suggestions.
4. **Traceability:** the model chosen is stored with every answer, in the usage ledger and in the audit log, alongside the prompt version (ADR-0015). Eval reports name the model.
5. **Nothing changes for privacy.** Whatever the model, only pseudonymized text reaches it (ADR-0003/0004), and every call goes through the `PseudonymizationGuard`.

## Consequences

- **Default model and testing:** the default is a low-cost, long-context model. Developers can compare open-weight alternatives (for example Mistral, whose ZDR endpoint is run by Mistral itself, an EU provider) without code changes.
- **Dependency on Azure:** the default depends on Azure being OpenRouter's ZDR provider for Luna. If that endpoint goes away, the ZDR filter removes the model and the app falls back to the next catalog entry marked `fallback = true`.
- **Live price list:** the dropdown needs OpenRouter's public endpoints at runtime. The lookup is cached, and if it fails only the default is offered.
- **New documentation:** each model actually used gets a model card (`docs/ai/model_cards/`). A change to the default model needs a new eval run (test strategy) and is a minor-version change.

## Alternatives considered

- **A free-text model id with no filter:** rejected. It would allow models without ZDR or structured output.
- **Hard-coding a model list with prices:** rejected. It goes stale, and prices change.
- **Letting every user choose the model:** rejected for normal users. It makes answers harder to compare and audit.

## Links

- [Initial design](../../design/0001-initial-design.md)
- [ADR-0014](0014-openrouter-with-zdr-for-cloud-llm.md), [ADR-0007](0007-hybrid-retrieval-and-code-verified-citations.md), [ADR-0015](0015-versioned-runtime-prompts.md)
- Requirements REQ-FUN-010, REQ-FUN-011 in [requirements](../../requirements.md)
