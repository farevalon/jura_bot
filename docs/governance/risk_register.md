# Risk register

Structure follows ISO/IEC 23894 and the NIST AI RMF (Map → Measure → Manage). Reviewed at every minor release and whenever a model or provider changes. A PR that changes `privacy/`, `llm/`, `rag/` or `prompts/` must update this register, the system card or an ADR (CI doc gate, `scripts/check_docs.py`).

**Scales.** Likelihood: Low / Medium / High. Impact: Low / Medium / High / Critical. Residual risk = the rating after the mitigations, as estimated before test evidence exists. It is updated once the linked tests and the pentest have run.

**Owner.** Roles, not people. Each role is assigned to a person in `MAINTAINERS.md` (TODO, phase 0).

| ID | Hazard | Likelihood | Impact | Mitigation | Residual risk | Owner | Linked test / doc |
|---|---|---|---|---|---|---|---|
| R01 | **Personal data leaks to the LLM** (local or OpenRouter) because the pseudonymizer misses an entity | Medium | Critical | Mandatory pseudonymization, cannot be turned off; Presidio + spaCy + custom recognizers (`plugins/de_law`); `PseudonymizationGuard` rejects raw `str` and re-scans the payload, blocking on any hit; OpenRouter with ZDR and `data_collection: deny` | Medium (depends on recall; TODO phase 2) | Privacy maintainer | `tests/privacy/` (golden corpus recall, hypothesis, LLM spy); [dpia.md](dpia.md); [../security/llm_top10.md](../security/llm_top10.md) LLM02 |
| R02 | **Personal data in logs**, error output or crash reports | Medium | High | Structured JSON logs with a filter that drops content fields; key-pattern redaction; error pages without config; audit log is metadata only | Low | Privacy maintainer | `tests/privacy/` log scan; `tests/security/test_secrets.py` |
| R03 | **Cross-user data access** (IDOR, wrong path, shared collection, re-identification with another user's vault) | Low | Critical | `storage/paths.py` as the only path resolver; one Chroma collection and one vault per user; re-identification only with the current user's vault; authZ checks in `Pipeline` | Low | Security maintainer | `tests/security/` (IDOR, isolation); `tests/privacy/` (user B cannot re-identify A's tokens) |
| R04 | **Hallucinated or wrong citations**; claims without a source | High | High | Structured output; quotes verified in code (fuzzy ≥ 0.9, page must match); failed citations dropped and the claim flagged "unbelegt"; one regeneration above a failure threshold; sufficiency check with refusal | Medium | AI/eval maintainer | `tests/unit/` citation verification; `tests/eval/` citation precision/recall, "unbelegt" rate; [../ai/system_card.md](../ai/system_card.md) |
| R05 | **Prompt injection** (direct, or indirect via uploaded documents) leading to system-prompt leakage, ignored instructions, or exfiltration | High | High | Context delimited and marked as untrusted data; LLM never sees originals; re-identification limited to tokens in the user's vault; no tools / no agency; output checks | Medium | Security maintainer | `tests/security/` prompt-injection suite; [../security/llm_top10.md](../security/llm_top10.md) LLM01, LLM07 |
| R06 | **OCR errors** distort text, citations or personal data (an unrecognised name survives pseudonymization) | Medium | High | Per-page OCR fallback (`deu+eng`); OCR path covered by the privacy suite; quote verification against stored text; configurable DPI | Medium | AI/eval maintainer | `tests/privacy/` scanned fixture; datasheet of the OCR fixtures |
| R07 | **Stale or superseded documents** lead to outdated assessments | Medium | High | Metadata "valid as of", version, content hash; new version replaces old chunks; Documents page shows index dates; each assessment records documents and versions used | Medium | Product owner | `tests/unit/` version replacement; [../ai/system_card.md](../ai/system_card.md) |
| R08 | **Key loss** (KEK lost through a Windows reinstall or a lost secret file) makes all vaults unreadable | Medium | High | Recovery-key export on first local run, with the trade-off shown; offline KEK escrow under two-person control in the cloud; backups without the KEK; restore runbook | Low | Operator | [../security/key_management.md](../security/key_management.md) restore runbook; `tests/security/test_secrets.py` |
| R09 | **Key leak** (KEK, OpenRouter key, session secret) | Low | Critical | Secrets as files (Docker secrets, mode 600), never env vars in the cloud; `SecretStr`; gitleaks + GitHub push protection; separate keys with spending limits per environment; 90-day rotation; leaked-key runbook | Low | Operator | [../security/key_management.md](../security/key_management.md); `tests/security/test_secrets.py` |
| R10 | **Model provider retains or trains on data** despite settings (OpenRouter or downstream provider) | Low | High | Only pseudonymized text leaves the VM; provider routing `{data_collection: "deny", zdr: true}`; DPA with OpenRouter; check of the OpenRouter activity log | Low | Privacy maintainer | [dpia.md](dpia.md); TODO (phase 3): test that the provider config is set on every request |
| R11 | **Over-reliance by users** (automation bias): answers copied without checking | High | High | AI notice and disclaimer on every answer; citations with quotes; confidence level; "unbelegt" flags; AI-literacy training; no automated decisions | Medium | Product owner | [../ai-act/transparency.md](../ai-act/transparency.md); [../ai-act/ai_literacy.md](../ai-act/ai_literacy.md) |
| R12 | **Misuse for judicial decisions** (use by or for a court, Annex III no. 8) | Low | Critical | Intended purpose with explicit exclusion; terms of use; notice N6; reclassification triggers | Low | Product owner | [../ai-act/intended_purpose.md](../ai-act/intended_purpose.md); [../ai-act/risk_classification.md](../ai-act/risk_classification.md) |

## Candidates to assess (not yet rated)

- Unbounded consumption / cost (runaway OpenRouter spend, PDF bombs) — partly covered by budgets, spending limits and upload limits.
- Supply-chain compromise of dependencies or models — pip-audit, Dependabot, pinned digests, SBOM.
- Language or jurisdiction bias (German vs English quality gap).
- Embedding-model change makes collections inconsistent — model id stored per collection; a mismatch blocks queries.

## Change history

| Date | Release | Change | By |
|---|---|---|---|
| 2026-12-02 | Unreleased | Initial seed (R01–R12) | Maintainers, Claude |
