---
status: approved
---

# 0018 – Separate the public site (GitHub Pages) from the developer documentation (Read the Docs)

## Status

Superseded by [ADR-0027](0027-one-documentation-site-on-github-pages.md) (2026-12-10): one site on GitHub Pages in the Read the Docs style. Originally accepted; it superseded the **hosting and versioning** parts of [ADR-0017](0017-documentation-site.md); its choice of MkDocs Material, the interactive features and the small plugin set still apply.

## Date

2026-12-03

## Context

ADR-0017 published all documentation as one site on GitHub Pages. The maintainer decided that the audiences need separate sites:
- **users, deployers, data-protection officers and auditors** need to know how to use jura_bot and whether it can be trusted: the user guide, EU AI Act compliance, data protection and risks, and how models, prompts and evaluation work;
- **developers and reviewers** need architecture, decisions, security internals, tests, setup and the API.

Mixing them makes the user-facing site intimidating, and it exposes internals (for example the threat model and key management) to readers who do not need them.

The user guide also has to be readable by non-programmers. It must still say that answers are AI-generated (AI Act Art. 50), but it should not name models, providers or libraries.

## Decision

1. **Public site on GitHub Pages** (`https://farevalon.github.io/jura_bot/`), built from `mkdocs.public.yml`. It contains:
   - the user guide (`docs/user_guide/`);
   - EU AI Act (`docs/ai-act/`);
   - data protection and risks (`docs/governance/`);
   - models, prompts and evaluation (`docs/ai/`);
   - licensing and the security-reporting policy.

   Developer folders are excluded (`exclude_docs`). The site shows the **current version** only, and it is deployed with `actions/deploy-pages` (no `gh-pages` branch).
2. **Developer documentation on Read the Docs** (`https://jura-bot.readthedocs.io/`), built from `mkdocs.yml` and `.readthedocs.yaml`. It contains **everything**, including the public pages, and Read the Docs keeps a version per release (`latest` = `main`, `stable` = newest tag, one version per tag), plus preview builds for pull requests. This is the per-release audit archive that ADR-0017 built with `mike`; **mike is removed**.
3. **One source, no copies.** Both sites read the same Markdown files. On the public site, `scripts/mkdocs_hooks.py` rewrites every link to an excluded page into a link to the same page on Read the Docs, so cross-references keep working and the strict build stays green.
4. **The user guide is non-technical, and a test enforces it.** `tests/unit/test_user_docs.py` fails if `docs/user_guide/` names models, providers, libraries or technical concepts (for example Ollama, OpenRouter, spaCy, Presidio, LLM, embedding, vector, Streamlit, Docker, API, Python, token). Compliance pages are exempt: model cards must name their models.
5. **Both configurations build with `--strict` in CI** on every pull request.

## Consequences

- Users and auditors get a focused site, while developers get a versioned, complete archive.
- **Read the Docs is an external service.** For community projects it adds server-side page-view analytics and EthicalAds (no cookies, no cross-site tracking). Analytics can be turned off in the project settings. This is acceptable because the documentation is public and contains only synthetic examples; no user data is involved (ADR-0013 concerns runtime tracing and is not affected).
- The maintainer has to import the project on readthedocs.org once, and set *Settings → Pages → Source: GitHub Actions* on GitHub.
- The public site has no older versions. Auditors who need the documentation of a given release use Read the Docs, which also contains the public pages.
- Two configurations must be kept in step. `mkdocs.public.yml` inherits everything from `mkdocs.yml` (`INHERIT`) and overrides only the name, URL, exclusions and nav.

## Alternatives considered

- **Everything on GitHub Pages with mike** (ADR-0017): one host, but no separation of audiences.
- **Two separate `docs` folders:** clean separation, but pages that belong to both sites (AI Act, DPIA) would be copied, or the developer site would lose them.
- **Hosting both on GitHub Pages** under different paths: no external service, but no pull-request previews and versioning stays custom (mike).
- **A user guide without any compliance content:** rejected by the maintainer. AI Act, data protection and evaluation information is relevant for users and deployers.

## Links

- [ADR-0017](0017-documentation-site.md), [ADR-0013](0013-no-external-tracing.md)
- Requirements REQ-GOV-005, REQ-GOV-007 in [requirements](../../requirements.md)
- [CI/CD](../cicd.md)
