---
status: approved
---

# 0022 – Assessment pipeline: segment-wise guard, re-pseudonymized reuse, no uncited answers

## Status

Accepted. Implements ADR-0004 and ADR-0007 for PR 1c.

## Date

2026-12-04

## Context

PR 1c builds `Pipeline.assess`: inquiry → issues → retrieval → structured answer → citation check → re-identification. Building it showed:

- **The guard had false positives.** The guard re-scanned the *assembled* prompt. Language detection then chose the English model for an English template around a German inquiry, and the English model reported "Haftet" as a person and "Sturz" as a location (the effect ADR-0019 describes). Short parts such as a document title ("Klage") ran both models with the same result. Every assessment was blocked.
- **Stored text and model output are not typed.** Passages come back from the vector store as `str`; issue titles come back from the model. Both are reused in later prompts.
- **A small local model sometimes answers without citations** (`qwen3:8b`: a summary, no points), which cannot be verified.
- **Latency on a laptop CPU is high:** one assessment with `qwen3:8b` took about 7 minutes; a separate model call for issue extraction added about 2 minutes for a one-sentence question.

## Decision

1. **Segment-wise guard.** A composed `PseudonymizedText` keeps its pseudonymized parts (`segments()`), and each part records the NER languages that pseudonymized it (`languages`). The guard re-scans every part with those languages, and searches the **whole** prompt for originals from the user's vault and always-list. Templates (literal strings in code, or reviewed prompt files) are not NER-scanned.
2. **Re-pseudonymize before reuse.** Retrieved passages (with their document's languages), document titles and issue titles from the model pass through the pseudonymizer again before they enter a prompt. This is idempotent for tokens, and it also catches a chunk that skipped pseudonymization (tested with a planted raw chunk).
3. **Sufficiency before generation.** If no passage passes the relevance threshold, the result is notice N4 ("insufficient basis") and the model is not called.
4. **No uncited answers.** An answer whose points are all unsupported, or that has no points, triggers one regeneration with feedback; if it stays unsupported, the user sees notice N4 instead of the model's text. Individual unsupported points are shown flagged "unbelegt" (N5).
5. **Issue extraction only for long inquiries** (`JURA_ISSUE_EXTRACTION_MIN_CHARS`, default 300 characters); a short question is one issue. Norm references from the inquiry are added to every search query.
6. **Notices come from `src/jura_bot/i18n/{de,en}.toml`**, generated from `docs/ai-act/transparency.md`; a test keeps both identical.
7. **Model access:** Ollama with JSON-schema structured output, temperature 0, reasoning off; every call through `GuardedChatModel`, recorded in the usage ledger (`usage.db`) with prompt id, version and SHA-256. The OpenRouter provider follows in phase 3.

## Consequences

- Positive: no false blocks from mixed-language prompts, while every pseudonymized part is still re-checked with the same models; known originals are found anywhere in the prompt.
- Positive: what the user sees is either backed by verified quotes or clearly marked.
- Negative: the guard trusts the prompt templates. A name written into a template would only be caught if it is a known original. Templates are reviewed package data (ADR-0015), so this is accepted.
- Negative: re-pseudonymizing passages costs time (NER over up to 12 passages per issue).
- Negative: on a laptop CPU, local assessments take minutes; model choice and hardware targets are part of the evaluation (PR 1d).

## Alternatives considered

- **Guard on the assembled prompt with both languages:** more false positives (the English model on German legal text).
- **Turn off NER in the guard and only check known originals:** misses entities the vault does not know yet.
- **A trusted constructor for stored chunks:** a second way to create `PseudonymizedText` from raw text; rejected in favour of re-pseudonymization.

## Links

- [ADR-0004](0004-pseudonymize-before-embedding-and-llm.md), [ADR-0007](0007-hybrid-retrieval-and-code-verified-citations.md), [ADR-0015](0015-versioned-runtime-prompts.md), [ADR-0019](0019-multinational-name-detection.md)
- `src/jura_bot/rag/`, `src/jura_bot/llm/`, `src/jura_bot/privacy/types.py`
- Tests: `tests/unit/test_assessment.py`, `tests/unit/test_rag.py`, `tests/privacy/test_assessment_privacy.py`
