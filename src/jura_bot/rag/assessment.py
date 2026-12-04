# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""The assessment (arc42 §6, ADR-0007):

1. pseudonymize the inquiry with the user's vault;
2. split it into legal issues (model), norms from the inquiry added to every query;
3. per issue: hybrid retrieval, optional reranking, relevance threshold;
4. sufficiency check: no relevant passage -> "insufficient basis", no generation;
5. structured assessment from the numbered sources (model, behind the guard);
6. citations verified in code; one regeneration if too many fail;
7. re-identification for the owning user, after the model.

Everything that reaches a model is ``PseudonymizedText``: stored passages and model
output pass through the pseudonymizer again before they are reused.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from jura_bot.i18n import t
from jura_bot.interfaces import ChatModel
from jura_bot.llm.client import LlmOutputError
from jura_bot.llm.usage import Usage, UsageLedger
from jura_bot.log import get_logger
from jura_bot.privacy.pseudonymizer import UnsupportedLanguageError, detect_languages
from jura_bot.privacy.types import PseudonymizedText
from jura_bot.rag.citations import verify
from jura_bot.rag.norms import norm_references
from jura_bot.rag.prompts import Prompt, load_prompt
from jura_bot.rag.retrieval import Candidate, CrossEncoderReranker, Retriever
from jura_bot.rag.schemas import (
    Assessment,
    AssessmentResult,
    ConsultedDocument,
    IssueList,
    Source,
    VerifiedCitation,
    VerifiedIssue,
    VerifiedPoint,
)

if TYPE_CHECKING:
    from jura_bot.pipeline import Pipeline

log = get_logger(__name__)
Language = Literal["de", "en"]


class AssessmentError(RuntimeError):
    """The assessment could not be produced. ``code`` says why; no content."""

    def __init__(self, code: str) -> None:
        super().__init__(f"assessment failed: {code}")
        self.code = code


@dataclass(frozen=True)
class _Passage:
    candidate: Candidate
    text: PseudonymizedText
    score: float


