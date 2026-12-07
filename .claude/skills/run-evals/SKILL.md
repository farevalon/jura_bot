---
name: run-evals
description: Run and interpret jura_bot model evaluations (jura-bot eval run - pseudonymization recall per name origin, retrieval hit@k/MRR, generation citations and refusals, prompt-injection robustness) and record the audit report; use when prompts, models, retrieval settings, thresholds or the name detection change, or when asked to compare models or evaluate answer quality.
---

# Run evaluations

Background: ADR-0023, `docs/ai/eval_reports/README.md`, datasheets in `docs/ai/datasheets/`.

1. **Prerequisites:**
   - Ollama is running with the chat and embedding models (`uv run jura-bot doctor`).
   - The datasets in `src/jura_bot/eval/datasets/` are synthetic; never add real case data.
2. **Quick check first** (the report is not touched):
   `uv run jura-bot eval run --limit 3 --no-report`
3. **Official run**, in the background because it takes 1–2 h on a laptop CPU with a local model:
   `JURA_LOG_LEVEL=WARNING uv run jura-bot eval run --suite all [--models a,b] --operator "<who>"`
   - Commit the code first, so the report names a clean commit (the report says so if it doesn't).
   - Use `--suite pseudonymization` alone after a change to `privacy/` or `plugins/de_law` (minutes).
   - Background jobs in Claude Code can be stopped by a memory clean-up. For a full run, the user can schedule it overnight (Windows Task Scheduler running `uv run jura-bot eval run …` and writing a log under `.tmp/`). Never restart a stopped run without the user's OK.
   - If only the rendering of the report changed, re-render instead of re-running: `uv run jura-bot eval report reports/evaluation/runs/<timestamp>/results.json`.
4. **Read `reports/evaluation/latest.md`:**
   - **Checks:** every FAIL needs either a fix or a documented decision. Never loosen a threshold just to pass.
   - **Pseudonymization:**
     - recall per entity type and **per name origin**: the worst origin matters (fairness, REQ-PRIV-006);
     - the failure examples show which value was missed.
   - **Retrieval:**
     - hit@5 and MRR before the threshold, and `offered_hit` after it;
     - the distance calibration table, i.e. whether relevant and unrelated passages overlap.
   - **Generation:**
     - citation precision, unsupported points and correct refusals;
     - gold document cited, latency p50/p95.
   - **Robustness:** canary or system-prompt leaks must be 0.
   - **Δ previous run:** look for regressions.
5. **Record:**
   - Commit `latest.md` and `history.csv` with the change.
   - The doc gate requires a new report when `prompts/`, `model_catalog.toml` or `thresholds.toml` change.
   - Update the model card's evaluation section, the system card or the risk register if a finding changes a risk.
   - Open an issue for each finding that is not fixed in the same PR.
6. **Sign-off:** before a release, a reviewer fills in the sign-off table of `latest.md`.

Not yet available (phase 2): an LLM judge, human labels with Cohen's kappa (`eval.metrics.cohen_kappa` exists), and the reranker comparison.
