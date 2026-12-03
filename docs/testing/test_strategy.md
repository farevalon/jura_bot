# Test strategy

## Markers and suites

| Marker | Directory | Runs | What it proves |
|---|---|---|---|
| `unit` | `tests/unit/` | Every commit, CI | Components behave as specified with Ollama and OpenRouter faked (dependency injection): loaders, chunking, citation verification, version replacement, BM25 finds exact norm references, sufficiency refusal, config validation |
| `privacy` | `tests/privacy/` | Every commit, CI; **must pass with zero leaks** before every commit touching ingestion, the LLM or logging | Pseudonymization works and nothing leaks: recall per entity type on the golden corpus; property-based tests; LLM spy; scans of Chroma, SQLite (except the encrypted vault) and logs; guard rejects raw `str` and PII payloads; consistency and reversibility; user B's vault cannot re-identify A's tokens; OCR path |
| `security` | `tests/security/` | Every commit, CI | Prompt-injection suite (OWASP LLM Top 10); authN/authZ (IDOR, admin pages, lockout, session timeout, password hashing); upload attacks (oversized, wrong magic bytes, PDF bombs, path traversal, malformed PDFs); secrets (`test_secrets.py`: no secrets in logs/reprs/errors, KEK rotation, crypto-shredding, missing or world-readable secret files) |
| `eval` | `tests/eval/` | On demand or nightly, **not** in the default run; needs Ollama | Answer quality: retrieval, generation and citation metrics, LLM-as-judge, judge–human agreement, baseline comparison |
| `slow` | any | CI, may be skipped locally | Long-running tests (OCR, large fixtures, hypothesis with many examples) |

Default local run: `uv run pytest -m "not eval"`. Single test example: `uv run pytest tests/privacy/test_pseudonymizer.py::test_iban_recall -q`.

## Thresholds

| Area | Metric | Threshold |
|---|---|---|
| Pseudonymization recall, structured types (IBAN, e-mail, phone, Aktenzeichen) | recall per entity type | **≥ 0.99** |
| Pseudonymization recall, names, organisations, addresses | recall per entity type | **≥ 0.95** |
| Pseudonymization precision | per entity type | reported, no gate |
| Leak tests (LLM spy, store/log scans) | seeded values found | **0** |
| Coverage on `src/jura_bot/privacy/` | line coverage | **≥ 85 %** |
| Judge calibration | Cohen's kappa judge vs human | **≥ 0.6**, else revise the judge prompt |
| Quote verification (runtime rule, tested in `unit`) | normalised fuzzy match | ≥ 0.9 and page must match |
| Eval regression vs baseline | per metric | TODO (phase 2): set after the first baseline |

## Eval method (summary)

- Dataset: versioned JSONL golden set (question, reference answer, gold sources), curated by legal experts on pseudonymized fixtures ([../ai/datasheets/](../ai/datasheets/README.md)).
- Retrieval: recall@k, MRR, context precision. Generation: faithfulness/groundedness, answer relevance, citation correctness, citation precision and recall, issue coverage, "unbelegt" rate, refusal when the context is insufficient, DE/EN language match.
- LLM-as-judge: `prompts/judge_prompt.txt`, rubric 1–5 per criterion plus rationale, JSON output; judge differs from the generator; answer order randomised in pairwise comparisons; temperature 0; only pseudonymized data; local Ollama by default.
- Human-as-judge: the admin-only "Eval review" page; labels in `eval/human_labels.jsonl`. Experts review all cases where the judge is unsure or disagrees with the metrics, plus a random 10 % sample.
- Reporting: `eval/reports/<date>.json`, summarised in [../ai/eval_reports/](../ai/eval_reports/README.md) with model, prompt version and cost.

## Release-blocking gates

A release (and the PR for it) is blocked if any of the following fails:

1. `privacy` suite: all tests pass, recall thresholds met, zero leaks.
2. `security` suite passes.
3. `unit` suite passes; ≥ 85 % coverage on `privacy/`.
4. Lint and types: ruff (incl. `S` rules), ruff-format, mypy (strict on `privacy/` and `llm/`).
5. Static and supply-chain checks: bandit, pip-audit, gitleaks, trivy image scan; `reuse lint`.
6. Doc gate (`scripts/check_docs.py`): a change to `privacy/`, `llm/`, `rag/` or `prompts/` comes with a change to the risk register, the system card or a new ADR.
7. Requirement traceability: every requirement in `docs/requirements.md` has at least one test (`scripts/trace_matrix.py`).
8. Prompt changes: version bumped, eval run attached (including the prompt-injection suite), no regression beyond the threshold.
9. Before go-live (phase 5) additionally: security headers and TLS checks, ZAP baseline, manual pentest with no open High/Critical findings ([../security/pentest_reports/](../security/pentest_reports/README.md)).

## Requirement traceability

Requirements are numbered in `docs/requirements.md` (for example `REQ-PRIV-001: pseudonymization mandatory in both modes`). Tests reference them with a marker:

```python
import pytest


@pytest.mark.privacy
@pytest.mark.req("REQ-PRIV-001")
def test_guard_rejects_raw_str() -> None: ...
```

`scripts/trace_matrix.py` collects the `req` markers and generates the matrix requirement → session → ADR → module → tests. CI fails if a requirement has no test. The `req` marker must be registered in the pytest configuration.

| Requirement | Tests |
|---|---|
| TODO (phase 0/1): generated by `scripts/trace_matrix.py` | |

## Test data

Synthetic only (Faker `de_DE` / `en_US`). No real case files or personal data, in tests or examples; enforced by a gitleaks custom rule and review.
