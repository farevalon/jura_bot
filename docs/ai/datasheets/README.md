# Datasheets

One datasheet per dataset, following *Datasheets for Datasets* (Gebru et al.) in [template.md](template.md). All datasets are **synthetic**; real case files and real personal data are never committed (enforced by a gitleaks custom rule and review).

| Dataset | Used by | Location | Datasheet | Status |
|---|---|---|---|---|
| Pseudonymization corpus: German and English legal sentences with names from 16 origins and structured identifiers | `jura-bot eval run` (pseudonymization) | `src/jura_bot/eval/datasets/pii_corpus_v1.jsonl` | [pii_corpus_v1](pii_corpus_v1.md) | v1 (PR 1d) |
| Legal QA corpus: fictitious statute, judgment, lease, guideline, injection circular; 14 questions with gold pages | `jura-bot eval run` (retrieval, generation, robustness) | `src/jura_bot/eval/datasets/legal_qa_v1/` | [legal_qa_v1](legal_qa_v1.md) | v1 (PR 1d) |
| Test fixtures (text PDF, TXT; generated at test time) | unit, privacy and security tests | `tests/conftest.py` (`make_pdf`, Faker) | – (generated) | in use |
| Human labels (expert ratings on the rubric) | judge calibration | planned | TODO | phase 2 |

File name: `<dataset-slug>.md`.
