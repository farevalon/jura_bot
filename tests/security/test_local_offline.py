# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Local mode never leaves the machine (REQ-PRIV-007, ADR-0024).

``no_internet`` replaces ``socket.connect`` and ``socket.getaddrinfo`` so that every
attempt to reach a host other than loopback is recorded and refused. The local pipeline
(pseudonymization with Presidio and spaCy, Chroma, BM25, assessment with the reranker)
runs under it. Libraries that fetch on their own (the public suffix list of
``tldextract``, LangSmith tracing, Hugging Face downloads, spaCy model downloads) are
tested one by one, because a cache filled by an earlier run would hide them.
"""

from __future__ import annotations

import json
import socket
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from conftest import FakeChatModel, FakeEmbedder
from faker import Faker

from jura_bot.config import Settings
from jura_bot.network import NetworkPolicyError, is_loopback_host, offline_suffix_list
from jura_bot.pipeline import Pipeline

pytestmark = [pytest.mark.security, pytest.mark.req("REQ-PRIV-007")]


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """Local mode (the default); a wide distance threshold so the fake embedder finds passages."""
    return Settings(
        data_dir=tmp_path / "data", chunk_size=400, chunk_overlap=40, dense_max_distance=0.95
    )


@pytest.fixture
def no_internet(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[str]]:
    """Refuse and record every connection or name lookup that is not loopback."""
    attempts: list[str] = []
    real_connect = socket.socket.connect
    real_connect_ex = socket.socket.connect_ex
    real_getaddrinfo = socket.getaddrinfo

    def allowed(address: Any) -> bool:
        if not isinstance(address, tuple):  # AF_UNIX path
            return True
        return is_loopback_host(str(address[0]))

    def connect(self: socket.socket, address: Any) -> None:
        if not allowed(address):
            attempts.append(str(address[0]))
            raise OSError("network access blocked by the test")
        real_connect(self, address)

    def connect_ex(self: socket.socket, address: Any) -> int:
        if not allowed(address):
            attempts.append(str(address[0]))
            return 111  # ECONNREFUSED
        return real_connect_ex(self, address)

    def getaddrinfo(host: Any, *args: Any, **kwargs: Any) -> Any:
        if host is not None and not is_loopback_host(str(host)):
            attempts.append(str(host))
            raise socket.gaierror("name lookup blocked by the test")
        return real_getaddrinfo(host, *args, **kwargs)

    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)
    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    yield attempts


def test_the_guard_catches_a_library_that_goes_online(no_internet: list[str]) -> None:
    """Sanity check: tldextract with its default URLs (and no cache) tries the internet."""
    from tldextract import TLDExtract

    TLDExtract(cache_dir=None)("info@kanzlei-beispiel.co.uk")  # falls back to its snapshot
    assert no_internet, "the guard did not see tldextract's download"


def test_suffix_list_is_bundled_never_downloaded(no_internet: list[str]) -> None:
    from tldextract import tldextract as module

    offline_suffix_list()
    extractor = module.TLD_EXTRACTOR
    assert extractor.suffix_list_urls == ()
    assert module.extract("info@kanzlei-beispiel.co.uk").suffix == "co.uk"
    assert no_internet == []


def test_local_pipeline_reaches_only_this_machine(
    make_pipeline: Callable[..., Pipeline], no_internet: list[str]
) -> None:
    fake = Faker("de_DE")
    fake.seed_instance(24)
    name, email = fake.name(), fake.email()
    llm = FakeChatModel()
    pipeline = make_pipeline(llm=llm)
    pipeline.ingest(
        "Schreiben.txt",
        (
            f"Herr {name} ({email}, https://www.beispiel-kanzlei.de) verlangt nach § 535 BGB "
            "die Instandsetzung der Mietwohnung; der Vermieter lehnt die Mängelbeseitigung ab."
        ).encode(),
    )
    result = pipeline.assess("Muss der Vermieter die Mängel nach § 535 BGB beseitigen?")
    assert llm.calls and result.sources
    assert no_internet == [], f"local mode tried to reach {sorted(set(no_internet))}"


def test_reranker_is_loaded_from_the_local_cache_only(
    tmp_path: Path,
    nlp_models: None,
    keys: Any,
    monkeypatch: pytest.MonkeyPatch,
    no_internet: list[str],
) -> None:
    import sentence_transformers

    loaded: list[dict[str, Any]] = []

    class StubCrossEncoder:
        def __init__(self, name: str, **kwargs: Any) -> None:
            loaded.append({"name": name, **kwargs})

        def predict(self, pairs: list[tuple[str, str]]) -> list[float]:
            return [0.9 for _ in pairs]

    monkeypatch.setattr(sentence_transformers, "CrossEncoder", StubCrossEncoder)
    settings = Settings(
        data_dir=tmp_path / "data",
        chunk_size=400,
        chunk_overlap=40,
        dense_max_distance=0.95,
        reranker_enabled=True,
    )
    pipeline = Pipeline(settings, "alice", keys=keys, embedder=FakeEmbedder(), llm=FakeChatModel())
    pipeline.ingest("Vertrag.txt", "Der Mieter zahlt die Miete nach § 535 BGB monatlich.".encode())
    pipeline.assess("Wann ist die Miete nach § 535 BGB zu zahlen?")
    assert loaded and all(entry.get("local_files_only") is True for entry in loaded)
    assert no_internet == []


@pytest.mark.parametrize(
    "url", ["http://127.0.0.1:11434", "http://localhost:11434", "http://[::1]:11434"]
)
def test_loopback_ollama_url_is_accepted(url: str, tmp_path: Path) -> None:
    assert Settings(data_dir=tmp_path, ollama_base_url=url).ollama_base_url == url


@pytest.mark.parametrize(
    "url",
    ["http://192.168.1.20:11434", "https://ollama.example.org", "http://127.0.0.1.example.org"],
)
def test_remote_ollama_url_is_refused_in_local_mode(url: str, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="local mode needs Ollama on this machine"):
        Settings(data_dir=tmp_path, ollama_base_url=url)


def test_remote_ollama_url_is_allowed_in_cloud_mode(tmp_path: Path) -> None:
    settings = Settings(
        mode="cloud",
        data_dir=tmp_path,
        kek_file=tmp_path / "kek",
        ollama_base_url="http://ollama:11434",  # the Ollama container on the VM
    )
    assert settings.ollama_base_url == "http://ollama:11434"


@pytest.mark.parametrize("model", ["gpt-oss:120b-cloud", "qwen3-coder:480b-cloud", "x:cloud"])
def test_ollama_cloud_models_are_refused(model: str, tmp_path: Path) -> None:
    from jura_bot.llm.client import chat_model

    with pytest.raises(ValueError, match="cloud model"):
        Settings(data_dir=tmp_path, chat_model=model)
    with pytest.raises(NetworkPolicyError):
        chat_model(Settings(data_dir=tmp_path), model)  # --model / --models


def test_model_list_hides_ollama_cloud_models(monkeypatch: pytest.MonkeyPatch) -> None:
    import io
    import urllib.request

    from jura_bot.llm import catalog

    payload = {
        "models": [
            {"name": "qwen3:8b", "digest": "a"},
            {"name": "gpt-oss:120b-cloud", "digest": "b", "remote_host": "https://ollama.com"},
            {"name": "renamed", "digest": "c", "remote_model": "gpt-oss:120b"},
        ]
    }

    class Response(io.BytesIO):
        def __enter__(self) -> Response:
            return self

        def __exit__(self, *_: object) -> None:
            return None

    monkeypatch.setattr(
        urllib.request, "urlopen", lambda *a, **k: Response(json.dumps(payload).encode())
    )
    assert catalog.installed_ollama_models("http://127.0.0.1:11434") == ["qwen3:8b"]


def test_langsmith_tracing_stays_off_even_if_the_environment_asks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import langchain_ollama
    from langsmith import utils as ls_utils
    from pydantic import BaseModel

    from jura_bot.llm.client import OllamaChatModel
    from jura_bot.privacy.types import _mint

    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "true")
    ls_utils.get_env_var.cache_clear()
    assert ls_utils.tracing_is_enabled(), "the environment should switch tracing on"

    class Answer(BaseModel):
        text: str

    seen: list[bool] = []

    class StubChat:
        def __init__(self, **_: Any) -> None: ...

        def with_structured_output(self, *_: Any, **__: Any) -> StubChat:
            return self

        def invoke(self, _messages: Any) -> dict[str, Any]:
            seen.append(ls_utils.tracing_is_enabled())
            return {"parsed": Answer(text="ok"), "raw": None}

    monkeypatch.setattr(langchain_ollama, "ChatOllama", StubChat)
    model = OllamaChatModel("http://127.0.0.1:11434", "qwen3:8b", num_ctx=2048, timeout_s=5)
    model.structured(Answer, _mint("system"), _mint("user"))
    ls_utils.get_env_var.cache_clear()
    assert seen == [False]


def test_missing_spacy_model_is_an_error_not_a_download(monkeypatch: pytest.MonkeyPatch) -> None:
    import spacy
    import spacy.cli

    from jura_bot.privacy import pseudonymizer

    def download(*_: Any, **__: Any) -> None:
        raise AssertionError("a spaCy model was downloaded at runtime")

    monkeypatch.setattr(spacy.util, "is_package", lambda _name: False)
    monkeypatch.setattr(spacy.cli, "download", download)
    monkeypatch.setattr(pseudonymizer, "_ENGINES", {})
    with pytest.raises(pseudonymizer.NlpUnavailableError, match="install-models"):
        pseudonymizer._engine(())
