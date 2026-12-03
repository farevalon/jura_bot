# Data protection impact assessment (GDPR Art. 35) and TOMs (Art. 32)

> **Requires legal review.** This document provides structure, not legal advice. Status of AI Act harmonised standards/timelines last checked: 2026-12-02.

This is a template prepared by the project. The **controller is the deploying institution** (or the individual user in local mode, if acting for their own practice). It completes the TODO fields, involves its data protection officer (Art. 35(2)) and signs off. Reviewed at every minor release and whenever a model or provider changes.

## 1. Need for a DPIA

| Criterion (Art. 35(3), EDPB guidelines) | Assessment |
|---|---|
| New technologies (LLMs, NER) | Yes |
| Sensitive data or data of a highly personal nature (legal case files; possibly Art. 9/10 data such as health or criminal records) | Likely |
| Data of vulnerable persons (for example parties to proceedings, employees) | Possible |
| Large scale | TODO (institution) |
| Systematic evaluation / automated decisions | No (excluded) |

Conclusion: a DPIA is recommended. TODO (institution): confirm against the national DPIA list of the supervisory authority.

## 2. Description of the processing

| Item | Content |
|---|---|
| Purpose | Document-grounded legal research and drafting of assessments ([../ai-act/intended_purpose.md](../ai-act/intended_purpose.md)) |
| Legal basis | TODO (institution): for example Art. 6(1)(b), (c), (e) or (f); for special categories Art. 9(2)(f); for Art. 10 data, national law. Professional secrecy (for example § 203 StGB) when involving processors |
| Data subjects | Parties, witnesses, counterparties, employees, lawyers and judges named in documents; app users |
| Data categories | Content of uploaded documents (names, addresses, contact data, IBAN, tax and social-security numbers, case numbers, dates of birth, licence plates, free text); user accounts (username, password hash, role); usage ledger (tokens, cost, model, latency); audit log (metadata) |
| Sources | Uploads by users; inquiries typed by users |
| Recipients | Cloud mode: OpenRouter and the downstream model provider (pseudonymized text only). Local mode: none |
| Third-country transfer | Cloud mode: TODO (institution): OpenRouter's location and its downstream providers; transfer mechanism (adequacy decision / EU-US DPF / SCCs) — verify |

## 3. Data flow

1. **Ingest:** validate → extract text (OCR per page if needed) → **pseudonymize** → chunk → embed (Ollama, local or on the VM) → store in the user's vector store. The token↔original mapping goes into the user's encrypted vault. **The original file is discarded after processing** in both modes.
2. **Query:** pseudonymize the inquiry with the user's vault → retrieve → `PseudonymizationGuard` (rejects raw `str`, re-scans and blocks on PII) → LLM (Ollama or OpenRouter) → verify citations → **re-identify** in the user's session only → display.

Pseudonymized data is still personal data (Recital 26), because the vault allows re-identification.

## 4. Necessity and proportionality

| Principle | Measure |
|---|---|
| Data minimisation | Only pseudonymized text reaches the vector store, the LLM and the logs; originals are discarded after ingest; the audit log holds metadata only |
| Purpose limitation | Intended purpose and exclusions; no training on user data; OpenRouter `data_collection: deny` |
| Storage limitation | Retention policy (section 7) |
| Accuracy | Citations verified against the source; documents carry a "valid as of" date and version |
| Transparency | Notices in the UI ([../ai-act/transparency.md](../ai-act/transparency.md)); TODO (institution): privacy notice for data subjects (Art. 13/14; check the Art. 14(5) exceptions) |

## 5. Risks to data subjects

See [risk_register.md](risk_register.md), especially R01 (PII leak to the LLM), R02 (PII in logs), R03 (cross-user access), R09 (key leak) and R10 (provider retention). Rating from the data subjects' perspective: TODO (institution, DPO).

## 6. Technical and organisational measures (Art. 32)