class Assessor:
    def __init__(
        self,
        pipeline: Pipeline,
        llm: ChatModel,
        *,
        usage: UsageLedger,
        reranker: CrossEncoderReranker | None = None,
    ) -> None:
        self._p = pipeline
        self._s = pipeline.settings
        self._llm = llm
        self._usage = usage
        self._reranker = reranker
        self._retriever = Retriever(
            pipeline.store,
            pipeline.bm25,
            candidates=self._s.retrieval_candidates,
            rrf_k=self._s.rrf_k,
        )

    # ------------------------------------------------------------------ public
    def assess(self, inquiry: str, *, language: Language | None = None) -> AssessmentResult:
        started = time.perf_counter()
        if not inquiry.strip():
            raise AssessmentError("empty_inquiry")
        try:
            languages = detect_languages(inquiry)
        except UnsupportedLanguageError as exc:
            raise AssessmentError("unsupported_language") from exc
        lang: Language = language or _answer_language(languages, self._s.ui_language)
        query = self._p.pseudonymizer.pseudonymize(inquiry, languages)

        issues = self._issues(query, languages)
        pairs = self._sources(issues, languages)
        sources = [source for source, _ in pairs]
        passages = {source.number: text for source, text in pairs}
        system_prompt = load_prompt(f"assessment_system.{lang}")
        user_prompt = load_prompt("assessment_user")
        versions = {p.id: p.version for p in (system_prompt, user_prompt)}

        if not sources:
            return self._finish(
                _insufficient(lang, self._llm.model_id, versions), started, "insufficient_basis"
            )

        system = system_prompt.render()
        issues_text = PseudonymizedText.join(
            "\n",
            [PseudonymizedText.compose("- {title}", title=t) for t, _ in issues],
        )
        titles = self._titles(sources, languages)
        sources_text = _sources_block(sources, titles, passages)
        feedback = PseudonymizedText.compose("")
        best = None
        for attempt in (1, 2):
            user = user_prompt.render(
                inquiry=query, issues=issues_text, sources=sources_text, feedback=feedback
            )
            answer = self._call(Assessment, system, user, "assessment", system_prompt)
            verified, checked, failed = verify(
                answer, sources, min_score=self._s.citation_min_score
            )
            has_points = any(i.points for i in answer.issues)
            if answer.insufficient_basis:
                ratio = 0.0
            elif not has_points:  # claims without any citation cannot be verified
                ratio = 1.0
            else:
                ratio = failed / checked if checked else 1.0
            if best is None or ratio < best[3]:
                best = (answer, verified, (checked, failed), ratio, attempt)
            if answer.insufficient_basis or ratio <= self._s.citation_retry_ratio:
                break
            feedback = PseudonymizedText.compose(
                "NOTE: Your previous answer had points without valid citations: quotes that "
                "are not found word for word in the cited source, a wrong page, or no points "
                "at all. Give every statement as a point in issues, and copy every quote "
                "exactly from the numbered source with that source's page."
            )
        if best is None:  # pragma: no cover - the loop runs at least once
            raise AssessmentError("no_answer")
        answer, verified, (checked, failed), _, attempt = best
        result = self._result(
            answer, verified, sources, titles, checked, failed, attempt > 1, lang, versions
        )
        status = "insufficient_basis" if result.insufficient_basis else "answered"
        return self._finish(result, started, status)

    def retrieve(self, inquiry: str) -> tuple[list[Source], list[Candidate]]:
        """Retrieval only, without any model call (evaluation, ``jura-bot eval``).

        Returns the sources the assessment would offer to the model for a one-issue
        inquiry (after fusion, optional reranking and the relevance threshold), and the
        fused candidates before the threshold. Texts stay pseudonymized.
        """
        languages = detect_languages(inquiry)
        query = self._p.pseudonymizer.pseudonymize(inquiry, languages)
        pairs = self._sources([(self._default_issue(languages), query)], languages)
        return [source for source, _ in pairs], self._retriever.candidates(query)

    # ------------------------------------------------------------------ steps
    def _issues(
        self, query: PseudonymizedText, languages: tuple[str, ...]
    ) -> list[tuple[PseudonymizedText, PseudonymizedText]]:
        """(title, search query) per issue; model output is pseudonymized again."""
        norms = " ".join(norm_references(query.text))
        if len(query.text) < self._s.issue_extraction_min_chars:  # one question, one issue
            return [(self._default_issue(languages), query)]
        prompt = load_prompt("issue_extraction")
        try:
            listed = self._call(
                IssueList,
                prompt.render(inquiry=query),
                PseudonymizedText.compose("Return the legal issues."),
                "issue_extraction",
                prompt,
            )
            raw = [(i.title, f"{i.query} {norms}".strip()) for i in listed.issues]
        except LlmOutputError:
            raw = []
        pseudo = self._p.pseudonymizer.pseudonymize
        issues = [
            (pseudo(title, languages), pseudo(text, languages))
            for title, text in raw[: self._s.max_issues]
            if text.strip()
        ]
        return issues or [(self._default_issue(languages), query)]

    def _default_issue(self, languages: tuple[str, ...]) -> PseudonymizedText:
        lang = _answer_language(languages, self._s.ui_language)
        return self._p.pseudonymizer.pseudonymize(t("assessment.default_issue", lang), (lang,))

    def _sources(
        self,
        issues: list[tuple[PseudonymizedText, PseudonymizedText]],
        languages: tuple[str, ...],
    ) -> list[tuple[Source, PseudonymizedText]]:
        best: dict[str, _Passage] = {}
        for _, issue_query in issues:
            for passage in self._relevant(issue_query, languages):
                key = passage.candidate.chunk.chunk_id
                if key not in best or passage.score > best[key].score:
                    best[key] = passage
        ranked = sorted(best.values(), key=lambda p: -p.score)[: self._s.max_passages]
        return [
            (
                Source(
                    number=i,
                    chunk_id=p.candidate.chunk.chunk_id,
                    document_id=p.candidate.chunk.document_id,
                    title="",
                    page=p.candidate.chunk.page,
                    text=p.text.text,
                    score=round(p.score, 4),
                ),
                p.text,
            )
            for i, p in enumerate(ranked, start=1)
        ]

    def _relevant(self, query: PseudonymizedText, languages: tuple[str, ...]) -> list[_Passage]:
        per_issue = self._s.retrieval_per_issue
        pool = self._retriever.candidates(query)[: per_issue * 2]
        texts = [
            self._p.pseudonymizer.pseudonymize(c.chunk.text, self._doc_languages(c, languages))
            for c in pool
        ]
        if self._reranker is not None:
            scores = self._reranker.scores(query, texts)
            passages = [
                _Passage(c, t, s)
                for c, t, s in zip(pool, texts, scores, strict=True)
                if s >= self._s.rerank_min_score
            ]
            passages.sort(key=lambda p: -p.score)
        else:
            passages = [
                _Passage(c, t, 1.0 - c.distance)
                for c, t in zip(pool, texts, strict=True)
                if c.distance <= self._s.dense_max_distance
            ]
        return passages[:per_issue]

    def _doc_languages(self, candidate: Candidate, fallback: tuple[str, ...]) -> tuple[str, ...]:
        record = self._p.meta.get(candidate.chunk.document_id)
        return tuple(record.languages.split("+")) if record else fallback

    def _titles(
        self, sources: list[Source], languages: tuple[str, ...]
    ) -> dict[str, PseudonymizedText]:
        titles: dict[str, PseudonymizedText] = {}
        for source in sources:
            if source.document_id not in titles:
                record = self._p.meta.get(source.document_id)
                stored = record.title if record else "?"
                doc_languages = tuple(record.languages.split("+")) if record else languages
                titles[source.document_id] = self._p.pseudonymizer.pseudonymize(
                    stored, doc_languages
                )
        return titles

    def _call[T: (IssueList, Assessment)](
        self,
        schema: type[T],
        system: PseudonymizedText,
        user: PseudonymizedText,
        purpose: str,
        prompt: Prompt,
    ) -> T:
        status = "ok"
        usage = Usage(self._llm.model_id)
        try:
            parsed, usage = self._llm.structured(schema, system, user)
            return parsed  # type: ignore[no-any-return]
        except LlmOutputError:
            status = "invalid_output"
            raise
        finally:
            self._usage.record(
                self._p.user_id,
                purpose=purpose,
                usage=usage,
                prompt_id=prompt.id,
                prompt_version=prompt.version,
                prompt_sha256=prompt.sha256,
                status=status,
            )

    # ------------------------------------------------------------------ result
    def _result(
        self,
        answer: Assessment,
        verified: list[VerifiedIssue],
        sources: list[Source],
        titles: dict[str, PseudonymizedText],
        checked: int,
        failed: int,
        regenerated: bool,
        lang: Language,
        versions: dict[str, str],
    ) -> AssessmentResult:
        reveal = self._p.vault.reidentify
        shown_sources = [
            Source(
                s.number,
                s.chunk_id,
                s.document_id,
                reveal(titles[s.document_id].text),
                s.page,
                reveal(s.text),
                s.score,
            )
            for s in sources
        ]
        issues = [
            VerifiedIssue(
                reveal(issue.issue),
                [
                    VerifiedPoint(
                        reveal(point.statement),
                        [
                            VerifiedCitation(c.source, c.document_id, c.page, reveal(c.quote))
                            for c in point.citations
                        ],
                        point.supported,
                    )
                    for point in issue.points
                ],
            )
            for issue in verified
        ]
        cited = {c.document_id for i in issues for p in i.points for c in p.citations}
        consulted: dict[str, ConsultedDocument] = {}
        for s in shown_sources:
            known = consulted.get(s.document_id)
            pages = sorted({*(known.pages if known else []), s.page})
            consulted[s.document_id] = ConsultedDocument(
                s.document_id,
                s.title,
                pages,
                s.document_id in cited,
                max(s.score, known.best_score if known else 0.0),
            )
        supported = any(p.supported for i in issues for p in i.points)
        insufficient = answer.insufficient_basis or not supported
        return AssessmentResult(
            summary=(
                t("notice.insufficient_basis", lang, missing=reveal(answer.summary))
                if answer.insufficient_basis
                else t(
                    "notice.insufficient_basis", lang, missing=t("assessment.missing_default", lang)
                )
                if not supported
                else reveal(answer.summary)
            ),
            issues=[] if insufficient else issues,
            conclusion=reveal(answer.conclusion),
            open_questions=[reveal(q) for q in answer.open_questions],
            confidence="low" if insufficient else answer.confidence,
            insufficient_basis=insufficient,
            sources=shown_sources,
            consulted=sorted(consulted.values(), key=lambda d: (not d.cited, -d.best_score)),
            model_id=self._llm.model_id,
            prompt_versions=versions,
            citations_checked=checked,
            citations_failed=failed,
            regenerated=regenerated,
            language=lang,
        )

    def _finish(self, result: AssessmentResult, started: float, status: str) -> AssessmentResult:
        duration_ms = int((time.perf_counter() - started) * 1000)
        unsupported = sum(1 for i in result.issues for p in i.points if not p.supported)
        system_id = f"assessment_system.{result.language}"
        self._p.audit.record(
            self._p.user_id,
            "assessment",
            model_id=result.model_id,
            prompt_id=system_id,
            prompt_version=result.prompt_versions.get(system_id, "0.0.0"),
            document_ids=[d.document_id for d in result.consulted],
            counts={
                "sources": len(result.sources),
                "issues": len(result.issues),
                "citations_checked": result.citations_checked,
                "citations_failed": result.citations_failed,
                "unsupported_points": unsupported,
            },
            duration_ms=duration_ms,
            status=status,
        )
        log.info(
            "assessment.done",
            extra={"status": status, "count": len(result.sources), "duration_ms": duration_ms},
        )
        return _with_duration(result, duration_ms)


