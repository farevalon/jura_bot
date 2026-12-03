# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Shape checks for the developer-mode model catalog (ADR-0016)."""

import tomllib
from importlib.resources import files

import pytest

pytestmark = [pytest.mark.unit, pytest.mark.req("REQ-FUN-011")]


@pytest.fixture(scope="module")
def catalog() -> dict:
    return tomllib.loads(files("jura_bot").joinpath("llm/model_catalog.toml").read_text("utf-8"))


@pytest.mark.req("REQ-FUN-010")
def test_default_cloud_model_is_gpt6_luna(catalog: dict) -> None:
    assert catalog["defaults"]["cloud"] == "openai/gpt-6-luna"
    assert catalog["defaults"]["cloud"] in {m["id"] for m in catalog["cloud"]}


def test_cloud_entries_are_unique_and_grouped(catalog: dict) -> None:
    ids = [m["id"] for m in catalog["cloud"]]
    assert len(ids) == len(set(ids))
    assert {m["group"] for m in catalog["cloud"]} <= {"proprietary", "open-weight"}
    assert any(m["group"] == "open-weight" for m in catalog["cloud"])


def test_a_fallback_exists_and_is_not_the_default(catalog: dict) -> None:
    fallbacks = [m["id"] for m in catalog["cloud"] if m.get("fallback")]
    assert fallbacks
    assert catalog["defaults"]["cloud"] not in fallbacks


def test_no_prices_are_stored(catalog: dict) -> None:
    # Prices change; the UI shows live prices from OpenRouter (ADR-0016).
    for entry in catalog["cloud"]:
        assert not {"price", "prompt", "completion", "pricing"} & entry.keys()


def test_local_default_is_suggested(catalog: dict) -> None:
    assert catalog["defaults"]["local"] in {m["name"] for m in catalog["local_suggested"]}
