---
status: approved
---

# 0020 – Use the Read the Docs theme and structure for the developer documentation

## Status

Accepted; the two-theme part is superseded by [ADR-0027](0027-one-documentation-site-on-github-pages.md) (2026-12-10), which uses this theme for the only site. Refines [ADR-0018](0018-separate-public-and-developer-docs.md) (hosting unchanged) and replaces the theme part of [ADR-0017](0017-documentation-site.md) for the developer site only.

## Date

2026-12-03

## Context

The developer documentation on Read the Docs used the same Material theme as the public site. The maintainer asked for the look and the structure of readthedocs.org itself, so that developers recognise the classic layout: a dark sidebar with captions, breadcrumbs, "Edit on GitHub", previous and next buttons, and the version menu that Read the Docs adds to hosted sites.

The pages are shared with the public site (one source, ADR-0018). They use Markdown extensions that Material styles: content tabs, collapsible boxes, cards, task lists, Mermaid diagrams and code annotations.

## Decision

1. **Theme:** `mkdocs.yml` uses MkDocs' built-in `readthedocs` theme (a port of the Sphinx Read the Docs theme), so no new dependency is needed. The public site (`mkdocs.public.yml`) overrides the theme with Material and keeps its feedback widget.
2. **Structure:** the sidebar follows docs.readthedocs.io, which groups pages by document type (Diátaxis): **Getting started, How-to guides, Explanation, Reference**, plus **Compliance** and **Project**. Files do not move; only the `nav` changes.
3. **Compatibility layer** for the shared pages:
   - `docs/stylesheets/rtd.css` styles tabs, collapsible boxes, cards, task lists and the extra admonition types, and adds Pygments code colours. highlight.js from a CDN is switched off.
   - `docs/javascripts/mermaid-rtd.mjs` renders Mermaid. It loads a pinned Mermaid version from jsDelivr, on the developer site only.
   - `overrides/readthedocs/main.html` shows the review status (`status:` front matter) and the "last updated" date, as on the public site. The Material overrides move to `overrides/material/`.
4. **Degrades gracefully:** code annotations show as numbered notes below the code, and tabs are not linked across pages. Developer-only pages should not depend on Material-only features.

## Consequences

- Positive: the familiar Read the Docs layout, with version menu and search from the hosting; the public and developer sites are visibly different products.
- Positive: no extra package; both sites still build from one source with `--strict`.
- Negative: two themes to keep working; a new Material-only feature needs a fallback in `rtd.css` or stays on public pages.
- Negative: Mermaid on the developer site comes from a CDN (jsDelivr) at view time. The public site renders diagrams with Material itself.

## Alternatives considered

- **Sphinx with `sphinx_rtd_theme` and MyST:** the original look, but a full migration of the toolchain, the hooks and the public site; rejected.
- **Material restyled to look like Read the Docs:** keeps every feature, but only imitates the layout and loses the hosting's native integration; rejected.

## Links

- [ADR-0017](0017-documentation-site.md), [ADR-0018](0018-separate-public-and-developer-docs.md)
- `mkdocs.yml`, `mkdocs.public.yml`, `docs/stylesheets/rtd.css`, `docs/javascripts/mermaid-rtd.mjs`, `overrides/`
