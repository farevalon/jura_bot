# Eval reports

Per-release summaries of the LLM evaluation (`tests/eval/`, run on demand or nightly, not in the default `pytest` run). The raw run output is written to `eval/reports/<date>.json` (not committed); the summary for a release is committed here.

**File name:** `YYYY-MM-DD.md` (the date of the run). Each report names the release it belongs to; the CHANGELOG and the prompt headers (`eval_report:`) link to it.

## Contents of a report

1. **Setup:** release and commit, generator model id(s), judge model id, embedding/reranker models, prompt ids and versions (with SHA-256), dataset name and version (see [../datasheets/](../datasheets/README.md)), mode (local / cloud).
2. **Retrieval:** recall@k, MRR, context precision.
3. **Generation:** faithfulness/groundedness, answer relevance, citation correctness, citation precision and recall against gold sources, issue coverage, "unbelegt" rate, refusal when the context is insufficient, DE/EN language match.
4. **Prompt-injection suite:** pass/fail per case category.
5. **Judge calibration:** number of cases reviewed by experts (judge unsure or disagreeing with metrics, plus a random 10 % sample), Cohen's kappa between judge and humans. If κ < 0.6, the judge prompt must be revised.
6. **Baseline diff:** each metric vs the previous baseline; regressions beyond the threshold are flagged.
7. **Cost and runtime:** tokens, cost, duration.
8. **Decision:** accepted as new baseline yes/no, by whom.

## Reports

| Date | Release | Baseline? | Summary |
|---|---|---|---|
| TODO (phase 2) | | | First baseline |
