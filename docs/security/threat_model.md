# Threat model (STRIDE)

Scope: both deployments (local laptop, cloud VM). Assets: original personal data in documents, the vault (token↔original), pseudonymized chunks, user accounts, secrets (see [key_management.md](key_management.md)), the system prompt, availability and budget.

**Trust boundaries**
- TB1 Browser ↔ Caddy (internet, cloud) / browser ↔ `127.0.0.1` (local)
- TB2 App ↔ LLM provider: OpenRouter (internet) or local Ollama. **Only tokens cross TB2** (enforced by `PseudonymizationGuard`).
- TB3 Uploaded document content ↔ the app (untrusted input, also for the LLM)
- TB4 User A ↔ user B data (per-user directories, collections and vaults)
- TB5 Host ↔ containers / secrets

STRIDE: **S**poofing, **T**ampering, **R**epudiation, **I**nformation disclosure, **D**enial of service, **E**levation of privilege. Status: mitigations are planned unless marked **(implemented, PR 1a)**. Tests are in `tests/security/` and `tests/privacy/` unless noted.

## Upload

| | Threat | Mitigation |
|---|---|---|
| S | Unauthenticated upload (cloud) | Login gate before every page |
| T | Path-traversal file names; wrong type disguised by extension | File name never used as a path (`storage/paths.py` only); magic-byte check |
| R | User denies uploading a document | Audit log: user, time, document id and hash (metadata) |
| I | Upload stored in clear | Originals discarded after processing; never written to logs |
| D | Oversized files, PDF bombs, very many pages | Implemented (PR 1b): size limit `JURA_MAX_UPLOAD_MB` (default 50), page limit `JURA_MAX_PAGES` (default 1000) checked before text extraction, magic bytes, encrypted PDFs refused; `tests/security/test_upload_and_store.py` |
| E | Malformed PDF exploits the parser | Maintained parsers (pypdf, pypdfium2); pip-audit; malformed-PDF tests |

## Ingestion / OCR

| | Threat | Mitigation |
|---|---|---|
| T | Indirect prompt injection hidden in document text (visible, white text, OCR'd image) | Context delimited and marked untrusted; injection suite with documents |
| I | OCR misreads a name, so it escapes pseudonymization | OCR text goes through the same pseudonymizer as the text layer; OCR pages are counted per document; OCR path in the evaluation suite (PR 1d); guard re-scan before the LLM (risk R16) |
| D | OCR on huge scans exhausts CPU/RAM | Page limit; configurable DPI; background ingestion |
| E | Tesseract / PDFium vulnerability | Pinned versions; trivy image scan |

## Pseudonymizer / vault

| | Threat | Mitigation |
|---|---|---|
| S | Re-identification using another user's vault | Re-identification only with the current user's vault and only for tokens in it; per-user DEK **(implemented, PR 1a)** |
| T | Tampering with the vault file; rows copied between users or tokens | AES-256-GCM with AAD = user, token, key version; key files bound to their user by AAD **(implemented, PR 1a)** |
| I | Pseudonymizer misses entities (recall); vault stolen | Recall thresholds that block releases (PR 1d); layered detection and propagation (ADR-0019), guard re-scan, envelope encryption, HMAC lookup under a separate subkey, wrapped keys outside the data folder **(implemented, PR 1a)**; KEK not in backups |
| D | Vault unreadable after key loss | Recovery key / escrow, restore runbook |
| E | Bypassing pseudonymization through an API path | `PseudonymizedText` frozen type; vector store only accepts `PseudonymizedText`; guard rejects raw `str` |

## Vector store (Chroma)

| | Threat | Mitigation |
|---|---|---|
| T | Poisoned documents steer retrieval | Per-user collections (a user can only poison their own); citations verified against stored chunks |
| I | Cross-user retrieval; embeddings inverted to recover text | One collection per user; only pseudonymized text is embedded |
| D | Index corruption, embedding-model mismatch | Model id stored per collection, a mismatch blocks queries; re-index command; backups |

## LLM guard / provider

| | Threat | Mitigation |
|---|---|---|
| S | Requests to an impostor endpoint | Fixed base URL in config; TLS |
| T | Direct/indirect prompt injection changes behaviour | Untrusted-data delimiters; no tools or agency; output checks; grounded answers with verified citations |
| R | Unclear which model/prompt produced an answer | Model id, prompt id, version and SHA-256 stored with each answer, in the audit log and the usage ledger |
| I | PII sent to the provider; provider retains data; system prompt leaks | Guard re-scan blocks PII; ZDR + `data_collection: deny`; system prompt contains no secrets; leakage tests |
| D | Provider outage; runaway cost | Clear error; per-user budgets; spending limit per key |
| E | Model output treated as code/HTML | Output rendered as text/Markdown without raw HTML (TODO phase 1: confirm Streamlit settings); structured output validated with Pydantic |

## Auth / session (cloud)

| | Threat | Mitigation |
|---|---|---|
| S | Credential stuffing, brute force | argon2id; lockout; password policy; Caddy rate limit on the login path; fail2ban notes |
| T | Session tampering | Signed sessions (session secret as Docker secret) |
| R | Disputed admin actions | Audit log of admin actions (metadata) |
| I | User enumeration; password hashes leaked | Uniform error messages (TODO phase 4); argon2id |
| D | Lockout abused to lock out others | TODO (phase 4): lockout design (time-based) |
| E | Normal user reaches admin pages; IDOR | Role checks on every admin page and in `Pipeline`; IDOR tests |

## Reverse proxy (Caddy)

| | Threat | Mitigation |
|---|---|---|
| S | Man-in-the-middle | HTTPS only, HSTS; automatic certificates |
| T | Header injection / clickjacking | Security headers (CSP, X-Frame-Options/frame-ancestors, etc.), verified by a test |
| I | Weak TLS; internal ports exposed | testssl.sh; only 443 (and 80 for redirect/ACME) exposed; app and Ollama on the internal Docker network |
| D | Flooding | Rate limiting; TODO (phase 5): limits for upload size at the proxy |
| E | Caddy compromise | Pinned image; trivy; `caddy_data` volume mode 700 |

## Local launcher (Windows)

| | Threat | Mitigation |
|---|---|---|
| S | Another local process or LAN host connects to the app | Bind to `127.0.0.1` only |
| I | The app itself reaches the internet (library downloads or telemetry, tracing switched on by the environment, a remote Ollama URL, an Ollama cloud model) | Local mode connects only to loopback **(implemented, ADR-0024)**: settings refuse remote Ollama URLs and cloud models; offline suffix list; no runtime model downloads; tracing off for every call; `tests/security/test_local_offline.py` (risk R20) |
| T | Installer or launcher replaced | TODO (phase 6): code signing of the installer; installation in a per-user or protected directory |
| I | Data readable by other Windows users or after theft | Data under `%LOCALAPPDATA%/jura_bot`; KEK in Credential Manager (DPAPI); BitLocker recommended (`jura-bot doctor` warns) |
| D | Port already in use; Ollama not running | `jura-bot doctor` checks; clear messages |
| E | DLL / script hijacking from a writable directory | TODO (phase 6): review install paths and permissions |

## Review

Update at each phase that changes a component, and before the pentest (phase 5). Findings link to [../governance/risk_register.md](../governance/risk_register.md).
