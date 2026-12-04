# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""The generated code map (scripts/code_map.py) lists every module with correct line links."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def code_map() -> ModuleType:
    spec = importlib.util.spec_from_file_location("code_map_t", ROOT / "scripts/code_map.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_every_module_is_listed(code_map: ModuleType) -> None:
    listed = {m.path.as_posix() for m in code_map.modules()}
    on_disk = {
        p.relative_to(ROOT / "src").as_posix()
        for p in (ROOT / "src/jura_bot").rglob("*.py")
        if "__pycache__" not in p.parts
    }
    assert listed == on_disk


def test_lines_point_at_the_definition(code_map: ModuleType) -> None:
    pipeline = next(m for m in code_map.modules() if m.path.as_posix() == "jura_bot/pipeline.py")
    cls = next(s for s in pipeline.symbols if s.name == "Pipeline")
    method = next(m for m in cls.members if m.name == "ingest")
    source = (ROOT / "src/jura_bot/pipeline.py").read_text(encoding="utf-8").splitlines()
    assert source[cls.line - 1].startswith("class Pipeline")
    assert source[method.line - 1].strip().startswith("def ingest(")


def test_html_has_filter_links_and_no_raw_literals(code_map: ModuleType) -> None:
    html = code_map.render_html()
    assert 'id="code-map-filter"' in html
    assert "/src/jura_bot/pipeline.py#L" in html
    assert "``" not in html and "<code>jura-bot &lt;command&gt;</code>" in html
