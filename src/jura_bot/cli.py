# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Command-line interface: ``jura-bot <command>``.

``doctor`` and ``version`` (phase 0); ``ingest``, ``documents`` and ``reindex``
(phase 1b), ``ask`` (phase 1c), ``eval run`` (phase 1d). ``users`` and ``keys`` follow
(see ROADMAP.md).

Heavy modules (NLP, Chroma) are imported inside the commands, so ``doctor`` stays fast.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import shutil
import subprocess  # nosec B404
import sys
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jura_bot import __version__

SPACY_MODELS = ("de_core_news_lg", "en_core_web_lg")
DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434"
MIN_FREE_GB = 5.0


def _storage_locations() -> tuple[tuple[str, str, Path], ...]:
    """Where large files go, as (label, environment variable, default when unset).

    Informational only; docs/development/setup.md explains how to move them.
    """
    home = Path.home()
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:  # Windows
        uv_cache, data_dir = (
            Path(local_app_data) / "uv" / "cache",
            Path(local_app_data) / "jura_bot",
        )
    else:
        uv_cache, data_dir = home / ".cache" / "uv", home / ".local" / "share" / "jura_bot"
    return (
        ("Ollama models", "OLLAMA_MODELS", home / ".ollama" / "models"),
        ("uv cache", "UV_CACHE_DIR", uv_cache),
        ("Hugging Face cache", "HF_HOME", home / ".cache" / "huggingface"),
        ("jura_bot data", "JURA_DATA_DIR", data_dir),
    )


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    detail: str
    required: bool = True


def _check_python() -> Check:
    ok = sys.version_info >= (3, 12)
    return Check("Python >= 3.12", ok, sys.version.split()[0])


def _check_ollama() -> Check:
    url = os.environ.get("OLLAMA_BASE_URL", DEFAULT_OLLAMA_URL).rstrip("/")
    if not url.startswith(("http://", "https://")):
        return Check("Ollama reachable", False, f"invalid OLLAMA_BASE_URL: {url}")
    endpoint = f"{url}/api/version"  # http(s) scheme checked above
    try:
        with urllib.request.urlopen(endpoint, timeout=3) as resp:  # noqa: S310  # nosec B310
            return Check("Ollama reachable", resp.status == 200, url)
    except (urllib.error.URLError, OSError) as exc:
        return Check("Ollama reachable", False, f"{url} ({exc.__class__.__name__}) - start Ollama")


def _check_tesseract() -> Check:
    path = shutil.which("tesseract")
    return Check(
        "Tesseract OCR installed",
        path is not None,
        path or "not found - needed only for scanned PDFs",
        required=False,
    )


def _check_spacy_models() -> list[Check]:
    return [
        Check(
            f"spaCy model {name}",
            importlib.util.find_spec(name) is not None,
            "installed"
            if importlib.util.find_spec(name)
            else "missing - run: jura-bot doctor --install-models",
        )
        for name in SPACY_MODELS
    ]


def _free_gb(path: Path) -> float:
    """Free space on the drive holding ``path``; the path itself need not exist yet."""
    probe = path
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    return shutil.disk_usage(probe).free / 1024**3


def _check_storage() -> list[Check]:
    checks = []
    for label, env_var, default in _storage_locations():
        value = os.environ.get(env_var)
        path = Path(value) if value else default
        free = _free_gb(path)
        source = env_var if value else f"default; set {env_var} to move it"
        checks.append(
            Check(
                f"Storage: {label}",
                free >= MIN_FREE_GB,
                f"{path} ({source}), {free:.1f} GB free",
                required=False,
            )
        )
    return checks


def _install_spacy_models() -> int:
    for name in SPACY_MODELS:
        if importlib.util.find_spec(name) is None:
            print(f"Installing spaCy model {name} ...")
            result = subprocess.run(  # noqa: S603  # nosec B603
                [sys.executable, "-m", "spacy", "download", name], check=False
            )
            if result.returncode != 0:
                return result.returncode
    return 0


def _check_local_only() -> Check:
    """Local mode reaches only this machine (ADR-0024); the settings enforce it."""
    from jura_bot.config import Settings

    name = "Network: local mode stays on this machine"
    try:
        settings = Settings()
    except ValueError as exc:
        return Check(name, False, str(exc).splitlines()[-1].strip())
    if settings.mode != "local":
        return Check(name, True, "cloud mode: not applicable", required=False)
    return Check(name, True, f"only Ollama at {settings.ollama_base_url}; no downloads at runtime")


def _install_reranker() -> int:
    """Download the reranker once, if it is switched on; local mode never downloads it."""
    from jura_bot.config import Settings

    settings = Settings()
    if not settings.use_reranker:
        return 0
    print(f"Downloading reranker {settings.reranker_model} ...")
    from sentence_transformers import CrossEncoder

    CrossEncoder(settings.reranker_model)
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    if args.install_models:
        rc = _install_spacy_models() or _install_reranker()
        if rc != 0:
            return rc
    checks: list[Check] = [
        _check_python(),
        _check_local_only(),
        _check_ollama(),
        _check_tesseract(),
        *_check_spacy_models(),
        *_check_storage(),
    ]
    failed_required = False
    for check in checks:
        mark = "OK  " if check.ok else ("FAIL" if check.required else "WARN")
        print(f"[{mark}] {check.name}: {check.detail}")
        failed_required |= check.required and not check.ok
    return 1 if failed_required else 0


