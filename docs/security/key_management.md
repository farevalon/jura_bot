# Secrets and key management

Decision record: [ADR 0009 – envelope encryption for the vault](../architecture/adr/0009-envelope-encryption-for-vault.md). Implementation: `src/jura_bot/privacy/keys.py` and `privacy/vault.py`. Tests: `tests/security/test_keys_vault.py`.

## Inventory of secrets

| Secret | Used for | Local (laptop) | Cloud (VM) |
|---|---|---|---|
| Vault master key (KEK) | wraps the per-user data keys | Windows Credential Manager (DPAPI) through `keyring`, generated on first run | Docker secret file, or OpenBao/KMS if the institution has one |
| Per-user data keys (DEK) | encrypt that user's vault (AES-256-GCM, through HKDF subkeys) | `DATA_DIR/keys/<user_id>.dek`, wrapped by the KEK, **outside** the user's data folder | same, on the data volume but in `keys/` |
| Session signing secret | signs login sessions | not needed (no login) | Docker secret |
| `OPENROUTER_API_KEY` | LLM calls | not used | Docker secret |
| Admin bootstrap password | first login only | not used | one-time value; a password change is forced at first login |
| TLS certificates | HTTPS | not used | managed by Caddy in the `caddy_data` volume (mode 700) |
| PyPI / CI credentials | releases | not used | none long-lived: PyPI trusted publishing (OIDC); GitHub Environments with required reviewers |

## Rules

1. **Never in git.** Only `.env.example` and `secrets.example/` are committed. gitleaks runs in pre-commit and CI; GitHub secret scanning has push protection on.
2. **Files, not environment variables, in the cloud.** Docker Compose `secrets:` are mounted read-only at `/run/secrets/*`, and settings read `*_FILE` paths. Environment variables leak through `docker inspect`, `/proc` and crash reports. On the host the files belong to root with mode 600 in `/etc/jura_bot/secrets/`. The deployment config may be kept encrypted with **SOPS + age**.
3. **Envelope encryption for the vault.** The KEK wraps a separate DEK per user; the vault is encrypted with AES-GCM under the DEK. KEK rotation only re-wraps the DEKs (`jura-bot keys rotate`). Deleting a user's DEK is **crypto-shredding**: that user's vault becomes unreadable, in data backups too, **provided `keys/` is not in the same backup** (see rule 4).
   - KEK text format: `v1:<16 hex id>:<base64 of 32 bytes>`.
   - Wrapped-key file: JSON with `format`, `user_id`, `dek_version` and one wrap per KEK id; the AAD binds `user_id` and `dek_version`, so a key file copied to another user does not unwrap.
   - Vault values: AES-256-GCM under an HKDF subkey of the DEK; the lookup hash is an HMAC under a second subkey; the AAD binds user, token and key version.
4. **Keep keys apart from backups.** Data backups never contain the KEK. Back up `DATA_DIR/keys/` **separately, with short retention** (for example 30 days): a shredded user stays recoverable only until the last key backup holding their DEK expires. If that is not possible, rotate the KEK after shredding (R2) and destroy the old KEK, which makes every older key backup useless. A recovery copy of the KEK is held offline, in the institution's password manager or in a sealed escrow under two-person control. Locally, the first run offers to "export a recovery key" to a place the user chooses; without it, data is lost if Windows is reinstalled, and this trade-off is shown to the user.
5. **Least privilege and limits.** Separate OpenRouter keys for dev, staging, prod and eval, each with a spending limit set in OpenRouter. Keys are rotated every 90 days, when staff change, and immediately if a leak is suspected.
6. **Secrets in memory and logs.** Key objects (`Kek`, `Dek`) hide their bytes from `repr`; other secrets are pydantic `SecretStr`. Error messages of the key and vault code never contain key material or vault values. The log filter redacts key patterns. Error pages show no configuration.
7. **Passwords:** argon2id (`argon2-cffi`, OWASP parameters).
8. **Disk encryption:** BitLocker recommended on laptops (`jura-bot doctor` warns if it is off); an encrypted volume on the VM.
9. **Startup checks:** startup fails with a clear message if a secret file is missing or world-readable.

