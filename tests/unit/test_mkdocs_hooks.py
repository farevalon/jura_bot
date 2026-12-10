# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""The docs hook includes root files and fixes their links (ADR-0017)."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

pytestmark = [pytest.mark.unit, pytest.mark.req("REQ-GOV-005")]

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def hooks():  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location("mkdocs_hooks", ROOT / "scripts/mkdocs_hooks.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _page(src_uri: str) -> SimpleNamespace:
    return SimpleNamespace(file=SimpleNamespace(src_uri=src_uri))


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("[x](docs/security/threat_model.md)", "[x](../security/threat_model.md)"),
        ("[x](docs/architecture/adr/)", "[x](../architecture/adr/README.md)"),
        ("[x](docs/requirements.md#functional)", "[x](../requirements.md#functional)"),
        ("[x](SECURITY.md)", "[x](security.md)"),
        ("[x](ROADMAP.md)", "[x](https://github.com/farevalon/jura_bot/blob/main/ROADMAP.md)"),
        ("[x](https://example.org/a.md)", "[x](https://example.org/a.md)"),
        ("[x](#local-anchor)", "[x](#local-anchor)"),
    ],
)
def test_links_are_rewritten(hooks, source: str, expected: str) -> None:  # type: ignore[no-untyped-def]
    assert hooks.rewrite_root_links(source) == expected


def test_project_page_includes_the_root_file(hooks) -> None:  # type: ignore[no-untyped-def]
    config = {"docs_dir": str(ROOT / "docs")}
    out = hooks.on_page_markdown(
        '--8<-- "SECURITY.md"\n', page=_page("project/security.md"), config=config
    )
    assert "--8<--" not in out
    assert (ROOT / "SECURITY.md").read_text(encoding="utf-8").splitlines()[0] in out
    assert "](docs/" not in out


def test_other_pages_are_untouched(hooks) -> None:  # type: ignore[no-untyped-def]
    text = '--8<-- "SECURITY.md"\n[x](docs/a.md)'
    assert hooks.on_page_markdown(text, page=_page("index.md"), config={}) == text


def test_only_allowed_root_files_can_be_included(hooks) -> None:  # type: ignore[no-untyped-def]
    config = {"docs_dir": str(ROOT / "docs")}
    with pytest.raises(ValueError, match="not an allowed root include"):
        hooks.on_page_markdown('--8<-- "LICENSE.md"\n', page=_page("project/x.md"), config=config)
