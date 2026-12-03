# 0013 – No external tracing service

## Status

Accepted

## Date

2026-12-02

## Context

LLM tracing services such as LangSmith record prompts, contexts and answers. Even pseudonymized data is personal data, and strict privacy was required for the cloud.

## Decision

No traces are sent to an external tracing service. Observability relies on three sources:
- structured JSON logs **without content fields**;
- the usage and cost ledger;
- an audit log of metadata only (who, when, model, prompt version, document ids).

A self-hosted tracing tool could be considered later, through a new ADR.

## Consequences

- No additional data processor, which keeps the DPIA simpler.
- LLM behaviour is debugged with local evals and fixtures instead of production traces.
- What is monitored is described in `docs/ai/monitoring.md`.

## Alternatives considered

- LangSmith SaaS – an external processor of prompt content.
- Self-hosted tracing – more to operate for now; Open – see ROADMAP.

## Links

- [Initial design](../../design/0001-initial-design.md)