def cmd_version(_: argparse.Namespace) -> int:
    print(__version__)
    return 0


def _pipeline(args: argparse.Namespace) -> Any:
    from jura_bot.config import Settings
    from jura_bot.log import configure_logging
    from jura_bot.pipeline import Pipeline

    settings = Settings()
    configure_logging(settings.log_level)
    return Pipeline(settings, args.user)


def cmd_ingest(args: argparse.Namespace) -> int:
    from jura_bot.ingestion.validate import UploadError
    from jura_bot.pipeline import IngestError

    pipeline = _pipeline(args)
    failed = 0
    for path in args.files:
        try:
            result = pipeline.ingest(
                path.name,
                path.read_bytes(),
                doc_type=args.type,
                valid_as_of=args.valid_as_of,
                replaces=args.replaces,
            )
        except (UploadError, IngestError) as exc:
            print(f"[FAIL] {path.name}: {exc.code}")
            failed += 1
            continue
        except OSError as exc:
            print(f"[FAIL] {path.name}: cannot read file ({type(exc).__name__})")
            failed += 1
            continue
        note = " (no OCR available: some pages have no text)" if result.ocr_missing else ""
        print(
            f"[{result.status.upper()}] {path.name}: id {result.document_id}, "
            f"version {result.version}, {result.pages} pages, {result.chunks} chunks, "
            f"{result.ocr_pages} OCR{note}"
        )
    return 1 if failed else 0


def cmd_documents(args: argparse.Namespace) -> int:
    pipeline = _pipeline(args)
    if args.delete:
        if not pipeline.delete_document(args.delete):
            print(f"no document with id {args.delete}")
            return 1
        print(f"deleted {args.delete}")
        return 0
    records = pipeline.documents(include_superseded=args.all)
    if not records:
        print("no documents indexed")
    for r in records:
        status = "" if r.status == "active" else f" [{r.status}]"
        print(
            f"{r.document_id}  v{r.version}  {r.doc_type or '-':<10}  {r.page_count:>4} p  "
            f"{r.indexed_at[:10]}  {pipeline.display_title(r)}{status}"
        )
    return 0


def cmd_reindex(args: argparse.Namespace) -> int:
    pipeline = _pipeline(args)
    if not pipeline.needs_reindex and not args.force:
        print("index is up to date")
        return 0
    print(f"re-embedded {pipeline.reindex()} chunks")
    return 0


def cmd_ask(args: argparse.Namespace) -> int:
    from datetime import UTC, datetime

    from jura_bot.i18n import t
    from jura_bot.indexing.vectorstore import ReindexRequiredError
    from jura_bot.rag.assessment import AssessmentError

    pipeline = _pipeline(args)
    lang = args.language or pipeline.settings.ui_language
    print(t("notice.ai_interaction", lang), end="\n\n")
    try:
        result = pipeline.assess(args.question, model_id=args.model, language=args.language)
    except (AssessmentError, ReindexRequiredError) as exc:
        print(f"[FAIL] {getattr(exc, 'code', type(exc).__name__)}")
        return 1
    lang = result.language
    system_id = f"assessment_system.{lang}"
    print(
        t(
            "notice.ai_generated",
            lang,
            model_id=result.model_id,
            prompt_id=system_id,
            prompt_version=result.prompt_versions.get(system_id, "?"),
            timestamp=datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        ),
        end="\n\n",
    )
    print(result.summary, end="\n\n")
    unsupported = t("notice.unsupported_claim", lang)
    for issue in result.issues:
        print(f"## {issue.issue}")
        for point in issue.points:
            refs = ", ".join(f"[{c.source}, p. {c.page}]" for c in point.citations)
            print(f"- {point.statement} {refs if point.supported else f'({unsupported})'}")
        print()
    if result.conclusion:
        print(result.conclusion, end="\n\n")
    for question in result.open_questions:
        print(f"? {question}")
    if result.consulted:
        print("\nConsulted documents:")
        for doc in result.consulted:
            mark = "cited" if doc.cited else "consulted"
            pages = ", ".join(str(p) for p in doc.pages)
            print(f"  {doc.title} (p. {pages}) - {mark}")
        print("\nSources:")
        for source in result.sources:
            print(f"  [{source.number}] {source.title}, p. {source.page}")
    print(f"\nConfidence: {result.confidence}", end="\n\n")
    print(t("notice.disclaimer", lang))
    return 0


