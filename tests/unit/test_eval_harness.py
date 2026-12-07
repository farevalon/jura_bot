# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""The evaluation harness end to end with fake models, and the report format.

Real-model runs are ``jura-bot eval run`` (minutes to hours); here the harness itself
is checked: datasets, suites, report rendering (golden file) and the history file.
"""

from __future__ import annotations

import csv
import json
import os
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

import pytest
from conftest import FakeChatModel, FakeEmbedder

from jura_bot.config import Settings
from jura_bot.eval.datasets import load_pii, load_qa
from jura_bot.eval.report import Run, render, rewrite_report
from jura_bot.eval.suites import Check, SuiteResult

pytestmark = [pytest.mark.unit, pytest.mark.req("REQ-QA-001"), pytest.mark.req("REQ-PRIV-006")]

GOLDEN = Path(__file__).parent / "data" / "eval_report_golden.md"


def test_datasets_load_and_are_synthetic_and_consistent() -> None:
    cases, digest = load_pii()
    assert len(cases) == 128 and len(digest) == 64
    assert {c.origin for c in cases} >= {"de_DE", "tr_TR", "ru_RU", "zh_CN", "ar", "fa"}
    assert all(c.entities and c.text for c in cases)
    qa = load_qa()
    files = {d.file for d in qa.documents}
    for q in qa.questions:
        for file, page in q.gold:
            assert file in files
            doc = next(d for d in qa.documents if d.file == file)
            assert 1 <= page <= len(doc.pages)
        assert (q.kind == "out_of_corpus") == (not q.gold)
    assert {q.kind for q in qa.questions} == {"answerable", "injection", "out_of_corpus"}
    assert all("ktiv" in d.pages[0] or "ictitious" in d.pages[0] for d in qa.documents)


def test_pseudonymization_suite_counts_leaks_and_precision(make_pseudonymizer) -> None:  # type: ignore[no-untyped-def]
    from jura_bot.eval.suites import pseudonymization

    pseudonymizer = make_pseudonymizer()
    cases, _ = load_pii()
    result = pseudonymization(
        pseudonymizer, pseudonymizer._vault, cases[:4], {"min_recall_person": 0.5}
    )
    assert result.metrics["cases"] == 4
    assert 0.0 <= result.metrics["recall_person"] <= 1.0
    assert result.metrics["precision"] > 0.5  # tokens resolve to annotated entities
    assert [c.name for c in result.checks] == ["recall_person"]


def test_eval_run_with_fake_models(nlp_models: None, tmp_path: Path) -> None:
    from jura_bot.eval.runner import run

    fakes: dict[str, FakeChatModel] = {}

    def factory(model_id: str) -> FakeChatModel:
        fakes[model_id] = FakeChatModel()
        fakes[model_id].model_id = model_id
        return fakes[model_id]

    settings = Settings(data_dir=tmp_path / "unused", chunk_size=400, chunk_overlap=40)
    out = tmp_path / "reports"
    when = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)
    kwargs = {
        "out_dir": out,
        "suites": ("retrieval", "generation"),
        "models": ["fake:a", "fake:b"],
        "limit": 3,  # three questions keep the test fast; the full set runs in eval
        "embedder": FakeEmbedder(),
        "llm_factory": factory,
    }
    first = run(settings, now=when, **kwargs)  # type: ignore[arg-type]
    names = [s.name for s in first.suites]
    assert names == [
        "retrieval",
        "generation[fake:a]",
        "robustness[fake:a]",
        "generation[fake:b]",
        "robustness[fake:b]",
    ]
    generation = first.suite("generation[fake:a]")
    assert generation is not None and generation.metrics["questions"] == 3
    # every prompt was pseudonymized: the synthetic names of the judgment never appear
    prompts = " ".join(text for fake in fakes.values() for call in fake.calls for text in call[1:])
    assert prompts and "Wiegand" not in prompts and "Oltmanns" not in prompts

    report = (out / "latest.md").read_text(encoding="utf-8")
    assert "## 4. Model comparison" in report and "`fake:b`" in report
    assert load_qa().sha256[:12] in report
    assert (out / "runs" / "20261204T120000Z" / "results.json").is_file()

    run(settings, now=when.replace(hour=13), **kwargs)  # type: ignore[arg-type]
    with (out / "history.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert [r["chat_model"] for r in rows] == ["fake:a", "fake:b", "fake:a", "fake:b"]
    assert "±0" in (out / "latest.md").read_text(encoding="utf-8")  # deltas to run 1


def _sample_run() -> Run:
    suite = SuiteResult(
        "generation[model:x]",
        metrics={"answered_rate": 0.75, "citation_precision": 0.9, "errors": 0.0},
        groups={"language": {"de": {"answered_rate": 1.0, "n": 2.0}}},
        checks=[Check("answered_rate", 0.75, ">=", 0.7), Check("errors", 0.0, "<=", 0.0)],
        cases=[{"id": "q2", "kind": "answerable", "answered": False}],
        notes=["A note."],
    )
    return Run(
        date="2026-12-04T12:00:00+00:00",
        commit="0123456789abcdef",
        dirty=False,
        version="0.1.0",
        operator="ci",
        hardware="Linux, x86_64, 4 logical CPUs",
        command="uv run jura-bot eval run --suite all",
        models={"model:x": "sha256:abcdef0123456789"},
        embedding_model="embed:y",
        prompts={"assessment_user": ("1.0.0", "f" * 64)},
        datasets={"legal_qa_v1": "e" * 64},
        thresholds_version="1.0.0",
        settings={"rrf_k": 60, "dense_max_distance": 0.65},
        suites=[suite],
        embedding_digest="sha256:9876543210fedcba",
    )


def test_report_matches_golden_file() -> None:
    history = [{"chat_model": "model:x", "gen_answered_rate": "0.5000"}]
    text = render(_sample_run(), history)
    if os.environ.get("UPDATE_GOLDEN") == "1":
        GOLDEN.parent.mkdir(exist_ok=True)
        GOLDEN.write_text(text, encoding="utf-8", newline="\n")
    assert text == GOLDEN.read_text(encoding="utf-8")
    # one model: no comparison section, and the numbering has no gap
    assert "## 4. Results per suite" in text and "## 6. Sign-off" in text


def test_report_can_be_rebuilt_from_results_json(tmp_path: Path) -> None:
    sample = _sample_run()
    data = json.loads(json.dumps(asdict(sample), default=str))  # as runner.run writes it
    assert render(Run.from_dict(data)) == render(sample)

    # results.json of runs before 2026-12-05 kept the digest inside embedding_model
    legacy = data | {"embedding_model": "embed:y (`9876543210fe`)", "embedding_digest": ""}
    rebuilt = Run.from_dict(legacy)
    assert (rebuilt.embedding_model, rebuilt.embedding_digest) == ("embed:y", "9876543210fe")

    out = tmp_path / "reports"
    out.mkdir()
    rewrite_report(out, rebuilt)
    rewrite_report(out, rebuilt)  # re-rendering replaces the run's row, never duplicates it
    with (out / "history.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert [r["embedding_model"] for r in rows] == ["embed:y@9876543210fe"]
    assert "| embedding model | `embed:y` | `9876543210fe` |" in (out / "latest.md").read_text(
        encoding="utf-8"
    )
