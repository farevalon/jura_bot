# 0014 – OpenRouter with zero data retention for the cloud LLM

## Status

Accepted

## Date

2026-12-02

## Context

The cloud VM is not expected to host a capable LLM. Institutions want a choice of models and control over costs, and privacy must stay strict.

## Decision

- In cloud mode the LLM is **OpenRouter**, called through `ChatOpenAI(base_url=...)` (the `[cloud]` extra) with the provider settings `{data_collection: "deny", zdr: true}`.
- Every call goes through the `PseudonymizationGuard`, so only tokens are sent.
- A data processing agreement with OpenRouter is part of the DPIA.
- Keys:
  - a separate key per environment (dev, staging, prod, eval), each with a spending limit;
  - rotated every 90 days;
  - stored as Docker secrets.
- Costs come from OpenRouter's `usage.cost` and go into the usage ledger.
- Locally, Ollama serves the LLM.

## Consequences

- A choice of models without hosting GPUs, and costs visible per user and request.
- jura_bot depends on OpenRouter and its upstream providers honouring ZDR; this residual risk is in the risk register.
- The default cloud model and model selection are decided in [ADR-0016](0016-default-llm-and-model-selection.md).

## Alternatives considered

- A direct contract with a single LLM vendor – less flexible.
- A self-hosted LLM on the VM – GPU cost and more to operate.

## Links

- [Initial design](../../design/0001-initial-design.md)
- [ADR-0003](0003-mandatory-pseudonymization-in-all-modes.md)
