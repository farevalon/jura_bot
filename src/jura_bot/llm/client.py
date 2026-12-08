# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Chat models with structured output, always behind the :class:`PseudonymizationGuard`.

``get_chat_model(settings)`` returns the configured model wrapped by :class:`GuardedChatModel`;
nothing else in the code base talks to a chat model. Locally that is Ollama; the
OpenRouter provider (cloud, zero data retention) follows in phase 3.
"""

from __future__ import annotations

import time
from typing import Any, TypeVar

from langsmith.run_helpers import tracing_context
from pydantic import BaseModel

from jura_bot.config import Settings
from jura_bot.interfaces import ChatModel
from jura_bot.llm.catalog import default_model
from jura_bot.llm.guard import PseudonymizationGuard
from jura_bot.llm.usage import Usage
from jura_bot.network import check_local_model
from jura_bot.privacy.types import PseudonymizedText

T = TypeVar("T", bound=BaseModel)


class LlmOutputError(RuntimeError):
    """The model returned no output that matches the schema. The message has no content."""


class OllamaChatModel:
    def __init__(self, base_url: str, model: str, *, num_ctx: int, timeout_s: float) -> None:
        self.model_id = f"ollama:{model}"
        self._base_url = base_url
        self._model = model
        self._num_ctx = num_ctx
        self._timeout_s = timeout_s

    def __repr__(self) -> str:
        return f"OllamaChatModel({self.model_id!r})"

    def structured(
        self, schema: type[T], system: PseudonymizedText, user: PseudonymizedText
    ) -> tuple[T, Usage]:
        from langchain_ollama import ChatOllama

        chat = ChatOllama(
            model=self._model,
            base_url=self._base_url,
            temperature=0,
            num_ctx=self._num_ctx,
            reasoning=False,
            client_kwargs={"timeout": self._timeout_s},
        )
        runnable = chat.with_structured_output(schema, method="json_schema", include_raw=True)
        started = time.perf_counter()
        # LangChain sends every call to LangSmith when LANGSMITH_TRACING is set in the
        # environment; jura_bot never traces (ADR-0013, ADR-0024), whatever the environment says.
        with tracing_context(enabled=False):
            result: Any = runnable.invoke([("system", system.text), ("human", user.text)])
        latency_ms = int((time.perf_counter() - started) * 1000)
        parsed = result.get("parsed") if isinstance(result, dict) else None
        if not isinstance(parsed, schema):
            raise LlmOutputError(f"model output does not match {schema.__name__}")
        metadata = getattr(result.get("raw"), "usage_metadata", None) or {}
        return parsed, Usage(
            model_id=self.model_id,
            tokens_in=int(metadata.get("input_tokens", 0)),
            tokens_out=int(metadata.get("output_tokens", 0)),
            latency_ms=latency_ms,
        )


class GuardedChatModel:
    """Checks both messages with the guard before the wrapped model sees them."""

    def __init__(self, model: ChatModel, guard: PseudonymizationGuard) -> None:
        self._model = model
        self._guard = guard
        self.model_id = model.model_id

    def __repr__(self) -> str:
        return f"GuardedChatModel({self.model_id!r})"

    def structured(
        self, schema: type[T], system: PseudonymizedText, user: PseudonymizedText
    ) -> tuple[T, Usage]:
        system, user = self._guard.check_all([system, user])
        return self._model.structured(schema, system, user)


def chat_model(settings: Settings, model_id: str | None = None) -> ChatModel:
    """The configured (or chosen) model, not yet guarded."""
    name = model_id or settings.chat_model or default_model(settings.mode)
    if settings.mode == "cloud":
        raise NotImplementedError("the OpenRouter provider follows in phase 3")
    name = check_local_model(name.removeprefix("ollama:"))  # also for --model / --models
    return OllamaChatModel(
        settings.ollama_base_url,
        name,
        num_ctx=settings.llm_num_ctx,
        timeout_s=settings.llm_timeout_s,
    )
