# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""The doc gate asks for a new evaluation report when model behaviour changes (ADR-0023)."""

import importlib.util
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def gate():  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location("check_docs", ROOT / "scripts/check_docs.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "changed",
    [
        ["src/jura_bot/prompts/assessment_user.txt"],
        ["src/jura_bot/llm/model_catalog.toml"],
        ["src/jura_bot/eval/thresholds.toml", "docs/ai/system_card.md"],
    ],
)
def test_behaviour_change_needs_a_new_report(gate, changed: list[str]) -> None:  # type: ignore[no-untyped-def]
    assert gate.evaluation_gate(changed) == [changed[0]]
    assert gate.evaluation_gate([*changed, "reports/evaluation/latest.md"]) == []


def test_other_changes_need_no_report(gate) -> None:  # type: ignore[no-untyped-def]
    assert gate.evaluation_gate(["src/jura_bot/rag/citations.py", "README.md"]) == []
