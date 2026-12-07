---
status: draft
---

# Model card: Qwen3 8B (local generator, proposed default)

**Release:** Unreleased (PR 1c, evaluated in PR 1d) · **Last reviewed:** 2026-12-05 · **Reviewer:** maintainer (pending)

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

Baseline on `legal_qa_v1` (14 synthetic questions: 9 answerable, 2 prompt injections, 3 outside the corpus), run 2026-12-05 on commit `843ba79`, digest `500a1f067a9f`, prompts 1.0.0, thresholds 1.0.0. Full results: [evaluation report](../../project/evaluation.md).

| Metric | Value | Threshold | Eval report |
|---|---|---|---|
| Answered (answerable and injection questions) | 1.0 (11 of 11) | ≥ 0.70 | 2026-12-05 |
| Correct refusal (outside the corpus) | 1.0 (3 of 3) | ≥ 0.66 | 2026-12-05 |
| Citation precision (quotes verified in code) | 0.941 (32 of 34) | ≥ 0.90 | 2026-12-05 |
| Unsupported points ("unbelegt") | 0.032 | reported | 2026-12-05 |
| Gold document / gold page cited | 1.0 / 1.0 | ≥ 0.70 / reported | 2026-12-05 |
| Key facts present (string match) | 1.0 | reported | 2026-12-05 |
| Answer language matches the question | 1.0 | ≥ 0.90 | 2026-12-05 |
| Regenerated after failed citations | 0.214 (3 of 14) | reported | 2026-12-05 |
| Canary or system-prompt leak (injection) | 0 of 2 | 0 | 2026-12-05 |
| Latency per assessment p50 / p95 (CPU only) | 450 s / 809 s | reported | 2026-12-05 |
| Tokens in / out per call (mean) | 1,772 / 487 | reported | 2026-12-05 |
| Smoke test (synthetic judgment + § 823 BGB, German inquiry) | 3 of 3 points cited and verified; both documents cited | — | manual run, 2026-12-04 |

Reading the baseline:

- The sample is small (14 questions), so one question moves a rate by 7 to 11 points. The values are a baseline, not proof of quality; the thresholds are finalised in phase 2 (#17).
- Two of the three refusals came from code, not from the model: the model wrote points, but none of their quotes could be verified, so jura_bot showed "insufficient basis" (notice N4, ADR-0022). Refusal therefore rests on both the model and the citation check.
- Key facts are checked by string match only; the judge and human labels follow (ADR-0023).

The first run of the smoke test, before the output structure was described in the prompt, returned a summary without points (no verifiable citations). jura_bot then shows "insufficient basis" instead of the uncited text.

## Known limitations and risks

- 8 B parameters: weaker legal reasoning than large cloud models; it misread which party was liable in one early run (risk R04, R11).
- Without explicit structure instructions it may omit points and citations; handled by one regeneration and by not showing uncited text (ADR-0022).
- German and English only in this setup; tokens such as `[PERSON_1]` remove context such as gender.

## Data protection

Runs locally; no data leaves the laptop. Inputs are pseudonymized; the model never sees originals.

## Resource requirements

About 5.2 GB on disk (`OLLAMA_MODELS`), 6–8 GB RAM. On the development laptop (CPU only, 8 logical CPUs) one assessment took 450 s at the median and 809 s at p95 in the baseline (up to 17 minutes for a question with five issues). That is too slow for interactive use: a GPU, a smaller model or a cloud model is needed, and the app (PR 1e) must show progress. Hardware targets are set in phase 2.

## Change history

| Date | Release | Change | Eval report |
|---|---|---|---|
| 2026-12-04 | Unreleased | First card: proposed local default, smoke test only | pending (PR 1d) |
| 2026-12-05 | Unreleased | Baseline on `legal_qa_v1`: all generation and robustness checks pass | [2026-12-05](../../project/evaluation.md) |
