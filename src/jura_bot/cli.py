# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Command-line interface: ``jura-bot <command>``.

Only ``doctor`` and ``version`` exist in phase 0; ``ingest``, ``ask``, ``users``,
``migrate``, ``keys`` and ``eval`` follow in later phases (see ROADMAP.md).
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


def cmd_doctor(args: argparse.Namespace) -> int:
    if args.install_models:
        rc = _install_spacy_models()
        if rc != 0:
            return rc
    checks: list[Check] = [
        _check_python(),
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="jura-bot", description="Privacy-first legal RAG assistant"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    doctor = sub.add_parser("doctor", help="check the local environment (Ollama, OCR, NER models)")
    doctor.add_argument(
        "--install-models", action="store_true", help="download missing spaCy models"
    )
    doctor.set_defaults(func=cmd_doctor)

    ver = sub.add_parser("version", help="print the installed version")
    ver.set_defaults(func=cmd_version)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    func: Callable[[argparse.Namespace], int] = args.func
    return func(args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
