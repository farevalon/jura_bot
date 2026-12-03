# Security Policy

jura_bot processes sensitive legal documents. We take security and privacy reports seriously.

## Reporting a vulnerability

**Do not open a public issue.** Report it privately through GitHub's **[private vulnerability reporting](https://github.com/farevalon/jura_bot/security/advisories/new)**.

Please include:

- the affected version or commit, and the deployment mode (local or cloud);
- steps to reproduce, or a proof of concept, **using synthetic data only**;
- the impact you expect, for example a personal-data leak, cross-user access, prompt injection or authentication bypass.

We aim to acknowledge reports within **5 working days** and to agree a disclosure timeline with you, normally at most **90 days**.

## Scope

In scope:

- **Privacy:** any path where original personal data reaches an LLM, the vector store, logs or another user. Pseudonymization bypasses count here.
- **Prompt injection:** an injection that exfiltrates data, leaks the system prompt or defeats citation verification.
- **Authentication, session handling and per-user isolation:** IDOR and similar access-control flaws.
- **File processing:** upload handling, PDF parsing and OCR, including malicious files.
- **Secrets and keys:** handling of the vault keys (KEK/DEK), API keys and session secrets.
- **The shipped deployment configuration:** Dockerfile, Compose and Caddyfile.

Out of scope: vulnerabilities in third-party services (report those to the vendor), social engineering, and denial of service through excessive traffic.

## Supported versions

Until 1.0.0, only the latest release receives security fixes.

## Hardening references

- [docs/security/threat_model.md](docs/security/threat_model.md)
- [docs/security/key_management.md](docs/security/key_management.md)
- [docs/security/asvs_checklist.md](docs/security/asvs_checklist.md)
- [docs/security/llm_top10.md](docs/security/llm_top10.md)
