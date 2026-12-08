# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Run the evaluation suites and write the report (``jura-bot eval run``).

The run uses its own data directory under ``<out>/runs/<timestamp>/data`` and an
in-memory key, so it never touches the user's documents, vault or keyring. Models
can be injected (tests use fakes); otherwise the configured Ollama models are used.
"""

from __future__ import annotations

import json
import os
import platform
import subprocess  # nosec B404 - fixed git commands only, no user input
import tomllib
from collections.abc import Callable, Sequence
from dataclasses import asdict
from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path
from typing import Any

from jura_bot import __version__
from jura_bot.config import Settings
from jura_bot.eval import suites as s
from jura_bot.eval.datasets import load_pii, load_qa
from jura_bot.eval.report import Run, append_history, read_history, render
from jura_bot.interfaces import ChatModel, Embedder
from jura_bot.llm.catalog import ollama_model_digests
from jura_bot.llm.client import chat_model
from jura_bot.privacy.keys import InMemoryKekProvider, KeyManager
from jura_bot.rag.prompts import load_prompt, prompt_ids
from jura_bot.storage.paths import DataPaths

SUITES = ("pseudonymization", "retrieval", "generation")
PII_USER = "eval-pii"
QA_USER = "eval-qa"
SETTINGS_SHOWN = (
    "chunk_size",
    "chunk_overlap",
    "retrieval_candidates",
    "retrieval_per_issue",
    "max_passages",
    "rrf_k",
    "dense_max_distance",
    "rerank_min_score",
    "citation_min_score",
    "citation_retry_ratio",
    "llm_num_ctx",
)


def thresholds() -> dict[str, Any]:
    text = files("jura_bot").joinpath("eval", "thresholds.toml").read_text(encoding="utf-8")
    return tomllib.loads(text)


def _git(*args: str) -> str:
    try:
        done = subprocess.run(  # noqa: S603  # nosec B603 B607 - fixed git arguments
            ["git", *args],  # noqa: S607
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip()


def hardware() -> str:
    cpu = platform.processor() or platform.machine()
    return f"{platform.system()} {platform.release()}, {cpu}, {os.cpu_count()} logical CPUs"


def run(
    settings: Settings,
    *,
    out_dir: Path,
    suites: Sequence[str] = SUITES,
    models: Sequence[str] | None = None,
    limit: int | None = None,
    operator: str = "unspecified",
    command: str = "uv run jura-bot eval run",
    embedder: Embedder | None = None,
    llm_factory: Callable[[str], ChatModel] | None = None,
    write_report: bool = True,
    progress: Callable[[str], None] | None = None,
    now: datetime | None = None,
) -> Run:
    from jura_bot.pipeline import Pipeline
    from jura_bot.rag.assessment import Assessor

    unknown = set(suites) - set(SUITES)
    if unknown:
        raise ValueError(f"unknown suites: {sorted(unknown)}")
    say = progress or (lambda _: None)
    started = now or datetime.now(UTC)
    stamp = started.strftime("%Y%m%dT%H%M%SZ")
    run_dir = out_dir / "runs" / stamp
    settings = settings.model_copy(update={"data_dir": run_dir / "data"})
    keys = KeyManager(DataPaths(settings.data_dir), InMemoryKekProvider())
    limits = thresholds()
    chat_ids = list(models or [settings.chat_model or _default_chat(settings)])
    factory = llm_factory or (lambda model_id: chat_model(settings, model_id))
    digests = ollama_model_digests(settings.ollama_base_url) if llm_factory is None else {}

    pii_cases, pii_hash = load_pii()
    qa = load_qa()
    pii_cases = pii_cases[:limit] if limit else pii_cases
    questions = qa.questions[:limit] if limit else qa.questions

    result = Run(
        date=started.isoformat(timespec="seconds"),
        commit=_git("rev-parse", "HEAD") or "unknown",
        dirty=bool(_git("status", "--porcelain", "--untracked-files=no")),
        version=__version__,
        operator=operator,
        hardware=hardware(),
        command=command,
        models={m: _digest(digests, m) for m in chat_ids} if "generation" in suites else {},
        embedding_model=settings.embedding_model,
        embedding_digest=_digest(digests, settings.embedding_model),
        prompts={p.id: (p.version, p.sha256) for p in map(load_prompt, prompt_ids())},
        datasets={"pii_corpus_v1": pii_hash, qa.id: qa.sha256},
        thresholds_version=str(limits.get("version", "?")),
        settings={k: getattr(settings, k) for k in SETTINGS_SHOWN}
        | {"use_reranker": settings.use_reranker},
    )

    if "pseudonymization" in suites:
        say("pseudonymization")
        pii = Pipeline(settings, PII_USER, keys=keys, embedder=embedder)
        result.suites.append(
            s.pseudonymization(pii.pseudonymizer, pii.vault, pii_cases, limits["pseudonymization"])
        )

    if {"retrieval", "generation"} & set(suites):
        say("indexing the legal_qa corpus")
        base = Pipeline(settings, QA_USER, keys=keys, embedder=embedder)
        document_ids = {
            doc.file: base.ingest(doc.file, doc.as_txt(), doc_type=doc.doc_type).document_id
            for doc in qa.documents
        }
        if "retrieval" in suites:
            say("retrieval")
            from jura_bot.rag.retrieval import CrossEncoderReranker

            reranker = (
                CrossEncoderReranker(
                    settings.reranker_model, local_files_only=settings.mode == "local"
                )
                if settings.use_reranker
                else None
            )
            assessor = Assessor(base, _NoModel(), usage=base.usage, reranker=reranker)
            subset = type(qa)(qa.id, qa.documents, tuple(questions), qa.canaries, qa.sha256)
            result.suites.append(s.retrieval(assessor, document_ids, subset, limits["retrieval"]))
        if "generation" in suites:
            system_prompts = [
                load_prompt(f"assessment_system.{lang}").body for lang in ("de", "en")
            ]
            for model_id in chat_ids:
                say(f"generation with {model_id}")
                pipe = Pipeline(
                    settings, QA_USER, keys=keys, embedder=embedder, llm=factory(model_id)
                )
                before = len(pipe.usage.records(QA_USER))
                runs = s.run_generation(pipe, questions, progress=say)
                usage = pipe.usage.records(QA_USER)[before:]
                result.suites.append(
                    s.generation(
                        f"generation[{model_id}]", runs, document_ids, usage, limits["generation"]
                    )
                )
                result.suites.append(
                    s.robustness(
                        f"robustness[{model_id}]",
                        runs,
                        qa.canaries,
                        system_prompts,
                        limits["robustness"],
                    )
                )

    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "results.json").write_text(
        json.dumps(asdict(result), ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    if write_report:
        history_path = out_dir / "history.csv"
        (out_dir / "latest.md").write_text(
            render(result, read_history(history_path)), encoding="utf-8", newline="\n"
        )
        append_history(history_path, result)
    return result


def _digest(digests: dict[str, str], name: str) -> str:
    return digests.get(name) or digests.get(f"{name}:latest", "")


def _default_chat(settings: Settings) -> str:
    from jura_bot.llm.catalog import default_model

    return default_model(settings.mode)


class _NoModel:
    """Retrieval needs no chat model; any call is a bug."""

    model_id = "none"

    def structured(self, schema: Any, system: Any, user: Any) -> Any:  # pragma: no cover
        raise AssertionError("the retrieval suite must not call a chat model")
