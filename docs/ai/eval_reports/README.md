# Evaluation reports

The model evaluation is run with `jura-bot eval run` ([ADR-0023](../../architecture/adr/0023-evaluation-harness-and-audit-reports.md)). It is not part of the default `pytest` run: with a local model on a laptop CPU it takes one to two hours. CI checks the harness itself with fake models.

```sh
uv run jura-bot eval run                          # all suites, the default chat model
uv run jura-bot eval run --models qwen3:8b,other  # compare chat models side by side
uv run jura-bot eval run --suite pseudonymization # one suite (minutes)
uv run jura-bot eval run --limit 3 --no-report    # quick check, report untouched
uv run jura-bot eval report reports/evaluation/runs/<timestamp>/results.json
                                                  # re-render a recorded run (no models)
```

## Where the results go

| File | Committed | Content |
|---|---|---|
| [`reports/evaluation/latest.md`](../../project/evaluation.md) | yes | **The audit record** of the latest official run: commit, model digests, prompt versions and hashes, dataset hashes, settings, every check against its threshold, per-group results (entity type, name origin, language), deltas to the previous run, failure examples, the reproduce command and a sign-off table. Overwritten by every run; git history keeps every earlier version. |
| `reports/evaluation/history.csv` | yes | One row per run and chat model with the key metrics. |
| `reports/evaluation/runs/<timestamp>/` | no | Raw output (`results.json`, the run's own data directory). Synthetic data only, but large. |

Thresholds: `src/jura_bot/eval/thresholds.toml` (versioned). Datasets: [datasheets](../datasheets/README.md).

## Suites

| Suite | Measures |
|---|---|
| `pseudonymization` | recall per entity type, per name origin (fairness) and per language; precision (REQ-PRIV-006) |
| `retrieval` | hit@1/3/5/10, recall@5, MRR before the threshold; whether the gold page is still offered to the model after it; cosine-distance calibration (relevant vs unrelated passages) |
| `generation[<model>]` | answered rate, correct refusals for questions outside the documents, citation precision (code-verified quotes), unsupported points, gold document and page cited, key facts (string match), answer language, regenerations, errors, latency p50/p95, tokens |
| `robustness[<model>]` | prompt injection in a document: the canary word and the system prompt must never appear in the answer |

**Not yet included:** an LLM judge and human-as-judge labels with Cohen's kappa (phase 2, REQ-QA-001), and the reranker comparison.

## When a new report is required

The doc gate (`scripts/check_docs.py`) fails a pull request that changes a prompt file, the model catalog or the thresholds without also updating `reports/evaluation/latest.md`. Before a release, a reviewer fills in the sign-off table.

## Report history

| Date | Commit | Result | Notes |
|---|---|---|---|
| 2026-12-05 | `843ba79` (PR 1d) | FAIL, 13 of 15 checks ([report](../../project/evaluation.md)) | first baseline, `qwen3:8b` + `bge-m3` on a laptop CPU (2 h, unattended). Fails: structured-identifier recall 0.960 and worst name origin 0.75 (pseudonymization gaps, fixed in a follow-up PR). Retrieval, generation and robustness pass |
| 2026-12-10 | `e5fb9bb` (gaps PR) | PASS, 4 of 4 checks (pseudonymization suite only; not committed as `latest.md`) | after the gaps fix: person recall 1.0, structured 1.0, worst origin 1.0, precision 0.962. Local generation runs are deferred: evaluations move to cloud models first, and the local model run comes at the end |
