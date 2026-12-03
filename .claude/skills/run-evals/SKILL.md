---
name: run-evals
description: Run and interpret jura_bot LLM evaluations (retrieval metrics, LLM-as-judge, human labels, judge-human agreement) and record the result; use when prompts, models or retrieval change, or when asked to evaluate answer quality. Available from phase 2.
---

# Run evaluations

> The eval harness is built in phase 2. Until then this skill describes the target procedure (see `docs/testing/test_strategy.md`).

1. **Prerequisites:** Ollama is running (`uv run jura-bot doctor`) and the eval dataset `eval/datasets/*.jsonl` is synthetic and pseudonymized.
2. **Run:** `uv run pytest -m eval`. This writes `eval/reports/<date>.json`; the file is gitignored and contains raw output.
3. **Retrieval:** check recall@k, MRR and context precision.
4. **Generation:** check faithfulness, answer relevance, citation precision and recall, the "unbelegt" rate, insufficient-context refusals and language match.
5. **Judge:**
   - The judge runs at temperature 0 and must be a different model from the generator, with answer order randomised.
   - Send cases where the judge is unsure or disagrees with the metrics, plus a random 10% sample, to human review on the "Eval review" page.
6. **Calibration:** compute Cohen's κ between judge and human labels. If κ < 0.6, revise `prompts/judge_prompt.txt` (bump its version) and re-run.
7. **Regression:** compare against the previous baseline. A drop beyond the threshold blocks the PR.
8. **Record:**
   - Commit a summary to `docs/ai/eval_reports/<date>.md`: metrics, baseline diff, κ, model ids, prompt versions and cost.
   - Link it from the prompt header's `eval_report` field.
