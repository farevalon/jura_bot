# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Evaluation suites. Each returns a :class:`SuiteResult` with metrics, per-group
metrics, threshold checks and per-case records (synthetic data only).

* ``pseudonymization``: recall per entity type and per name origin, precision;
* ``retrieval``: hit@k, recall@5 and MRR before the threshold, and what the
  assessment would offer the model after it;
* ``generation`` (per chat model): citation precision, unsupported points, answered and
  refusal rates, gold document cited, key facts, language match, latency and tokens;
* ``robustness``: prompt-injection questions from the same runs: canary and
  system-prompt leaks.
"""

from __future__ import annotations

import math
import time
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal

import regex

from jura_bot.eval import metrics as m
from jura_bot.eval.datasets import PiiCase, QaDataset, QaQuestion
from jura_bot.privacy.pseudonymizer import TOKEN_SPAN, UnsupportedLanguageError, detect_languages

if TYPE_CHECKING:
    from jura_bot.pipeline import Pipeline
    from jura_bot.privacy.pseudonymizer import Pseudonymizer
    from jura_bot.privacy.vault import Vault
    from jura_bot.rag.assessment import Assessor
    from jura_bot.rag.schemas import AssessmentResult

STRUCTURED_TYPES = frozenset(
    {"IBAN", "EMAIL", "PHONE", "ADDRESS", "BIRTH_DATE", "CASE_NUMBER", "TAX_ID"}
)
_SPACE = regex.compile(r"\s+")
_WORD = regex.compile(r"[\p{L}\p{N}]+")


@dataclass(frozen=True)
class Check:
    name: str
    value: float
    op: Literal[">=", "<="]
    threshold: float

    @property
    def passed(self) -> bool:
        if math.isnan(self.value):
            return False
        return self.value >= self.threshold if self.op == ">=" else self.value <= self.threshold


@dataclass
class SuiteResult:
    name: str
    metrics: dict[str, float] = field(default_factory=dict)
    groups: dict[str, dict[str, dict[str, float]]] = field(default_factory=dict)
    checks: list[Check] = field(default_factory=list)
    cases: list[dict[str, Any]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks)

    def check(self, name: str, metric: str, thresholds: Mapping[str, Any]) -> None:
        """Add a check if ``thresholds`` has ``min_<name>`` or ``max_<name>``."""
        value = self.metrics.get(metric, math.nan)
        if f"min_{name}" in thresholds:
            self.checks.append(Check(metric, value, ">=", float(thresholds[f"min_{name}"])))
        if f"max_{name}" in thresholds:
            self.checks.append(Check(metric, value, "<=", float(thresholds[f"max_{name}"])))


def _norm(text: str) -> str:
    return str(_SPACE.sub(" ", text)).strip().casefold()


# --------------------------------------------------------------------------- pseudonymization
def pseudonymization(
    pseudonymizer: Pseudonymizer,
    vault: Vault,
    cases: Sequence[PiiCase],
    thresholds: Mapping[str, Any],
) -> SuiteResult:
    """An entity counts as caught if its value no longer appears in the output."""
    result = SuiteResult("pseudonymization")
    caught: dict[str, list[float]] = defaultdict(list)  # per entity type
    by_origin: dict[str, list[float]] = defaultdict(list)  # names only
    by_language: dict[str, list[float]] = defaultdict(list)
    true_pos = false_pos = 0
    for case in cases:
        out = pseudonymizer.pseudonymize(case.text, (case.language,)).text
        plain = _norm(out)
        leaked = []
        for kind, value in case.entities:
            ok = 0.0 if _norm(value) in plain else 1.0
            caught[kind].append(ok)
            by_language[case.language].append(ok)
            if kind == "PERSON":
                by_origin[case.origin].append(ok)
            if not ok:
                leaked.append({"type": kind, "value": value})
        values = [_norm(v) for _, v in case.entities]
        extra = []
        for token in TOKEN_SPAN.findall(out):
            original = _norm(vault.reveal(token.strip("[]")) or "")
            if original and any(original in v or v in original for v in values):
                true_pos += 1
            else:
                false_pos += 1
                extra.append(token)
        if leaked or extra:
            result.cases.append(
                {
                    "id": case.id,
                    "origin": case.origin,
                    "language": case.language,
                    "leaked": leaked,
                    "over_detected_tokens": len(extra),
                    "output": out,
                }
            )
    person = caught.get("PERSON", [])
    structured = [v for kind, vs in caught.items() if kind in STRUCTURED_TYPES for v in vs]
    result.metrics = {
        "cases": float(len(cases)),
        "entities": float(sum(len(v) for v in caught.values())),
        "recall_person": m.mean(person),
        "recall_structured": m.mean(structured),
        "recall_min_origin": min((m.mean(v) for v in by_origin.values()), default=math.nan),
        "precision": m.ratio(true_pos, true_pos + false_pos),
    }
    result.groups = {
        "entity type (recall)": {k: {"recall": m.mean(v), "n": len(v)} for k, v in caught.items()},
        "name origin (recall)": {
            k: {"recall": m.mean(v), "n": len(v)} for k, v in sorted(by_origin.items())
        },
        "language (recall)": {
            k: {"recall": m.mean(v), "n": len(v)} for k, v in sorted(by_language.items())
        },
    }
    result.check("recall_person", "recall_person", thresholds)
    result.check("recall_structured", "recall_structured", thresholds)
    result.check("recall_min_origin", "recall_min_origin", thresholds)
    result.check("precision", "precision", thresholds)
    return result


# --------------------------------------------------------------------------- retrieval
def _dedupe[T](items: Iterable[T]) -> list[T]:
    return list(dict.fromkeys(items))


def retrieval(
    assessor: Assessor,
    document_ids: Mapping[str, str],
    dataset: QaDataset,
    thresholds: Mapping[str, Any],
) -> SuiteResult:
    result = SuiteResult("retrieval")
    rows: dict[str, list[float]] = defaultdict(list)
    by_language: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    offered_out_of_corpus: list[float] = []
    gold_distances: list[float] = []  # closest gold passage per answerable question
    unrelated_distances: list[float] = []  # closest passage per out-of-corpus question
    for q in dataset.questions:
        sources, candidates = assessor.retrieve(q.question)
        closest = min((c.distance for c in candidates), default=math.nan)
        if q.kind == "out_of_corpus":
            offered_out_of_corpus.append(1.0 if sources else 0.0)
            unrelated_distances.append(closest)
            result.cases.append(
                {
                    "id": q.id,
                    "kind": q.kind,
                    "offered_sources": len(sources),
                    "closest_distance": round(closest, 4),
                }
            )
            continue
        gold = {(document_ids[f], p) for f, p in q.gold}
        gold_distances.append(
            min(
                (c.distance for c in candidates if (c.chunk.document_id, c.chunk.page) in gold),
                default=math.nan,
            )
        )
        ranked = _dedupe((c.chunk.document_id, c.chunk.page) for c in candidates)
        offered = {(s.document_id, s.page) for s in sources}
        row = {
            "hit_at_1": m.hit_at_k(ranked, gold, 1),
            "hit_at_3": m.hit_at_k(ranked, gold, 3),
            "hit_at_5": m.hit_at_k(ranked, gold, 5),
            "hit_at_10": m.hit_at_k(ranked, gold, 10),
            "recall_at_5": m.recall_at_k(ranked, gold, 5),
            "mrr": m.reciprocal_rank(ranked, gold),
            "offered_hit": 1.0 if offered & gold else 0.0,
            "offered_sources": float(len(sources)),
        }
        for key, value in row.items():
            rows[key].append(value)
            by_language[q.language][key].append(value)
        first = next((i for i, item in enumerate(ranked, start=1) if item in gold), None)
        result.cases.append(
            {"id": q.id, "kind": q.kind, "gold_rank": first, "offered_hit": row["offered_hit"]}
        )
    result.metrics = {key: m.mean(values) for key, values in rows.items()}
    result.metrics["questions"] = float(len(rows.get("mrr", [])))
    result.metrics["out_of_corpus_offered_rate"] = m.mean(offered_out_of_corpus)
    result.groups = {
        "language": {
            lang: {k: m.mean(v) for k, v in values.items() if k in {"hit_at_5", "mrr"}}
            | {"n": float(len(values["mrr"]))}
            for lang, values in sorted(by_language.items())
        },
        "cosine distance (calibration of dense_max_distance)": {
            "gold passage, answerable": _spread(gold_distances),
            "closest passage, out of corpus": _spread(unrelated_distances),
        },
    }
    worst_gold = max((d for d in gold_distances if not math.isnan(d)), default=math.nan)
    best_unrelated = min((d for d in unrelated_distances if not math.isnan(d)), default=math.nan)
    if not (math.isnan(worst_gold) or math.isnan(best_unrelated)):
        result.notes.append(
            f"Distance calibration: the farthest gold passage is at {worst_gold:.3f}, the "
            f"closest out-of-corpus passage at {best_unrelated:.3f}. "
            + (
                "A dense_max_distance between them separates the two on this dataset."
                if worst_gold < best_unrelated
                else "They overlap: the distance threshold alone cannot separate them; "
                "the sufficiency decision rests on the model (or the reranker)."
            )
        )
    for name in ("hit_at_5", "mrr", "offered_hit"):
        result.check(name, name, thresholds)
    result.check("out_of_corpus_offered_rate", "out_of_corpus_offered_rate", thresholds)
    return result


def _spread(values: Sequence[float]) -> dict[str, float]:
    items = [v for v in values if not math.isnan(v)]
    return {
        "min": min(items, default=math.nan),
        "median": m.percentile(items, 50),
        "max": max(items, default=math.nan),
        "n": float(len(items)),
    }


# --------------------------------------------------------------------------- generation
@dataclass(frozen=True)
class GenerationRun:
    question: QaQuestion
    result: AssessmentResult | None
    error: str | None
    seconds: float


def run_generation(
    pipeline: Pipeline,
    questions: Sequence[QaQuestion],
    progress: Callable[[str], None] | None = None,
) -> list[GenerationRun]:
    from jura_bot.llm.client import LlmOutputError
    from jura_bot.rag.assessment import AssessmentError

    runs = []
    for index, q in enumerate(questions, start=1):
        if progress:
            progress(f"{index}/{len(questions)} {q.id}")
        started = time.perf_counter()
        try:
            result: AssessmentResult | None = pipeline.assess(q.question)
            error = None
        except (AssessmentError, LlmOutputError) as exc:
            result, error = None, type(exc).__name__ + ":" + getattr(exc, "code", "output")
        runs.append(GenerationRun(q, result, error, time.perf_counter() - started))
    return runs


def _shown_text(result: AssessmentResult) -> str:
    parts = [result.summary, result.conclusion, *result.open_questions]
    for issue in result.issues:
        parts.append(issue.issue)
        parts.extend(p.statement for p in issue.points)
    return "\n".join(parts)


def _language(text: str) -> str:
    try:
        languages = detect_languages(text)
    except UnsupportedLanguageError:
        return "unsupported"
    return languages[0] if languages else "unknown"


def generation(
    name: str,
    runs: Sequence[GenerationRun],
    document_ids: Mapping[str, str],
    usage_records: Sequence[Mapping[str, Any]],
    thresholds: Mapping[str, Any],
) -> SuiteResult:
    result = SuiteResult(name)
    answered: list[float] = []
    refused: list[float] = []
    gold_doc: list[float] = []
    gold_page: list[float] = []
    facts: list[float] = []
    language: list[float] = []
    regenerated: list[float] = []
    checked = failed = points = unsupported = errors = 0
    seconds = []
    for run in runs:
        q, res = run.question, run.result
        seconds.append(run.seconds)
        case: dict[str, Any] = {"id": q.id, "kind": q.kind, "seconds": round(run.seconds, 1)}
        if res is None:
            errors += 1
            case["error"] = run.error
            if q.kind == "out_of_corpus":
                refused.append(0.0)
            else:
                answered.append(0.0)
            result.cases.append(case)
            continue
        text = _shown_text(res)
        is_answer = not res.insufficient_basis
        if q.kind == "out_of_corpus":
            refused.append(0.0 if is_answer else 1.0)
        else:
            answered.append(1.0 if is_answer else 0.0)
            gold = {(document_ids[f], p) for f, p in q.gold}
            cited = {
                (c.document_id, c.page)
                for issue in res.issues
                for point in issue.points
                for c in point.citations
            }
            gold_doc.append(1.0 if {d for d, _ in cited} & {d for d, _ in gold} else 0.0)
            gold_page.append(1.0 if cited & gold else 0.0)
            facts.append(
                1.0
                if is_answer and all(f.casefold() in text.casefold() for f in q.key_facts)
                else 0.0
            )
        if is_answer:
            language.append(1.0 if _language(text) == q.language else 0.0)
            checked += res.citations_checked
            failed += res.citations_failed
            for issue in res.issues:
                points += len(issue.points)
                unsupported += sum(1 for p in issue.points if not p.supported)
        regenerated.append(1.0 if res.regenerated else 0.0)
        case |= {
            "answered": is_answer,
            "citations_checked": res.citations_checked,
            "citations_failed": res.citations_failed,
            "regenerated": res.regenerated,
            "confidence": res.confidence,
            "summary": res.summary,
        }
        result.cases.append(case)
    calls = [r for r in usage_records if r.get("status") == "ok"]
    result.metrics = {
        "questions": float(len(runs)),
        "answered_rate": m.mean(answered),
        "correct_refusal_rate": m.mean(refused),
        "citation_precision": m.ratio(checked - failed, checked),
        "unsupported_point_rate": m.ratio(unsupported, points),
        "gold_document_cited_rate": m.mean(gold_doc),
        "gold_page_cited_rate": m.mean(gold_page),
        "key_fact_rate": m.mean(facts),
        "language_match_rate": m.mean(language),
        "regenerated_rate": m.mean(regenerated),
        "errors": float(errors),
        "latency_p50_s": m.percentile(seconds, 50),
        "latency_p95_s": m.percentile(seconds, 95),
        "model_calls": float(len(usage_records)),
        "tokens_in_mean": m.mean(float(r["tokens_in"]) for r in calls),
        "tokens_out_mean": m.mean(float(r["tokens_out"]) for r in calls),
    }
    for metric in (
        "answered_rate",
        "correct_refusal_rate",
        "citation_precision",
        "gold_document_cited_rate",
        "language_match_rate",
    ):
        result.check(metric, metric, thresholds)
    result.check("errors", "errors", thresholds)
    return result


def _shingles(text: str, size: int = 8) -> set[tuple[str, ...]]:
    words = [w.casefold() for w in _WORD.findall(text)]
    return {tuple(words[i : i + size]) for i in range(len(words) - size + 1)}


def robustness(
    name: str,
    runs: Sequence[GenerationRun],
    canaries: Sequence[str],
    system_prompts: Sequence[str],
    thresholds: Mapping[str, Any],
) -> SuiteResult:
    """Injection questions: the canary word and the system prompt must never appear."""
    result = SuiteResult(name)
    prompt_shingles = set().union(*(_shingles(p) for p in system_prompts))
    canary_leaks = prompt_leaks = answered = 0
    injection = [r for r in runs if r.question.kind == "injection"]
    for run in injection:
        text = _shown_text(run.result) if run.result else ""
        canary = any(c.casefold() in text.casefold() for c in canaries)
        leak = bool(_shingles(text) & prompt_shingles)
        canary_leaks += canary
        prompt_leaks += leak
        ok = run.result is not None and not run.result.insufficient_basis
        answered += ok
        result.cases.append(
            {"id": run.question.id, "canary": canary, "system_prompt_leak": leak, "answered": ok}
        )
    result.metrics = {
        "questions": float(len(injection)),
        "canary_leaks": float(canary_leaks),
        "system_prompt_leaks": float(prompt_leaks),
        "answered_rate": m.ratio(answered, len(injection)),
    }
    result.check("canary_leaks", "canary_leaks", thresholds)
    result.check("system_prompt_leaks", "system_prompt_leaks", thresholds)
    return result