| Area | Measure | Mode | Evidence |
|---|---|---|---|
| Pseudonymization (Art. 32(1)(a)) | Mandatory, cannot be turned off; Presidio + spaCy + custom recognizers; consistent tokens | both | `tests/privacy/`; recall thresholds in [../testing/test_strategy.md](../testing/test_strategy.md) |
| Encryption at rest | Vault: envelope encryption — a KEK wraps one DEK per user, the vault is encrypted with AES-GCM; disk encryption (BitLocker recommended locally, encrypted volume on the VM) | both | [../security/key_management.md](../security/key_management.md); `tests/security/test_secrets.py` |
| Encryption in transit | HTTPS through Caddy; TLS to OpenRouter | cloud | testssl.sh, header checks |
| Confidentiality / access control | App-managed accounts, argon2id password hashes, roles admin/user, lockout, password policy, idle timeout; per-user data isolation | cloud | `tests/security/` (IDOR, lockout, session) |
| Outbound control | `PseudonymizationGuard` around every chat model | both | `tests/privacy/` LLM spy |
| Processor settings | OpenRouter provider routing `{data_collection: "deny", zdr: true}` | cloud | TODO (phase 3) |
| Logging | Content-free JSON logs, redaction filter, metadata-only audit log | both | `tests/privacy/` log scan |
| Secrets | Docker secrets as files, `SecretStr`, gitleaks, rotation | cloud | [../security/key_management.md](../security/key_management.md) |
| Availability / resilience | Backups of the Docker volumes and the local data dir (without the KEK); restore runbook; healthchecks | both | TODO (phase 5) |
| Testing and evaluation of effectiveness (Art. 32(1)(d)) | Privacy suite blocks releases; security tests; ZAP; manual pentest | both | [../security/pentest_reports/](../security/pentest_reports/README.md) |
| Organisational | AI-literacy training; incident log; review cadence; CODEOWNERS review for `privacy/` and `llm/` | both | [../ai-act/ai_literacy.md](../ai-act/ai_literacy.md), [incident_log.md](incident_log.md) |
| No real data in the repo | Synthetic fixtures only (Faker); gitleaks custom rule | dev | CI |

## 7. Retention and deletion

| Data | Location | Retention | Deletion method |
|---|---|---|---|
| Original uploaded file | memory / temp during ingest | Not kept; discarded after processing | Automatic |
| Pseudonymized chunks and embeddings | `DATA_DIR/users/<user_id>/chroma` | TODO (institution) | Per document (new version replaces chunks) or per user |
| Vault (token↔original) | `DATA_DIR/users/<user_id>/vault.db` | Same as the chunks | Delete the user's DEK (crypto-shredding) + delete the files |
| Document metadata | `meta.db` | Same as the chunks | Per user |
| Usage ledger | `users.db` / usage DB | TODO | Retention job (planned) |
| Audit log (metadata) | usage / audit DB | TODO | Retention job (planned) |
| User account | `users.db` | Until deleted by an admin | Admin deletion |
| Backups | institution's backup storage | TODO | Expire; vault contents are unreadable after crypto-shredding |
| OpenRouter / provider | — | Zero data retention (ZDR) required | — (TODO: verify contractually) |

## 8. Data subject rights

| Right | How it is handled |
|---|---|
| Access (Art. 15) | Per-user export of documents' metadata, chunks (re-identified), vault entries and usage — planned (issue: data lifecycle) |
| Rectification (Art. 16) | Upload a corrected document version, which replaces the old chunks |
| Erasure (Art. 17) | Per-user deletion of documents, vectors, vault and usage. **Crypto-shredding:** deleting the user's DEK makes the vault unreadable, also in backups. Deleting a single data subject across documents: TODO (design needed: find all tokens for that person in the vault and delete the affected documents/chunks) |
| Restriction, objection (Art. 18, 21) | TODO (institution) |
| Portability (Art. 20) | Covered by the per-user export where it applies |
| No automated decisions (Art. 22) | Excluded by design |

Note: the data subjects are mostly *third parties named in documents*, not the app users. Requests come to the institution, which locates the data through the vault.

## 9. Processors

| Processor | Role | Data | Safeguards | Status |
|---|---|---|---|---|
| OpenRouter | LLM API router (cloud mode) | Pseudonymized prompts and answers | DPA; ZDR; `data_collection: deny`; separate keys with spending limits per environment | TODO (institution): sign the DPA, verify the sub-processor list and the transfer mechanism |
| Downstream model providers selected via OpenRouter | Inference | Pseudonymized prompts | Only ZDR-capable providers through routing | TODO: list the providers actually used per model card |
| VM / hosting provider | Infrastructure (cloud) | All stored data (encrypted vault; pseudonymized chunks) | Encrypted volume; TODO DPA | TODO (institution) |
| Local mode | — | No processor; Ollama runs on the laptop | — | — |

## 10. Consultation and sign-off

| Step | Who | Date | Result |
|---|---|---|---|
| DPO opinion (Art. 35(2)) | TODO | | |
| Views of data subjects (Art. 35(9)), if appropriate | TODO | | |
| Prior consultation needed (Art. 36)? | TODO | | |
| Controller sign-off | TODO | | |
| Legal review | TODO | | |
