# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Envelope encryption for the vaults (ADR-0009, docs/security/key_management.md).

* The **KEK** (key-encryption key) is one random 256-bit key per installation. It lives
  in the OS keyring locally and in a secret file (mode 0600) in the cloud.
* Each user has a **DEK** (data-encryption key), AES-256-GCM, stored only *wrapped* by
  the KEK in ``DATA_DIR/keys/<user_id>.dek`` (outside the user folder).
* AAD of a wrap = ``jura_bot/dek/v1|<user_id>|<dek_version>``: a wrapped key copied to
  another user fails to unwrap.
* **KEK rotation** adds a wrap under the new KEK to every key file, then stores the new
  KEK, then removes the old wraps. A crash at any point leaves every file readable
  with whichever KEK is current.
* **Crypto-shredding**: deleting a user's key file makes the vault undecryptable.

Key material never appears in ``repr``, logs or exception messages.
"""

from __future__ import annotations

import base64
import json
import os
import re
import secrets
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from jura_bot.storage.paths import USER_ID_PATTERN, DataPaths

KEY_BYTES = 32
_KEK_FORMAT = re.compile(r"^v1:([0-9a-f]{16}):([A-Za-z0-9+/=]{40,48})$")
_FILE_FORMAT = 1


class KeyManagementError(RuntimeError):
    """A key is missing, malformed or does not match (message carries no key material)."""


@dataclass(frozen=True)
class Kek:
    kek_id: str
    key: bytes = field(repr=False)

    @classmethod
    def generate(cls) -> Kek:
        return cls(secrets.token_hex(8), secrets.token_bytes(KEY_BYTES))

    def serialize(self) -> str:
        return f"v1:{self.kek_id}:{base64.b64encode(self.key).decode()}"

    @classmethod
    def parse(cls, value: str) -> Kek:
        match = _KEK_FORMAT.match(value.strip())
        if not match:
            raise KeyManagementError("the master key has an unknown format")
        key = base64.b64decode(match.group(2))
        if len(key) != KEY_BYTES:
            raise KeyManagementError("the master key has the wrong length")
        return cls(match.group(1), key)


@dataclass(frozen=True)
class Dek:
    version: int
    key: bytes = field(repr=False)


class KekProvider(Protocol):
    def load(self) -> Kek | None: ...
    def save(self, kek: Kek) -> None: ...


class InMemoryKekProvider:
    """For tests."""

    def __init__(self, kek: Kek | None = None) -> None:
        self._kek = kek

    def load(self) -> Kek | None:
        return self._kek

    def save(self, kek: Kek) -> None:
        self._kek = kek


class KeyringKekProvider:
    """Local mode: Windows Credential Manager / macOS Keychain / Secret Service."""

    SERVICE = "jura_bot"
    USERNAME = "kek"

    def load(self) -> Kek | None:
        import keyring

        value = keyring.get_password(self.SERVICE, self.USERNAME)
        return Kek.parse(value) if value else None

    def save(self, kek: Kek) -> None:
        import keyring

        keyring.set_password(self.SERVICE, self.USERNAME, kek.serialize())


class FileKekProvider:
    """Cloud mode: a secret file mounted into the container, readable by the owner only."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> Kek | None:
        if not self.path.exists():
            return None
        if os.name == "posix" and self.path.stat().st_mode & 0o077:
            raise KeyManagementError("the master key file must not be readable by group or others")
        return Kek.parse(self.path.read_text(encoding="ascii"))

    def save(self, kek: Kek) -> None:
        _write_private(self.path, kek.serialize())


def _write_private(path: Path, content: str) -> None:
    """Write atomically with owner-only permissions."""
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as fh:
        fh.write(content)
        fh.flush()
        os.fsync(fh.fileno())
    tmp.replace(path)


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def _aad(user_id: str, dek_version: int) -> bytes:
    return f"jura_bot/dek/v1|{user_id}|{dek_version}".encode()


