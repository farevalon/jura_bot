# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""MkDocs hook: include root files into the site with working links (ADR-0017).

``docs/project/*.md`` contain a single line such as ``--8<-- "CHANGELOG.md"``. For
those pages this hook inserts the root file itself (so it is never copied into
``docs/``) and rewrites its links, which are written relative to the repository root:

* ``docs/<path>``         -> ``../<path>`` (a page of the site)
* an included root file  -> its page under ``project/``
* any other root file    -> the file on GitHub

The hook runs before ``pymdownx.snippets`` would; snippets still appends the
abbreviation list to every page.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

REPO_BLOB = "https://github.com/farevalon/jura_bot/blob/main/"
INCLUDED = {
    "CHANGELOG.md": "changelog.md",
    "CONTRIBUTING.md": "contributing.md",
    "SECURITY.md": "security.md",
}
_INCLUDE = re.compile(r'^--8<-- "([A-Z]+\.md)"\s*$', re.MULTILINE)
# Markdown inline links whose target is relative (not a URL, anchor or mail address).
_LINK = re.compile(r"\]\((?!https?://|#|mailto:)([^)\s]+)\)")


def rewrite_root_links(markdown: str) -> str:
    def fix(match: re.Match[str]) -> str:
        path, sep, anchor = match.group(1).partition("#")
        if path.startswith("docs/"):
            target = "../" + path.removeprefix("docs/")
            if target.endswith("/"):
                target += "README.md"
        elif path in INCLUDED:
            target = INCLUDED[path]
        else:
            target = REPO_BLOB + path
        return f"]({target}{sep}{anchor})"

    return _LINK.sub(fix, markdown)


def on_page_markdown(markdown: str, page: Any, config: Any, **_: Any) -> str:
    if not page.file.src_uri.startswith("project/"):
        return markdown
    repo_root = Path(config["docs_dir"]).parent

    def include(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in INCLUDED:
            raise ValueError(f"{page.file.src_uri}: {name} is not an allowed root include")
        return rewrite_root_links((repo_root / name).read_text(encoding="utf-8"))

    return _INCLUDE.sub(include, markdown)
