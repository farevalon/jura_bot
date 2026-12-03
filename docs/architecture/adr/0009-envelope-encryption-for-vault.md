# 0009 – Envelope encryption for the vault

## Status

Accepted

## Date

2026-12-02

## Context

The vault maps tokens to the original personal data, which makes it the most sensitive store. Keys must be rotatable, per-user erasure must work even for backups, and keys must be kept apart from the data.

## Decision

- A **KEK** (key encryption key) wraps a separate **DEK** (data encryption key) for each user. The DEKs encrypt the vault with **AES-GCM**.
- Where the KEK is kept:
  - Locally: Windows Credential Manager (DPAPI) through `keyring`, generated on first run.
  - In the cloud: a Docker secret file (the deployment config may be SOPS + age encrypted), or OpenBao/KMS if the institution has one.
- Rotation only re-wraps the DEKs (`jura-bot keys rotate`).
- Deleting a user's DEK is **crypto-shredding**.
- Backups never contain the KEK. A recovery copy is held offline, in a password manager or in an escrow under two-person control. Locally, the first run offers to export a recovery key.

## Consequences

- Rotation is cheap, and erasure is GDPR-friendly, including in backups.
- Losing the KEK without a recovery copy means losing the data. This trade-off is shown to the user.
- Tests cover it: a rotated KEK still decrypts every vault, a shredded vault cannot be decrypted, and secrets never appear in logs.

## Alternatives considered

- A single Fernet key for all vaults – no per-user shredding, and rotation re-encrypts everything. It appeared in an early draft of the design and was superseded.
- The key in an environment variable – leaks through `docker inspect`, `/proc` and crash reports.

## Links

- [Initial design](../../design/0001-initial-design.md)
- [ADR-0004](0004-pseudonymize-before-embedding-and-llm.md)
- Planned: `docs/security/key_management.md`