class KeyManager:
    def __init__(self, data: DataPaths, provider: KekProvider) -> None:
        self._data = data
        self._provider = provider

    def _kek(self, *, create: bool) -> Kek:
        kek = self._provider.load()
        if kek is None:
            if not create:
                raise KeyManagementError("no master key is configured")
            kek = Kek.generate()
            self._provider.save(kek)
        return kek

    def _path(self, user_id: str) -> Path:
        return self._data.user(user_id).wrapped_dek  # validates the user id

    def _read(self, user_id: str) -> dict[str, object] | None:
        path = self._path(user_id)
        if not path.exists():
            return None
        record: dict[str, object] = json.loads(path.read_text(encoding="ascii"))
        if record.get("format") != _FILE_FORMAT or record.get("user_id") != user_id:
            raise KeyManagementError("the key file does not belong to this user")
        return record

    def get_dek(self, user_id: str) -> Dek:
        """The user's data key; created (and wrapped) on first use."""
        kek = self._kek(create=True)
        record = self._read(user_id)
        if record is None:
            dek = Dek(1, secrets.token_bytes(KEY_BYTES))
            self._write(user_id, dek, {kek.kek_id: self._wrap(kek, user_id, dek)})
            return dek
        version = int(str(record["dek_version"]))
        wraps = record["wraps"]
        if not isinstance(wraps, dict) or kek.kek_id not in wraps:
            raise KeyManagementError("the key file was not wrapped with the current master key")
        try:
            key = AESGCM(kek.key).decrypt(
                base64.b64decode(wraps[kek.kek_id]["nonce"]),
                base64.b64decode(wraps[kek.kek_id]["ct"]),
                _aad(user_id, version),
            )
        except InvalidTag:
            raise KeyManagementError("the key file failed authentication") from None
        return Dek(version, key)

    @staticmethod
    def _wrap(kek: Kek, user_id: str, dek: Dek) -> dict[str, str]:
        nonce = secrets.token_bytes(12)
        ct = AESGCM(kek.key).encrypt(nonce, dek.key, _aad(user_id, dek.version))
        return {"nonce": _b64(nonce), "ct": _b64(ct)}

    def _write(self, user_id: str, dek: Dek, wraps: dict[str, dict[str, str]]) -> None:
        record = {"format": _FILE_FORMAT, "user_id": user_id, "dek_version": dek.version}
        _write_private(self._path(user_id), json.dumps(record | {"wraps": wraps}, indent=1))

    def users(self) -> list[str]:
        return sorted(
            p.stem for p in self._data.keys_dir.glob("*.dek") if USER_ID_PATTERN.match(p.stem)
        )

    def rotate_kek(self) -> str:
        """Re-wrap every user's DEK under a new KEK; return the new KEK id."""
        old = self._kek(create=False)
        new = Kek.generate()
        deks = {user: self.get_dek(user) for user in self.users()}
        for user, dek in deks.items():  # 1. add the new wrap next to the old one
            self._write(
                user,
                dek,
                {old.kek_id: self._wrap(old, user, dek), new.kek_id: self._wrap(new, user, dek)},
            )
        self._provider.save(new)  # 2. switch
        for user, dek in deks.items():  # 3. drop the old wrap
            self._write(user, dek, {new.kek_id: self._wrap(new, user, dek)})
        return new.kek_id

    def shred_user(self, user_id: str) -> None:
        """Crypto-shredding: without its DEK the user's vault can never be decrypted.

        Backups of ``keys/`` must have short retention, or rotate the KEK afterwards
        (docs/security/key_management.md).
        """
        path = self._path(user_id)
        if path.exists():
            size = path.stat().st_size
            with path.open("r+b") as fh:  # best effort; SSDs may keep old blocks
                fh.write(secrets.token_bytes(size))
                fh.flush()
                os.fsync(fh.fileno())
            path.unlink()

    def export_recovery_key(self) -> str:
        """The KEK in its text form, for offline safekeeping (local mode)."""
        return self._kek(create=False).serialize()
