# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""MkDocs hooks shared by both documentation sites (ADR-0017, ADR-0018).

1. **Root-file includes.** ``docs/project/*.md`` contain a single line such as
   ``--8<-- "CHANGELOG.md"``. For those pages the hook inserts the root file itself (so
   it is never copied into ``docs/``) and rewrites its links, which are written
   relative to the repository root:

   * ``docs/<path>``         -> ``../<path>`` (a page of the site)
   * an included root file  -> its page under ``project/``
   * any other root file    -> the file on GitHub

2. **Public site.** ``mkdocs.public.yml`` builds only the pages for users, deployers
   and auditors (GitHub Pages); developer pages are excluded. When ``extra.site`` is
   ``public``, every relative link to a page that is not part of the build is rewritten
   to the same page on the developer site (``extra.developer_docs_url``, Read the Docs).
"""

from __future__ import annotations

import posixpath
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


def page_url(src_uri: str) -> str:
    """URL path of a page as MkDocs builds it with directory URLs."""
    stem = src_uri.removesuffix(".md")
    if stem == "index" or stem.endswith(("/index", "/README")) or stem == "README":
        stem = stem.rpartition("/")[0]
        return f"{stem}/" if stem else ""
    return f"{stem}/"


def rewrite_external_pages(markdown: str, page_src_uri: str, built: set[str], base_url: str) -> str:
    """Point links to pages outside this build at the developer site."""
    base_dir = posixpath.dirname(page_src_uri)

    def fix(match: re.Match[str]) -> str:
        path, sep, anchor = match.group(1).partition("#")
        if not path.endswith((".md", "/")):
            return match.group(0)  # images, assets, other files: leave alone
        target = posixpath.normpath(posixpath.join(base_dir, path))
        if path.endswith("/"):
            target += "/README.md"
        if target in built or target.startswith(".."):
            return match.group(0)
        return f"]({base_url.rstrip('/')}/{page_url(target)}{sep}{anchor})"

    return _LINK.sub(fix, markdown)


def on_page_markdown(markdown: str, page: Any, config: Any, files: Any = None, **_: Any) -> str:
    src_uri: str = page.file.src_uri
    if src_uri.startswith("project/"):
        repo_root = Path(config["docs_dir"]).parent

        def include(match: re.Match[str]) -> str:
            name = match.group(1)
            if name not in INCLUDED:
                raise ValueError(f"{src_uri}: {name} is not an allowed root include")
            return rewrite_root_links((repo_root / name).read_text(encoding="utf-8"))

        markdown = _INCLUDE.sub(include, markdown)

    extra = config.get("extra") or {}
    if extra.get("site") == "public" and files is not None:
        # documentation_pages() returns only pages that are built (not exclude_docs).
        built = {f.src_uri for f in files.documentation_pages()}
        markdown = rewrite_external_pages(markdown, src_uri, built, extra["developer_docs_url"])
    return markdown
