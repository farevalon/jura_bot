---
name: pseudonymization-check
description: Checklist to run whenever a change touches ingestion, privacy, llm, rag, prompts, storage or logging in jura_bot - verifies the mandatory-pseudonymization invariant (no original personal data reaches an LLM, the vector store or logs).
---

# Pseudonymization check

**Invariant** (REQ-PRIV-001/002, ADR-0003/0004): in **both** local and cloud mode, only pseudonymized text (`PseudonymizedText`) may reach:
- any chat model;
- the embedding model and the vector store;
- logs and the audit log.

Re-identification happens only after the LLM step, and only with the owning user's vault.

## Steps

1. **Trace the data flow** of the change, from upload or question all the way to LLM, store or log. Every path into `llm/`, `indexing/` or a logger must carry `PseudonymizedText`, never `str`.
2. **No bypass.** Pseudonymization must not be removable in any mode. There must be no flags, environment variables or config options that skip it.
3. **The guard stays in place.** `llm/guard.py` must still wrap every chat model, including any new provider or plugin.
4. **Logging.** No document text, question, answer, vault entry or file name may be logged. Only metadata (ids, counts, timings) is allowed.
5. **Run the tests:**
   ```sh
   uv run pytest -m privacy
   uv run pytest -m security
   ```
   Both must pass, with zero leaks.
6. **Fixtures.** New fixtures are synthetic only (Faker). There must never be real case data.
7. **Docs.** Update `docs/governance/risk_register.md` or `docs/ai/system_card.md`, or add an ADR, so the CI doc gate passes. Update the DPIA if a data flow changed.

Report each step as pass or fail, with evidence (file:line, test output).
