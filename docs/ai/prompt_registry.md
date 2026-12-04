# Prompt registry

> **The table of current prompts is generated** at every docs build from the headers of the prompt files in `src/jura_bot/prompts/` (`scripts/code_map.py`, `prompt_registry()`), so it cannot drift. Edit the prompt files, never the table.

## Header format

Every runtime prompt is a plain-text file shipped as package data, starting with a front-matter header:

```
---
id: assessment_system.de
version: 1.2.0          # SemVer: major = output schema/behaviour change, minor = wording w/ effect, patch = typo
date: 2026-12-02
authors: [maintainer, Claude]
models_tested: [qwen3:14b, openrouter/<model>]
eval_report: docs/ai/eval_reports/2026-12-02.md
changelog: "Initial version"
---
```

| Field | Meaning |
|---|---|
| `id` | Stable identifier, `<name>.<lang>` where a prompt is language-specific. Institution overrides use their own id namespace. |
| `version` | SemVer. Major: output schema or behaviour change. Minor: wording change with effect. Patch: typo. |
| `date` | Date of this version. |
| `authors` | Who wrote it (roles or names; AI assistance is named). |
| `models_tested` | Models the eval was run against. |
| `eval_report` | Eval report that covers this version, including the prompt-injection suite. |
| `changelog` | One line describing the change. |

## Rules

- A PR touching `prompts/` must bump the version (CI compares the hash with the version), update the `changelog` line, attach an eval run against the baseline (including the prompt-injection suite) and get CODEOWNERS review. A regression beyond the threshold blocks the PR.
- At runtime, every answer, the usage ledger and the audit log store the prompt id, version and SHA-256 of the prompt text, plus the model id.
- Prompts cannot be edited in the UI. A deployment can only select a released version in its config (rollback, A/B).
- Institutions add their own prompts through a separate override directory with its own id namespace.

## Current prompts

<!-- prompt-registry -->

The SHA-256 covers the whole file, header included; the full hash is stored with every answer in the usage ledger and the audit log.

| id | version | date | SHA-256 | models_tested | eval_report | changelog |
|---|---|---|---|---|---|---|

## Version history

TODO (phase 1): generated.
