---
status: approved
---

# 0027 – One documentation site on GitHub Pages in the Read the Docs style; a short user guide in the README

## Status

Accepted. Supersedes ADR-0018 (separate public and developer sites) and the two-theme part of ADR-0020. The Read the Docs theme and sidebar structure of ADR-0020 stay.

## Date

2026-12-10

## Context

Since ADR-0018 the documentation was built twice from the same files: a public subset with the Material theme on GitHub Pages, and everything with the Read the Docs theme on Read the Docs. In practice this meant:

- two configurations, two themes and two sets of Markdown fallbacks (`rtd.css`, `mermaid-rtd.mjs` for what Material renders itself), so every new page and every Material feature had to be checked twice;
- a hook that rewrote links from the public site to Read the Docs URLs;
- a second external service (Read the Docs), with its own account, build configuration, page-view analytics and ads;
- Material for MkDocs reaches end of life on 2027-05-05, and MkDocs 2 drops the plugin system both sites rely on.

The maintainer decided on one host and one style: non-coders get a compact guide in the README and the detailed guide on the site; developers find everything on the same site.

## Decision

- **One site:** `mkdocs.yml`, MkDocs' built-in `readthedocs` theme, published on GitHub Pages by `.github/workflows/docs.yml` (push to `main` and release tags). Pull requests build the same site strictly in `ci.yml`.
- **Two parts in one menu:** the **user guide** for non-coders comes first, right after Home; the developer part follows, grouped as before (Getting started, How-to guides, Explanation, Reference), then Compliance and Project.
- **README:** keeps its full content (overview, installation, development, documentation, contributing, license) and gains a **"For non-developers (short version)"** section: five steps, privacy and cost, the AI and not-legal-advice notice, and a link to the detailed user guide. `tests/unit/test_user_docs.py` checks the section.
- **Removed:** `mkdocs.public.yml`, `.readthedocs.yaml`, `overrides/material/`, the link rewriting to Read the Docs in `scripts/mkdocs_hooks.py`, and the `mkdocs-material` dependency. `pymdown-extensions` is now declared directly, and `mkdocs` is pinned to `>=1.6,<2`.
- **Kept:** the user guide's plain-language rule (no models, providers or libraries, enforced by a test), the root-file includes and the code map in the hook, the status badge and "last updated" date (`overrides/readthedocs/main.html`), and the styles and Mermaid loader for the Read the Docs theme.

## Consequences

- One configuration, one theme, one build to check; no second external service and no analytics.
- **No per-release versions online:** Read the Docs kept one version per release. GitHub Pages shows the current `main`; the documentation of a release stays available through its git tag (the files are versioned with the code). If versioned docs are needed again, a tag-triggered build into a sub-folder can be added later.
- The public site now also shows developer pages (architecture, security internals, tests). They were public on Read the Docs already, and the repository is public; nothing confidential is added.
- The Material features of the former public site (tabs with linked selection, cards, the feedback widget) render with the fallbacks in `rtd.css`; the feedback widget is replaced by a link to GitHub issues.
- Bookmarks to `jura-bot.readthedocs.io` stop working once that project is removed from Read the Docs (a step for the maintainer, outside the repository).

## Alternatives considered

- **Keep two sites (ADR-0018).** Clear separation of audiences, but double the maintenance, and it depends on Material, which is ending.
- **One site with Material.** A modern look, but Material reaches end of life in 2027 and the maintainer prefers the Read the Docs style.
- **One site on Read the Docs.** Versions per release out of the box, but an extra external service with analytics and ads; GitHub Pages is already where the project lives.
