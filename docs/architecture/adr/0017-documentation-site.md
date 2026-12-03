---
status: approved
---

# 0017 – Publish versioned documentation with MkDocs Material, GitHub Pages and mike

## Status

Accepted; **superseded in part by [ADR-0018](0018-separate-public-and-developer-docs.md)** (2026-12-03): hosting moved to two sites (GitHub Pages for the public site, Read the Docs for the developer documentation), and Read the Docs versioning replaces `mike`. The generator, interactive features and small plugin set below still apply.

## Date

2026-12-03

## Context

The documentation (arc42, ADRs, AI Act, governance and security material) is docs-as-code and has been built strictly in CI since phase 0, but it was not published anywhere. Three audiences need it:
- non-programmers who install and use jura_bot (a user guide, and the AI Act Art. 13/50 instructions for use);
- contributors from other institutions (setup, architecture, API);
- auditors and data-protection officers (AI Act technical documentation, DPIA, evaluation reports).

For an audit, the documentation that applied to a **given release** must stay readable after later changes.

Material for MkDocs, the theme in use, is in **maintenance mode**: its authors are building a successor, Zensical, which reads `mkdocs.yml`. The installed release (9.8.2) prints its end of life at build time: **critical fixes and security updates continue until 5 May 2027**.

## Decision

1. **The site generator stays MkDocs with the Material theme**, with versions pinned in `uv.lock`. **The plugin set is kept small** to make a later migration easy. The only plugins are:
   - `search` (English and German);
   - `mkdocstrings` (the API reference);
   - `git-revision-date-localized` (a "last updated" date on each page).
2. **Hosting is GitHub Pages**, served from the `gh-pages` branch.
3. **Versioning uses `mike`:**
   - every push to `main` publishes `dev`;
   - every release tag `vX.Y.Z` publishes `X.Y` and moves the `latest` alias to it, so the documentation of each release stays online unchanged.
4. **Root files are not copied.** `pymdownx.snippets` includes `CHANGELOG.md`, `CONTRIBUTING.md` and `SECURITY.md` in the site. The evaluation report (`reports/evaluation/latest.md`) will be included the same way when it exists (phase 1d).
5. **Interactive features come from built-in Material features and pymdownx extensions only:**
   - content tabs for operating systems and shells;
   - copy buttons and annotated code;
   - expandable sections and task lists;
   - abbreviation tooltips;
   - instant navigation and the light/dark toggle;
   - per-page status badges (*draft* / *approved*) and "last updated" dates for audit.
6. **Feedback without tracking.** The "Was this page helpful?" widget uses a local integration (`overrides/partials/integrations/analytics/local.html`). It loads no analytics service and stores nothing: a rating only reveals a link to a pre-filled GitHub issue. No cookies are set, so no consent banner is needed.
7. **Every pull request builds the site with `--strict`.** Broken links, missing pages and failed snippets fail the build.

## Consequences

- Auditors can open the exact documentation of each release, and every page shows when it last changed.
- Publishing needs the `contents: write` permission in one workflow job (`.github/workflows/docs.yml`), for the push to `gh-pages`. The ruleset protects only `main`.
- The maintainer has to enable GitHub Pages once (Settings → Pages → Deploy from branch `gh-pages`).
- **Migration risk:** if Material stops receiving security fixes, we must move to Zensical or another generator. A small plugin set and plain Markdown keep that cheap. This is tracked as a review item: evaluate Zensical by 2027-03-31, before Material's end of life on 2027-05-05.
- The site is public, so it may contain only synthetic data. This is already a repository rule (CLAUDE.md invariant 2), and raw transcripts are excluded (`exclude_docs`).

## Alternatives considered

- **`actions/deploy-pages` without mike:** simpler, but it keeps only one version, which loses the per-release audit trail.
- **Zensical now:** the successor is young, and support for the plugins used here (mkdocstrings, versioning) is not yet established. Re-evaluate in 2027.
- **Sphinx or Read the Docs:** strong for API documentation, but it would mean converting all existing Markdown, and Read the Docs adds an external hosting service.
- **Plugins for auto-generated navigation** (`gen-files`, `literate-nav`, `awesome-nav`): they save editing the nav by hand, but they add migration risk. The strict build already fails when a page is missing from the nav.

## Links

- [Initial design](../../design/0001-initial-design.md)
- [CI/CD](../cicd.md), [Developer setup](../../development/setup.md)
- [ADR-0011](0011-eupl-1-2-and-dco.md) (open source), [ADR-0013](0013-no-external-tracing.md) (no external tracing, which also applies to the docs site)
- Requirements: REQ-GOV in [requirements](../../requirements.md)
