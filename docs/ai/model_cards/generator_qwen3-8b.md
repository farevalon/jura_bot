---
status: draft
---

# Model card: Qwen3 8B (local generator, proposed default)

**Release:** Unreleased (PR 1c) · **Last reviewed:** 2026-12-04 · **Reviewer:** maintainer (pending)

## Identity

| Field | Value |
|---|---|
| Role in jura_bot | generator, local mode (issue extraction and assessment) |
| Model name and version | `qwen3:8b` (8.2 B parameters, Q4_K_M quantization) |
| Pinned reference | Ollama tag `qwen3:8b`, digest `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41` |
| Provider / origin | Alibaba Qwen team, distributed by Ollama |
| License | Apache-2.0 expected; verify for this tag (see [licensing](../../licensing.md)) |
| Upstream model card | <https://ollama.com/library/qwen3> |
| Where it runs | the user's laptop (Ollama on `127.0.0.1`); nothing leaves the machine |

## Intended use in jura_bot

Writes the structured `Assessment` (summary, issues with points and citations, conclusion, open questions, confidence) from numbered, pseudonymized sources, and splits long inquiries into legal issues. Input is `PseudonymizedText` only, checked by the `PseudonymizationGuard` before every call (ADR-0022). Output is verified in code: quotes must occur in the cited source on the cited page (ADR-0007).

## Configuration

Temperature 0, JSON-schema structured output, reasoning ("thinking") off, context 16,384 tokens (`JURA_LLM_NUM_CTX`), timeout 600 s (`JURA_LLM_TIMEOUT_S`). Prompts: `assessment_system.de/en` 1.0.0, `assessment_user` 1.0.0, `issue_extraction` 1.0.0 ([prompt registry](../prompt_registry.md)).

## Evaluation

| Metric | Value | Threshold | Eval report |
|---|---|---|---|
| Smoke test (synthetic judgment + § 823 BGB, German inquiry) | 3 of 3 points cited and verified; both documents cited | — | manual run, 2026-12-04 |
| Citation precision / recall, faithfulness, refusal | pending | set from the baseline | PR 1d |

The first run of the same smoke test, before the output structure was described in the prompt, returned a summary without points (no verifiable citations). jura_bot then shows "insufficient basis" instead of the uncited text.

## Known limitations and risks

- 8 B parameters: weaker legal reasoning than large cloud models; it misread which party was liable in one early run (risk R04, R11).
- Without explicit structure instructions it may omit points and citations; handled by one regeneration and by not showing uncited text (ADR-0022).
- German and English only in this setup; tokens such as `[PERSON_1]` remove context such as gender.

## Data protection

Runs locally; no data leaves the laptop. Inputs are pseudonymized; the model never sees originals.

## Resource requirements

About 5.2 GB on disk (`OLLAMA_MODELS`), 6–8 GB RAM. On the development laptop (CPU only) one assessment took about 7 minutes (prompt about 950 tokens, answer about 580 tokens); a GPU or a smaller model is needed for interactive use. Hardware targets are set in phase 2.

## Change history

| Date | Release | Change | Eval report |
|---|---|---|---|
| 2026-12-04 | Unreleased | First card: proposed local default, smoke test only | pending (PR 1d) |
