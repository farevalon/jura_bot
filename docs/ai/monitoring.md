# Monitoring

What is measured in production. **Metadata only:** no document content, no prompts, no answers, no personal data. No external tracing service (LangSmith is avoided unless self-hosted).

## Sources

- **Usage ledger** (`llm/usage.py`): per request and user — tokens in/out, cost (OpenRouter `usage.cost`), model id, latency.
- **Audit log:** who, when, model id, prompt id/version/SHA-256, document ids and versions.
- **Structured JSON logs** with a filter that drops content fields and redacts key patterns.
- **Guard and pipeline counters:** guard blocks, citation failures, "unbelegt" flags, refusals.
- **Health:** Docker healthchecks (app `/_stcore/health`, Ollama); uptime-monitoring hook.

## Metrics and thresholds

Threshold values are TODO until the first eval baseline (phase 2) and the first weeks of operation give a reference.

| Metric | Why | Threshold / alert | Action |
|---|---|---|---|
| Guard blocks (PII detected in an outgoing payload) | Pseudonymizer missed something | Any block → review | Incident log (`guard-block`); add the case to the golden corpus |
| Citation failure rate (dropped citations / all) | Hallucination drift | TODO | Check the model/prompt; run eval |
| "Unbelegt" rate | Grounding quality | TODO | Same |
| Refusal rate ("insufficient basis") | Too high: thresholds or corpus; too low: possible over-answering | TODO | Review retrieval threshold |
| Regeneration rate | Citation quality | TODO | Same |
| Injection indicators (TODO phase 4: decide whether runtime detection is implemented) | Attacks | Any → review | Incident log (`injection`) |
| Latency p50 / p95 per model | Usability | TODO | Capacity, model choice |
| Cost per user / day; budget limit hits | Cost control, LLM10 | Per-user budget; spending limit per key | Admin review |
| Provider errors / timeouts | Availability | TODO | Incident log (`outage`) |
| Failed logins, lockouts | Attacks | TODO | fail2ban, review |
| Embedding-model mismatch | Index consistency | Any → queries blocked | Re-index |
| Model or provider change | Reproducibility | Any | Review model cards, risk register, DPIA; run eval |

## Review cadence

| What | When | Who |
|---|---|---|
| Dashboard of the metrics above (Usage page / admin) | TODO (weekly suggested by the institution) | Operator |
| Incident log | Each entry; summary at every minor release | Operator, privacy maintainer |
| Eval re-run | Nightly or on demand; always on a model, provider or prompt change | AI/eval maintainer |
| Risk register, DPIA, model cards | Every minor release and on a model/provider change | Maintainers |
