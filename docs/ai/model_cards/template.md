# Model card: <model name>

**Release:** <jura_bot version> · **Last reviewed:** YYYY-MM-DD · **Reviewer:** <role>

## Identity

| Field | Value |
|---|---|
| Role in Jura Bot | generator (local / cloud) · judge · embeddings · reranker · NER · OCR |
| Model name and version | |
| Pinned reference | Ollama tag + digest / OpenRouter model id / package version |
| Provider / origin | |
| License | (see `docs/licensing.md`) |
| Upstream model card | link |
| Where it runs | local laptop · VM · OpenRouter (with downstream provider) |

## Intended use in Jura Bot

What the model does in the pipeline, what input it receives (only pseudonymized text for LLMs), what output is expected.

## Configuration

Temperature, context length, max tokens, structured output, provider routing (`data_collection: deny`, `zdr: true`), batch size, DPI, etc.

## Evaluation

| Metric | Value | Threshold | Eval report |
|---|---|---|---|
| | | | `docs/ai/eval_reports/<date>.md` |

## Known limitations and risks

Languages, legal domain gaps, known failure modes, bias, context-length limits. Link risk-register ids.

## Data protection

Where data is processed, retention (ZDR?), training on inputs (denied?), sub-processors.

## Resource requirements

RAM / VRAM, disk, typical latency.

## Change history

| Date | Release | Change | Eval report |
|---|---|---|---|