def cmd_eval_run(args: argparse.Namespace) -> int:
    from jura_bot.config import Settings
    from jura_bot.eval.report import fmt
    from jura_bot.eval.runner import SUITES, run
    from jura_bot.log import configure_logging

    settings = Settings()
    configure_logging(settings.log_level)
    suites = SUITES if args.suite == "all" else tuple(args.suite.split(","))
    models = [m for m in (args.models or "").split(",") if m] or None
    command = " ".join(
        ["uv run jura-bot eval run", f"--suite {args.suite}"]
        + ([f"--models {args.models}"] if args.models else [])
        + ([f"--limit {args.limit}"] if args.limit else [])
    )
    result = run(
        settings,
        out_dir=args.out,
        suites=suites,
        models=models,
        limit=args.limit,
        operator=args.operator,
        command=command.strip(),
        write_report=not args.no_report,
        progress=lambda msg: print(f"  {msg}", flush=True),
    )
    for suite in result.suites:
        for check in suite.checks:
            mark = "PASS" if check.passed else "FAIL"
            print(
                f"[{mark}] {suite.name}: {check.name} = {fmt(check.value)} "
                f"({check.op} {fmt(check.threshold)})"
            )
    if not args.no_report:
        print(f"report: {args.out / 'latest.md'}")
    return 0 if result.passed else 1


def cmd_eval_report(args: argparse.Namespace) -> int:
    import json

    from jura_bot.eval.report import Run, rewrite_report

    data = json.loads(args.results.read_text(encoding="utf-8"))
    run = Run.from_dict(data)
    rewrite_report(args.out, run)
    print(f"report: {args.out / 'latest.md'} (run {run.date}, commit {run.commit[:12]})")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jura-bot", description="Privacy-first legal RAG assistant"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    doctor = sub.add_parser("doctor", help="check the local environment (Ollama, OCR, NER models)")
    doctor.add_argument(
        "--install-models",
        action="store_true",
        help="download missing spaCy models (and the reranker, if enabled); the only "
        "step besides `ollama pull` that uses the internet",
    )
    doctor.set_defaults(func=cmd_doctor)

    ver = sub.add_parser("version", help="print the installed version")
    ver.set_defaults(func=cmd_version)

    user = argparse.ArgumentParser(add_help=False)
    user.add_argument("--user", default="local", help="user id (default: local)")

    ingest = sub.add_parser("ingest", parents=[user], help="index PDF or TXT documents")
    ingest.add_argument("files", nargs="+", type=Path)
    ingest.add_argument(
        "--type",
        choices=("statute", "judgment", "contract", "guideline", "commentary", "other"),
    )
    ingest.add_argument("--valid-as-of", metavar="YYYY-MM-DD")
    ingest.add_argument("--replaces", metavar="DOCUMENT_ID", help="index as a new version")
    ingest.set_defaults(func=cmd_ingest)

    docs = sub.add_parser("documents", parents=[user], help="list or delete indexed documents")
    docs.add_argument("--all", action="store_true", help="include superseded versions")
    docs.add_argument("--delete", metavar="DOCUMENT_ID")
    docs.set_defaults(func=cmd_documents)

    reindex = sub.add_parser(
        "reindex", parents=[user], help="re-embed all chunks after the embedding model changed"
    )
    reindex.add_argument("--force", action="store_true")
    reindex.set_defaults(func=cmd_reindex)

    ask = sub.add_parser(
        "ask", parents=[user], help="assess a legal question against your indexed documents"
    )
    ask.add_argument("question")
    ask.add_argument("--model", help="chat model id (default: settings / catalog)")
    ask.add_argument("--language", choices=("de", "en"), help="answer language")
    ask.set_defaults(func=cmd_ask)

    evaluation = sub.add_parser("eval", help="evaluate the models on synthetic datasets")
    eval_sub = evaluation.add_subparsers(dest="eval_command", required=True)
    eval_run = eval_sub.add_parser(
        "run", help="run the suites and write reports/evaluation/latest.md"
    )
    eval_run.add_argument(
        "--suite",
        default="all",
        help="all, or a comma-separated list of: pseudonymization, retrieval, generation",
    )
    eval_run.add_argument("--models", help="comma-separated chat model ids to compare")
    eval_run.add_argument("--limit", type=int, help="first N cases per dataset (quick check)")
    eval_run.add_argument("--out", type=Path, default=Path("reports/evaluation"))
    eval_run.add_argument("--operator", default="unspecified", help="who ran it (report)")
    eval_run.add_argument(
        "--no-report", action="store_true", help="do not update latest.md and history.csv"
    )
    eval_run.set_defaults(func=cmd_eval_run)
    eval_report = eval_sub.add_parser(
        "report",
        help="re-render latest.md and history.csv from a recorded run (no models are called)",
    )
    eval_report.add_argument(
        "results", type=Path, help="reports/evaluation/runs/<timestamp>/results.json"
    )
    eval_report.add_argument("--out", type=Path, default=Path("reports/evaluation"))
    eval_report.set_defaults(func=cmd_eval_report)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    func: Callable[[argparse.Namespace], int] = args.func
    return func(args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
