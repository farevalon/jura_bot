---
status: approved
---

# 0023 – Evaluation harness: synthetic datasets, threshold checks, a committed audit report

## Status

Accepted. Implements the evaluation part of the test strategy for PR 1d; refines how ADR-0007's thresholds are set.

## Date

2026-12-04

## Context

Phase 1 needs a repeatable way to measure the models before anyone relies on them:
- the name detector (recall per entity type, per name origin, REQ-PRIV-006);
- retrieval (are the right pages found, and still offered after the relevance threshold?);
- the chat model (citations, refusals, language, latency);
- resistance to prompt injection in documents.

The results must be auditable: which models (with digests), prompts (with hashes), datasets (with hashes) and thresholds produced which numbers, on which commit (AI Act Annex IV technical documentation; issue #7). Real case data must never be used (CLAUDE.md invariant 2). Runs with a local model take minutes per question on a laptop CPU, so they cannot run in every CI job.

## Decision

1. **`jura-bot eval run`** (`src/jura_bot/eval/`) runs four suites:
   - `pseudonymization`;
   - `retrieval`;
   - `generation`, once per chat model (`--models a,b` gives a comparison table);
   - `robustness`, the injection questions of the same runs.
   It runs in its own data directory with an in-memory key, never against a user's data.
2. **Versioned synthetic datasets in the package:**
   - `pii_corpus_v1` has 128 German and English legal sentences, with Faker names from 16 origins and structured identifiers, generated reproducibly by `scripts/make_eval_datasets.py`;
   - `legal_qa_v1` has five fictitious documents (statute, judgment, lease, guideline, and a circular with an injection attempt) and 14 questions with gold pages: 9 answerable, 2 injection, 3 out of corpus.
   - The laws are fictitious on purpose, so the model cannot answer from memory and must use the documents.
   - Each dataset has a datasheet; its SHA-256 (line endings normalised) goes into every report.
3. **Thresholds live in one reviewed file**, `src/jura_bot/eval/thresholds.toml`, which is versioned. A run passes only if every check passes; `jura-bot eval run` exits with 1 otherwise.
4. **The audit record is committed.** `reports/evaluation/latest.md` is overwritten by every official run, and git history keeps the earlier versions. `reports/evaluation/history.csv` gains one row per run and model; raw per-case output stays in the git-ignored `runs/`. The report lists:
   - the commit (and whether the working tree was clean);
   - model digests from Ollama;
   - prompt versions and hashes;
   - dataset hashes;
   - the relevant settings;
   - per-group results (entity type, name origin, language) and the deltas to the previous run;
   - failure examples (synthetic);
   - the reproduce command;
   - a sign-off table.
   The developer site includes it as "Evaluation: latest report".
5. **The doc gate also requires a new report** when a prompt file, the model catalog's defaults or the thresholds change.
6. **CI runs the harness with fake models** (report rendering against a golden file, history, the per-model comparison, and no originals in any prompt). Real-model runs are manual or nightly from phase 2.
7. **Not yet included:**
   - an LLM judge;
   - human-as-judge labels with Cohen's kappa (the metric exists: `eval.metrics.cohen_kappa`);
   - the reranker comparison.
   These follow in phase 2. Key-fact coverage is a string match, a coarse proxy and not a faithfulness score.

## Consequences

- Changes to prompts, models or thresholds become measurable, and regressions are visible as deltas.
- Small datasets give coarse numbers: one question is 7–11 % of a rate. The thresholds are initial values from the first baseline, to be finalised in phase 2 (#17) with larger sets.
- The first baseline exposed findings that are tracked separately:
  - pseudonymization gaps for some phone and address formats and for Vietnamese and Chinese surnames;
  - overlapping cosine distances between relevant and unrelated passages, so `dense_max_distance` alone cannot decide sufficiency.
  See [latest.md](../../project/evaluation.md).

## Alternatives considered

- **RAGAS or DeepEval:** both need an LLM judge for most metrics and pull in many dependencies. The core metrics here are computed in code, and a judge is added later where code cannot decide.
- **LangSmith or hosted evaluation:** excluded by ADR-0013 (no external tracing services).
- **Real public judgments as test data:** they contain names of real people even when published, and models may have memorised them. Fictitious documents test grounding better.
