# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""End to end: no original reaches the chat model; the answer is re-identified (ADR-0004).

A recording fake model captures every prompt. The originals come from Faker and from a
chunk that is planted in the vector store unpseudonymized (a simulated ingestion bug):
the assessment pseudonymizes passages again before they reach the model.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from conftest import FakeChatModel
from faker import Faker

from jura_bot.config import Settings
from jura_bot.indexing.chunking import Chunk
from jura_bot.llm.guard import PseudonymizationGuard
from jura_bot.pipeline import Pipeline
from jura_bot.privacy.types import PrivacyViolationError, PseudonymizedText, _mint
from jura_bot.rag.prompts import load_prompt

pytestmark = pytest.mark.privacy


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data", chunk_size=400, chunk_overlap=40, dense_max_distance=0.95
    )


@pytest.mark.req("REQ-PRIV-002")
@pytest.mark.req("REQ-PRIV-003")
@pytest.mark.parametrize("seed", [7, 8])
def test_model_sees_tokens_only_and_user_sees_originals(
    make_pipeline: Callable[..., Pipeline], seed: int
) -> None:
    fake = Faker("de_DE")
    fake.seed_instance(seed)
    plaintiff = f"{fake.first_name()} {fake.last_name()}"
    company = f"{fake.last_name()} Logistik GmbH"
    planted = f"{fake.first_name()} {fake.last_name()}"
    llm = FakeChatModel()
    pipeline = make_pipeline(llm=llm)
    pipeline.ingest(
        "Klage.txt",
        (
            f"Der Kläger {plaintiff} verlangt von der {company} Schadensersatz nach § 823 "
            "Abs. 1 BGB, weil die Beklagte ihre Verkehrssicherungspflicht verletzt hat."
        ).encode(),
    )
    # simulated bug: a chunk that skipped pseudonymization
    raw = _mint(f"Schadensersatz: Herr {planted} haftet nach § 823 Abs. 1 BGB für den Sturz.")
    pipeline.store.add([Chunk("raw:1:0", "raw", 1, 0, raw)])

    result = pipeline.assess(f"Haftet die {company} dem Kläger {plaintiff} auf Schadensersatz?")

    seen = " ".join(system + user for _, system, user in llm.calls)
    for original in (plaintiff, company, planted, plaintiff.split()[-1], planted.split()[-1]):
        assert original not in seen, "an original reached the chat model"
    assert "[PERSON_" in seen and "[ORG_" in seen
    shown = " ".join(s.text for s in result.sources)
    assert plaintiff in shown  # re-identified for the owner after the model


@pytest.mark.security
def test_guard_blocks_a_planted_leak_in_a_prompt_part(
    make_pseudonymizer: Callable[..., object],
) -> None:
    pseudonymizer = make_pseudonymizer()
    guard = PseudonymizationGuard(pseudonymizer)  # type: ignore[arg-type]
    prompt = load_prompt("issue_extraction")
    safe = pseudonymizer.pseudonymize("Haftet die Beispiel Handels GmbH Herrn Mehmet Yilmaz?")  # type: ignore[attr-defined]
    assert guard.check(prompt.render(inquiry=safe)) is not None  # no false positive (ADR-0022)
    with pytest.raises(PrivacyViolationError):
        guard.check(prompt.render(inquiry=_mint(safe.text + " Bitte an Olena Kovalenko.")))
    with pytest.raises(PrivacyViolationError):  # a known original anywhere in the prompt
        guard.check(PseudonymizedText.join("\n", [safe, _mint("Mehmet Yilmaz")]))
