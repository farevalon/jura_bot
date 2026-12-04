# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Interactive code map: every package, module, class and public function of jura_bot.

Generated from the source with ``ast`` (nothing is imported), so it never drifts. Each
name links to its line on GitHub; the descriptions are the first docstring lines.

* In the developer docs, ``scripts/mkdocs_hooks.py`` replaces ``<!-- code-map -->`` in
  ``docs/architecture/code_map.md`` with the HTML tree (collapsible, with a filter box
  from ``docs/javascripts/code-map.js``).
* In a terminal: ``uv run python scripts/code_map.py`` prints the plain tree.

Links point to the commit Read the Docs builds (``READTHEDOCS_GIT_COMMIT_HASH``) or to
``main``.
"""

from __future__ import annotations

import ast
import html
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "src" / "jura_bot"
REPO = "https://github.com/farevalon/jura_bot/blob"


@dataclass
class Symbol:
    kind: str  # "class", "def", "method"
    name: str
    line: int
    summary: str
    members: list[Symbol] = field(default_factory=list)


@dataclass
class Module:
    path: Path  # relative to src/
    summary: str
    symbols: list[Symbol]


def _summary(node: ast.AST) -> str:
    doc = ast.get_docstring(node)  # type: ignore[arg-type]
    if not doc:
        return ""
    first = doc.strip().split("\n\n")[0]
    return " ".join(first.split())


def _public(name: str) -> bool:
    return not name.startswith("_") or name in {"__init__", "__call__"}


def parse_module(path: Path) -> Module:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    symbols: list[Symbol] = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and _public(node.name):
            members = [
                Symbol("method", m.name, m.lineno, _summary(m))
                for m in node.body
                if isinstance(m, ast.FunctionDef | ast.AsyncFunctionDef)
                and _public(m.name)
                and m.name != "__init__"
            ]
            symbols.append(Symbol("class", node.name, node.lineno, _summary(node), members))
        elif isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and _public(node.name):
            symbols.append(Symbol("def", node.name, node.lineno, _summary(node)))
    return Module(path.relative_to(PACKAGE.parent), _summary(tree), symbols)


def modules() -> list[Module]:
    files = sorted(p for p in PACKAGE.rglob("*.py") if "__pycache__" not in p.parts)
    return [parse_module(p) for p in files]


def _ref() -> str:
    return os.environ.get("READTHEDOCS_GIT_COMMIT_HASH") or "main"


def _link(module: Module, line: int | None = None) -> str:
    url = f"{REPO}/{_ref()}/src/{module.path.as_posix()}"
    return f"{url}#L{line}" if line else url


def _short(text: str, limit: int = 140) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


_LITERAL = re.compile(r"``(.+?)``")


def _fmt(text: str) -> str:
    """Escaped HTML; reStructuredText ``literals`` become <code>."""
    return _LITERAL.sub(r"<code>\1</code>", html.escape(_short(text)))


def _plain(text: str) -> str:
    return _LITERAL.sub(r"\1", text)


# --------------------------------------------------------------------------- HTML
def render_html() -> str:
    """Collapsible tree (``<details>``) of packages and modules, with source links."""
    by_package: dict[str, list[Module]] = {}
    for module in modules():
        package = module.path.parent.as_posix()
        by_package.setdefault(package, []).append(module)

    out = [
        '<div class="code-map">',
        '<p><input type="search" id="code-map-filter" placeholder="Filter: module, class '
        'or function name (e.g. assess, vault, guard)" aria-label="Filter the code map"> '
        '<span id="code-map-count"></span></p>',
    ]
    for package in sorted(by_package, key=lambda p: (p.count("/"), p)):
        mods = by_package[package]
        init = next((m for m in mods if m.path.name == "__init__.py"), None)
        title = package
        summary = _fmt(init.summary) if init and init.summary else ""
        out.append(
            f'<details class="cm-package" open><summary><strong><code>{title}/</code></strong>'
            f"{' — ' + summary if summary else ''}</summary><ul>"
        )
        for module in mods:
            if module.path.name == "__init__.py" and not module.symbols:
                continue
            out.append(_render_module(module))
        out.append("</ul></details>")
    out.append("</div>")
    return "\n".join(out)


def _render_module(module: Module) -> str:
    name = html.escape(module.path.name)
    summary = _fmt(module.summary)
    parts = [
        f'<li class="cm-module" data-name="{name}"><details>'
        f'<summary><a href="{_link(module)}"><code>{name}</code></a> — {summary}</summary><ul>'
    ]
    for symbol in module.symbols:
        parts.append(_render_symbol(module, symbol))
    parts.append("</ul></details></li>")
    return "".join(parts)


def _render_symbol(module: Module, symbol: Symbol) -> str:
    label = f"class {symbol.name}" if symbol.kind == "class" else f"{symbol.name}()"
    summary = _fmt(symbol.summary) if symbol.summary else ""
    item = (
        f'<li class="cm-{symbol.kind}" data-name="{html.escape(symbol.name)}">'
        f'<a href="{_link(module, symbol.line)}"><code>{html.escape(label)}</code></a>'
        f"{' — ' + summary if summary else ''}"
    )
    if symbol.members:
        item += (
            "<ul>"
            + "".join(
                f'<li class="cm-method" data-name="{html.escape(m.name)}">'
                f'<a href="{_link(module, m.line)}"><code>.{html.escape(m.name)}()</code></a>'
                f"{' — ' + _fmt(m.summary) if m.summary else ''}</li>"
                for m in symbol.members
            )
            + "</ul>"
        )
    return item + "</li>"


# --------------------------------------------------------------------------- prompts
def prompt_registry() -> str:
    """Markdown table of the runtime prompts, from their headers (ADR-0015)."""
    import hashlib

    rows = [
        "| Prompt | Version | Date | Models tested | Eval report | Change | SHA-256 |",
        "|---|---|---|---|---|---|---|",
    ]
    for path in sorted((PACKAGE / "prompts").glob("*.txt")):
        text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
        header_text = text.split("\n---\n", 1)[0].removeprefix("---\n")
        header = {}
        for line in header_text.splitlines():
            key, _, value = line.partition(":")
            header[key.strip()] = value.strip().strip('"')
        sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        link = f"[`{header.get('id', path.stem)}`]({_link_file(path)})"
        rows.append(
            f"| {link} | {header.get('version', '?')} | {header.get('date', '?')} | "
            f"{header.get('models_tested', '?')} | {header.get('eval_report', '?')} | "
            f"{header.get('changelog', '?')} | `{sha[:12]}` |"
        )
    return "\n".join(rows)


def _link_file(path: Path) -> str:
    return f"{REPO}/{_ref()}/{path.relative_to(ROOT).as_posix()}"


# --------------------------------------------------------------------------- text
def render_text() -> str:
    lines = []
    for module in modules():
        lines.append(f"{module.path.as_posix():45} {_short(_plain(module.summary), 70)}")
        for symbol in module.symbols:
            label = f"class {symbol.name}" if symbol.kind == "class" else f"{symbol.name}()"
            lines.append(f"    {label:41} L{symbol.line}")
            for member in symbol.members:
                lines.append(f"        .{member.name}()".ljust(46) + f"L{member.line}")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    print(render_text())
