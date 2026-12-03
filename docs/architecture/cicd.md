# CI/CD Pipeline

```mermaid
flowchart TD
  dev["Developer commit<br/>conventional, signed-off"] --> pc["pre-commit<br/>ruff, ruff-format, mypy, bandit, gitleaks"]
  pc --> pr["Pull request"]
  subgraph ci ["PR CI - GitHub Actions, Ubuntu + Windows, Python 3.12"]
    lint["Lint<br/>ruff incl. S rules"]
    types["mypy<br/>strict on privacy, llm"]
    tests["pytest<br/>unit, privacy, security<br/>coverage on privacy"]
    reuse["reuse lint"]
    dco["DCO check"]
    docgate["Doc gate<br/>scripts/check_docs.py"]
    audit["pip-audit"]
    leaks["gitleaks"]
  end
  pr --> lint & types & tests & reuse & dco & docgate & audit & leaks
  lint & types & tests & reuse & dco & docgate & audit & leaks --> review["CODEOWNERS review"]
  review --> merge["Merge to main"]
  merge --> tag["SemVer tag"]
  subgraph rel ["Release workflow"]
    build["uv build<br/>sdist + wheel"]
    smoke["Wheel smoke test<br/>clean venv, import jura_bot without Streamlit"]
    sbom["SBOM<br/>CycloneDX"]
    pypi["PyPI trusted publishing<br/>OIDC + attestations"]
    ghrel["GitHub Release<br/>SBOM, provenance"]
    docs["Docs deploy<br/>mkdocs to GitHub Pages"]
  end
  tag --> build --> smoke --> sbom --> pypi --> ghrel --> docs
  subgraph nightly ["Nightly / manual"]
    integ["Integration tests<br/>Ollama service container"]
    evals["Eval suite<br/>pytest -m eval, baseline diff"]
  end
  cron(["Schedule or manual trigger"]) --> integ & evals
  subgraph docsflow ["Docs workflow (docs.yml, ADR-0017)"]
    dbuild["mkdocs build --strict"]
    ddev["mike deploy dev<br/>on push to main"]
    drel["mike deploy X.Y + alias latest<br/>on tag vX.Y.Z"]
  end
  merge --> dbuild --> ddev
  tag --> drel
  ddev & drel --> pages[("GitHub Pages<br/>gh-pages branch")]
```

## Stages

| Stage | What | Blocking |
|---|---|---|
| pre-commit | ruff, ruff-format, mypy, bandit, gitleaks | locally |
| PR CI | lint, mypy (strict on `privacy/`, `llm/`), unit/privacy/security tests (≥ 85 % coverage on `privacy/`), `reuse lint`, DCO, doc gate, pip-audit, gitleaks; Ubuntu and Windows on Python 3.12; Ollama and OpenRouter faked | yes |
| Doc gate | A PR changing `privacy/`, `llm/`, `rag/` or `prompts/` must also change the risk register, the system card or add an ADR | yes |
| Prompt check | A PR touching `prompts/` must bump the prompt version (hash vs. version) and attach an eval run | yes |
| Release | tag -> build -> wheel smoke test -> CycloneDX SBOM -> PyPI trusted publishing (OIDC) with Sigstore/SLSA attestations -> GitHub Release | – |
| Docs | `docs.yml`: every PR builds strictly (in `ci.yml`); a push to `main` publishes the `dev` version; a tag `vX.Y.Z` publishes version `X.Y` and moves `latest` to it. Served from the `gh-pages` branch with `mike` ([ADR-0017](adr/0017-documentation-site.md)) | build: yes |
| Setup script | The Windows test job runs `scripts/setup-dev-windows.ps1 -WhatIf` and PSScriptAnalyzer | yes |
| Nightly | integration job with Ollama service container; eval suite compared with baseline (regression threshold) | reported |

Further checks named in the design: trivy image scan, OWASP ZAP baseline against staging, OpenSSF Scorecard, Dependabot, Actions pinned by SHA. Their exact placement in workflows: Open – see ROADMAP.
