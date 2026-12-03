# Model card: OpenAI GPT-6 Luna

**Release:** jura_bot 0.1.0 (planned default) · **Last reviewed:** 2026-12-03 · **Reviewer:** lead maintainer

## Identity

| Field | Value |
|---|---|
| Role in jura_bot | Generator in **cloud** mode: issue extraction and the assessment ([ADR-0016](../../architecture/adr/0016-default-llm-and-model-selection.md)) |
| Model name and version | GPT-6 Luna |
| Pinned reference | OpenRouter model id `openai/gpt-6-luna` |
| Provider / origin | OpenAI. On OpenRouter, the zero-data-retention endpoint is run by **Azure**. |
| License | Proprietary, API access only (see `docs/licensing.md`) |
| Upstream model card | TODO: link OpenAI's model documentation |
| Where it runs | OpenRouter → Azure (ZDR) |

## Intended use in jura_bot

The model receives **only pseudonymized text**: the user's inquiry and the retrieved passages, with every personal-data item replaced by a token such as `[PERSON_1]`. It returns a structured `Assessment` (ADR-0007). Its quotes are then verified in code, and re-identification happens afterwards in the user's session.

## Configuration

| Setting | Value |
|---|---|
| Provider routing | `zdr: true`, `data_collection: "deny"`. Only Azure qualifies on 2026-12-03. |
| Structured output | yes: JSON schema output, as listed in OpenRouter's `supported_parameters` |
| Context length | 1,050,000 tokens, according to OpenRouter on 2026-12-03. Prompts over 272k tokens are charged a higher price tier. |
| Temperature / max tokens | TODO (phase 3) |

## Evaluation

| Metric | Value | Threshold | Eval report |
|---|---|---|---|
| Citation precision/recall, faithfulness, unbelegt rate, refusal on insufficient basis | TODO (phase 3) | see [test strategy](../../testing/test_strategy.md) | `docs/ai/eval_reports/<date>.md` |

## Known limitations and risks

- German legal language and German legal methods such as Gutachtenstil have not been evaluated yet (phase 3).
- If Azure's ZDR endpoint is withdrawn, the model disappears from the selection and the fallback model is used (ADR-0016).
- Related risks: R01 (personal data reaching the LLM), R04 (hallucinated citations), R05 (prompt injection) and R10 (provider data retention) in the [risk register](../../governance/risk_register.md).

## Data protection

- **Inputs:** pseudonymized only.
- **Retention and training:** zero data retention is enforced through OpenRouter's provider routing, and data collection is denied.
- **Sub-processors:** OpenRouter and Azure (Microsoft). Record both in the [DPIA](../../governance/dpia.md) before production use.

## Resource requirements

None on the VM; the model runs at the API. Cost per request is recorded in the usage ledger (`usage.cost`). List prices are shown live in developer mode and are not stored here.

## Change history

| Date | Release | Change | Eval report |
|---|---|---|---|
| 2026-12-03 | 0.1.0 (planned) | Chosen as the default cloud generator (ADR-0016) | TODO (phase 3) |
