# OWASP ASVS Level 2 checklist

Baseline: **OWASP ASVS 5.0.0, Level 2** (TODO: verify the chapter numbering against the published version before the pentest). Tracked at chapter level now; broken down per requirement in phase 5, before the manual pentest. Findings and fix status go to [pentest_reports/](pentest_reports/README.md).

Status values: `planned` · `in progress` · `done` · `n/a` (with reason).
Mode: L = local, C = cloud.

| Chapter | Topic | Relevance to Jura Bot | Mode | Status | Target phase | Evidence (planned) |
|---|---|---|---|---|---|---|
| V1 | Encoding and sanitization | LLM output and document text rendered in Streamlit; no raw HTML | L, C | planned | 1 | `tests/security/`; [llm_top10.md](llm_top10.md) LLM05 |
| V2 | Validation and business logic | Upload limits; budget limits; relevance threshold | L, C | planned | 1, 3 | upload tests; usage tests |
| V3 | Web frontend security | CSP, frame protection, cookies via Caddy and Streamlit config | C | planned | 5 | header test (`curl`), ZAP baseline |
| V4 | API and web service | No public API besides Streamlit; health endpoint only | C | planned | 5 | ZAP |
| V5 | File handling | Magic bytes, size/page limits, path traversal, PDF bombs, originals discarded | L, C | planned | 1 | `tests/security/` upload tests |
| V6 | Authentication | argon2id, lockout, password policy, forced change of the bootstrap password | C | planned | 4 | `tests/security/` auth tests |
| V7 | Session management | Signed sessions, idle timeout, logout | C | planned | 4 | session timeout test |
| V8 | Authorization | Roles admin/user; per-user isolation (IDOR) | C | planned | 4 | IDOR and admin-page tests |
| V9 | Self-contained tokens | Only if sessions use signed tokens | C | planned | 4 | TODO: decide n/a or applicable |
| V10 | OAuth and OIDC | Not used (app-managed accounts) | — | n/a | — | — |
| V11 | Cryptography | Envelope encryption (KEK/DEK, AES-GCM), argon2id, CSPRNG | L, C | planned | 1, 4 | `tests/security/test_secrets.py`; [key_management.md](key_management.md) |
| V12 | Secure communication | TLS via Caddy; TLS to OpenRouter | C | planned | 5 | testssl.sh |
| V13 | Configuration | Secrets as files, no secrets in env/logs/errors, hardened containers, dependency scanning | L, C | planned | 0, 5 | gitleaks, pip-audit, trivy, startup checks |
| V14 | Data protection | Pseudonymization, metadata-only logs, retention and deletion, crypto-shredding | L, C | planned | 1, 4 | `tests/privacy/`; [../governance/dpia.md](../governance/dpia.md) |
| V15 | Secure coding and architecture | Typed interfaces, dependency injection, SBOM, pinned dependencies, ruff `S`, bandit | L, C | planned | 0 | CI |
| V16 | Security logging and error handling | Audit log (metadata), redaction filter, generic error pages | L, C | planned | 1, 5 | log-scan tests |
| V17 | WebRTC | Not used | — | n/a | — | — |