## Runbooks

Command names other than `jura-bot keys rotate` and `jura-bot doctor` are TODO until the CLI exists (phase 1/4). The steps are fixed; the exact commands are filled in then.

### R1 — Generation and first setup

**Local**
1. First start: the app generates a random KEK and stores it in Windows Credential Manager via `keyring`.
2. The app offers "Export recovery key". The user stores it outside the laptop (password manager or printout in a safe place). The dialog explains that without it, data is lost if Windows is reinstalled.
3. `jura-bot doctor` checks that the KEK is readable and warns if BitLocker is off.

**Cloud**
1. On the host: `install -d -m 700 -o root /etc/jura_bot/secrets`.
2. Generate the KEK in its text format and write it to its own file, mode 600, owner root (the app refuses a file readable by group or others):
   `umask 077 && printf 'v1:%s:%s
' "$(openssl rand -hex 8)" "$(openssl rand -base64 32)" > /etc/jura_bot/secrets/kek`
   Generate the session secret the same way (phase 4).
3. Create an OpenRouter key for **prod** with a spending limit, and write it to its own file.
4. Set a one-time admin bootstrap password file.
5. Reference the files under `secrets:` in `docker-compose.yml`; the settings read `*_FILE`.
6. Store a recovery copy of the KEK offline under two-person control (escrow). Record who holds it and when — not the value.
7. Start; log in as admin; the password change is forced; delete the bootstrap password file.
8. Optional: encrypt the deployment config with SOPS + age.

### R2 — Rotate the KEK

1. Take a backup (data only; the KEK is not in it).
2. Generate the new KEK (as in R1).
3. Run `jura-bot keys rotate` (`KeyManager.rotate_kek()`): every key file first gets a second wrap under the new KEK, then the new KEK is stored, then the old wraps are removed. A crash at any point leaves every file readable with whichever KEK is current. The vault data itself is not re-encrypted.
4. Verify: every vault decrypts (covered by `tests/security/test_keys_vault.py::test_kek_rotation_keeps_vaults_readable`).
5. Replace the escrowed recovery copy; destroy the old KEK after a defined grace period (TODO: length).
6. Note the rotation (date, who; no values) in the operations log.

### R3 — Rotate the OpenRouter key

1. In OpenRouter, create a new key for the environment, with the same spending limit.
2. Replace the secret file; restart the app container.
3. Check one request in the OpenRouter activity log.
4. Revoke the old key in OpenRouter.
5. Interval: every 90 days, when staff change, immediately on suspicion of a leak.

### R4 — Rotate the session signing secret

1. Generate a new secret and replace the file.
2. Restart the app. All existing sessions become invalid, so users must log in again. Announce this beforehand if possible.

### R5 — Leaked key

1. **Revoke** the leaked key at its source (OpenRouter key: revoke in OpenRouter; session secret: replace; KEK: see below).
2. **Rotate** (R2–R4).
3. **Check** the OpenRouter activity log for requests that were not yours, and the spend. Check the app's audit log for unusual logins.
4. **If the KEK leaked:** the attacker could decrypt the DEKs, if they also have the data. Rotate the KEK, then re-encrypt each vault under a new DEK (TODO: command), and treat it as a possible personal-data breach (GDPR Art. 33, 72 hours; the controller decides).
5. If the leak came through git: rotate first, then clean the history; note that GitHub push protection should have blocked it and find out why.
6. **Record** the incident in [../governance/incident_log.md](../governance/incident_log.md) (category `secret`, metadata only).

### R6 — Restore from backup with the escrowed key

1. Provision the host / reinstall the laptop; install the same or a compatible Jura Bot version (migrations run automatically after a backup).
2. Restore the data backup (Docker volumes or `%LOCALAPPDATA%/jura_bot`).
3. Retrieve the escrowed KEK (two-person control in the cloud; the recovery key locally) and install it: cloud — as the secret file; local — import into Windows Credential Manager (TODO: CLI command).
4. Run `jura-bot doctor`, then verify that the vaults decrypt.
5. Users whose DEK was crypto-shredded stay unreadable. This is intended.
6. Record the restore (date, who, backup id).
