# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Structured output of the chat model, and the verified result shown to the user.

The model's output (``IssueList``, ``Assessment``) contains tokens only. The result
(``AssessmentResult``) is built in code after the citations are verified, and it is
re-identified for the owning user at the very end.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, Field

Confidence = Literal["low", "medium", "high"]


# --------------------------------------------------------------------------- model output
class Issue(BaseModel):
    title: str = Field(max_length=200)
    query: str = Field(max_length=500)


class IssueList(BaseModel):
    issues: list[Issue] = Field(min_length=1, max_length=10)


class CitationRef(BaseModel):
    source: int = Field(ge=1, description="number of the source, as in [n]")
    page: int = Field(ge=1, description="page stated for that source")
    quote: str = Field(max_length=600, description="words copied exactly from the source")


class Point(BaseModel):
    statement: str = Field(max_length=2000)
    citations: list[CitationRef] = Field(default_factory=list, max_length=5)


class IssueAssessment(BaseModel):
    issue: str = Field(max_length=200)
    points: list[Point] = Field(default_factory=list, max_length=12)


class Assessment(BaseModel):
    summary: str = Field(max_length=3000)
    issues: list[IssueAssessment] = Field(default_factory=list, max_length=10)
    conclusion: str = Field(default="", max_length=3000)
    open_questions: list[str] = Field(default_factory=list, max_length=10)
    confidence: Confidence = "low"
    insufficient_basis: bool = False


# --------------------------------------------------------------------------- verified result
@dataclass(frozen=True)
class Source:
    """A retrieved passage as offered to the model as ``[number]``."""

    number: int
    chunk_id: str
    document_id: str
    title: str  # pseudonymized until re-identification
    page: int
    text: str = field(repr=False)  # pseudonymized until re-identification
    score: float


@dataclass(frozen=True)
class VerifiedCitation:
    source: int
    document_id: str
    page: int
    quote: str = field(repr=False)


@dataclass(frozen=True)
class VerifiedPoint:
    statement: str = field(repr=False)
    citations: list[VerifiedCitation]
    supported: bool  # False: no citation survived verification ("unbelegt")


@dataclass(frozen=True)
class VerifiedIssue:
    issue: str
    points: list[VerifiedPoint]


@dataclass(frozen=True)
class ConsultedDocument:
    document_id: str
    title: str
    pages: list[int]
    cited: bool
    best_score: float


@dataclass(frozen=True)
class AssessmentResult:
    """What the user sees; text fields are re-identified for the owning user."""

    summary: str = field(repr=False)
    issues: list[VerifiedIssue]
    conclusion: str = field(repr=False)
    open_questions: list[str]
    confidence: Confidence
    insufficient_basis: bool
    sources: list[Source]
    consulted: list[ConsultedDocument]
    model_id: str
    prompt_versions: dict[str, str]
    citations_checked: int = 0
    citations_failed: int = 0
    regenerated: bool = False
    duration_ms: int = 0
    language: str = "en"