# --------------------------------------------------------------------------- helpers
def _answer_language(languages: tuple[str, ...], default: str) -> Language:
    if languages == ("de",):
        return "de"
    if languages == ("en",):
        return "en"
    return "de" if default == "de" else "en"


def _sources_block(
    sources: list[Source],
    titles: dict[str, PseudonymizedText],
    passages: dict[int, PseudonymizedText],
) -> PseudonymizedText:
    blocks = [
        PseudonymizedText.compose(
            "[{number}] Document: {title} | Page: {page}\n{text}",
            number=PseudonymizedText.from_int(s.number),
            title=titles[s.document_id],
            page=PseudonymizedText.from_int(s.page),
            text=passages[s.number],
        )
        for s in sources
    ]
    return PseudonymizedText.join("\n\n", blocks)


def _insufficient(lang: Language, model_id: str, versions: dict[str, str]) -> AssessmentResult:
    return AssessmentResult(
        summary=t("notice.insufficient_basis", lang, missing=t("assessment.missing_default", lang)),
        issues=[],
        conclusion="",
        open_questions=[],
        confidence="low",
        insufficient_basis=True,
        sources=[],
        consulted=[],
        model_id=model_id,
        prompt_versions=versions,
        language=lang,
    )


def _with_duration(result: AssessmentResult, duration_ms: int) -> AssessmentResult:
    from dataclasses import replace

    return replace(result, duration_ms=duration_ms)
