# Governance

## Roles

- **Users:** institutions and individuals who run jura_bot.
- **Contributors:** anyone who submits issues, documentation or code under the [DCO](CONTRIBUTING.md#developer-certificate-of-origin-dco).
- **Maintainers:** listed in [MAINTAINERS.md](MAINTAINERS.md). They review and merge pull requests, cut releases and triage security reports. Maintainers of `privacy/`, `llm/` and `prompts/` are named in `.github/CODEOWNERS`.

## Decision making

- Day-to-day decisions are made by **lazy consensus** on the pull request: approval by one maintainer and no unresolved objection. Changes to `privacy/`, `llm/` and `prompts/` need a CODEOWNERS approval.
- **Architecture-significant decisions** are proposed as an ADR in a pull request. These include anything that changes the privacy guarantees, the public API, the license or the deployment model. They stay open for at least 7 days before merging.
- If consensus fails, the maintainers decide by simple majority.

## Becoming a maintainer

Contributors with sustained, high-quality contributions can be nominated by an existing maintainer. The maintainers approve the nomination by lazy consensus.

## Institutional participation

Institutions (universities, courts' IT departments, law firms, public bodies) are welcome to:

- contribute jurisdiction or recognizer plugins, evaluation datasets (synthetic only) and translations;
- nominate a representative contributor, who can become a maintainer through the normal process;
- run their own forks; the EUPL-1.2 requires that distributed modifications stay open source under a compatible license.

## Changes to governance

Changes to this document follow the ADR process.
