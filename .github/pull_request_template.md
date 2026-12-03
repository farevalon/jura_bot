## Summary

<!-- What does this PR change, and why? Link the issue / milestone. -->

Closes #

## Checklist

**Privacy (never optional)**
- [ ] No real case files or real personal data in code, tests, fixtures or this PR
- [ ] `uv run pytest -m privacy` passes (required if ingestion, privacy, llm, rag or logging changed)

**Quality**
- [ ] `uv run pre-commit run --all-files` passes
- [ ] `uv run pytest` passes; new behaviour has tests, linked with `@pytest.mark.req(...)` where applicable
- [ ] Prompt changes: version bumped in the header, eval run attached

**Documentation: updated before opening this PR**
- [ ] `CHANGELOG.md` (`[Unreleased]`), including development metrics if this PR closes a phase
- [ ] `README.md`, `CLAUDE.md`, `.gitignore`, if affected
- [ ] Risk register / system card / new ADR, if privacy, llm, rag or prompts changed (enforced by the doc gate)
- [ ] AI Act / DPIA docs, if the intended purpose, data flows or models changed

**Process**
- [ ] All commits are signed off (`git commit -s`, DCO)
- [ ] AI assistance disclosed (`Co-Authored-By:` trailer and a note below); session record added if the session was design-relevant

## AI assistance

<!-- Tool used, and the session record in docs/development/sessions/ if any. -->
