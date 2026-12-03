# Datasheets

One datasheet per dataset, following *Datasheets for Datasets* (Gebru et al.) in [template.md](template.md). All datasets are **synthetic**; real case files and real personal data are never committed (enforced by a gitleaks custom rule and review).

| Dataset | Used by | Location | Datasheet | Status |
|---|---|---|---|---|
| Eval golden set (question, reference answer, gold sources; JSONL, versioned) | `tests/eval/` | TODO (phase 2) | TODO | planned |
| Pseudonymization golden corpus (synthetic DE/EN judgments, contracts, letters with annotated personal data) | `tests/privacy/` | TODO (phase 2) | TODO | planned |
| Test fixtures (text PDF, scanned PDF, TXT; statute excerpt, judgment, contract) | all suites | `tests/` fixtures | TODO | planned |
| Human labels (expert ratings on the rubric) | eval calibration | `eval/human_labels.jsonl` | TODO | planned |

File name: `<dataset-slug>.md`.
