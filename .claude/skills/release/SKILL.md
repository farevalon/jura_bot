---
name: release
description: Prepare a jura_bot phase-closing pull request or a version release - update .gitignore, README, CLAUDE.md, CHANGELOG (with development metrics), CONTRIBUTORS, run checks, export the session record, and open the PR. Use when the user asks to finish a phase, open the PR, or cut a release.
---

# Release / phase PR

## 1. Before opening the PR, update these files

- **`.gitignore`:** add new data, cache or build paths; keep `.env*`, `data/`, `*.db` and `*.jsonl` excluded.
- **`README.md`:** features, quickstart and any commands that changed.
- **`CLAUDE.md`:** commands, architecture and invariants, if they changed.
- **`CONTRIBUTORS.md`:** Claude is listed; add any new human contributors.
- **Session records:**
  - Export each design-relevant session:
    `uv run python scripts/export_session.py ~/.claude/projects/<project>/<session>.jsonl --topic <topic>`
  - Fill in `cost_usd` (from the user's `/cost`, or `npx ccusage session`) and `outputs`.
  - Ask the user to review the record. Never commit raw transcripts.
- **`CHANGELOG.md`:**
  - Move the entries into the `[Unreleased]` or version section, grouped as Added, Changed, Fixed, Security or Docs.
  - Add the **Development metrics** table: `uv run python scripts/dev_metrics.py --since <previous tag>`.
- **Compliance:** run the `compliance-check` skill.

## 2. Checks (all must pass)

```sh
uv run pre-commit run --all-files
uv run pytest
uv run pytest -m privacy
uv run reuse lint
uv run mkdocs build --strict
uv run python scripts/check_docs.py --base origin/main
```

## 3. Commit and PR

- Use Conventional Commits, signed off with `git commit -s`, ending with `Co-Authored-By: Claude <noreply@anthropic.com>`.
- **Ask the user before pushing** or opening the PR.
- `gh pr create`: fill in the PR template checklist, reference the milestone, and end the description with the Claude Code attribution line.

## 4. Version release (after merge)

1. Bump `version` in `pyproject.toml` and `CITATION.cff` (SemVer; the public API is `jura_bot.__all__`).
2. Rename `[Unreleased]` in `CHANGELOG.md` to the version and date, and open a new `[Unreleased]`.
3. Create a signed tag `vX.Y.Z` and push it. The release workflow (phase 7) builds and publishes the package.
