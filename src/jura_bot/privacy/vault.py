# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Per-user vault: token <-> original value (ADR-0009, docs/architecture/data_model.md).

* Originals are stored only as AES-256-GCM ciphertext under a subkey of the user's DEK.
* ``lookup_hash`` = HMAC-SHA256 under a *separate* HKDF subkey over
  ``entity_type`` + the normalised original, so the same person always gets the same
  token without decrypting anything, and the hash alone reveals nothing.
* AAD = ``user_id | token | key_version``: a row copied into another user's vault or
  onto another token does not decrypt.
* :meth:`Vault.reidentify` replaces only bracketed tokens that exist in **this** vault.
"""

from __future__ import annotations

import hmac
import os
import re
import secrets
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from hashlib import sha256
from sqlite3 import Connection

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from jura_bot.privacy.keys import KeyManager
from jura_bot.privacy.types import PrivacyViolationError
from jura_bot.storage.db import connect
from jura_bot.storage.paths import UserPaths

TOKEN_TYPE = re.compile(r"^[A-Z][A-Z0-9_]{0,30}$")
TOKEN_IN_TEXT = re.compile(r"\[([A-Z][A-Z0-9_]{0,30}_\d{1,6})\]")


def normalise(value: str) -> str:
    """Case-, width- and whitespace-insensitive form used for the lookup hash."""
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def _subkey(dek: bytes, purpose: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=purpose).derive(dek)


class Vault:
    def __init__(self, paths: UserPaths, keys: KeyManager) -> None:
        self._paths = paths
        self._user = paths.user_id
        dek = keys.get_dek(self._user)
        self._version = dek.version
        self._enc = AESGCM(_subkey(dek.key, b"jura_bot/vault/encrypt/v1"))
        self._mac = _subkey(dek.key, b"jura_bot/vault/lookup/v1")
        self._known: list[tuple[str, str, str]] | None = None

    def __repr__(self) -> str:
        return f"Vault(user_id={self._user!r})"

    @contextmanager
    def _db(self) -> Iterator[Connection]:
        path = self._paths.vault_db
        new = not path.exists()
        with connect(path, "vault") as conn:
            if new and os.name == "posix":
                path.chmod(0o600)
            yield conn

    def _lookup(self, entity_type: str, original: str) -> bytes:
        message = f"{entity_type}\x1f{normalise(original)}".encode()
        return hmac.new(self._mac, message, sha256).digest()

    def _aad(self, label: str, version: int) -> bytes:
        return f"jura_bot/vault/v1|{self._user}|{label}|{version}".encode()

    def _encrypt(self, label: str, value: str) -> tuple[bytes, bytes]:
        nonce = secrets.token_bytes(12)
        return nonce, self._enc.encrypt(nonce, value.encode(), self._aad(label, self._version))

    def _decrypt(self, label: str, nonce: bytes, ciphertext: bytes, version: int) -> str:
        try:
            return self._enc.decrypt(nonce, ciphertext, self._aad(label, version)).decode()
        except InvalidTag:
            raise PrivacyViolationError("a vault entry failed authentication") from None

    def token_for(self, entity_type: str, original: str) -> str:
        """The token (without brackets, e.g. ``PERSON_3``) for an original value."""
        if not TOKEN_TYPE.match(entity_type):
            raise ValueError("entity type must be an upper-case identifier")
        lookup = self._lookup(entity_type, original)
        with self._db() as conn:
            row = conn.execute(
                "SELECT token FROM vault_entries WHERE lookup_hash = ?", (lookup,)
            ).fetchone()
            if row:
                return str(row[0])
            conn.execute("BEGIN IMMEDIATE")
            try:
                row = conn.execute(
                    "SELECT token FROM vault_entries WHERE lookup_hash = ?", (lookup,)
                ).fetchone()
                if row:  # another process won the race
                    conn.execute("COMMIT")
                    return str(row[0])
                conn.execute(
                    "INSERT INTO token_counters VALUES (?, 1) ON CONFLICT(entity_type) "
                    "DO UPDATE SET last_number = last_number + 1",
                    (entity_type,),
                )
                (number,) = conn.execute(
                    "SELECT last_number FROM token_counters WHERE entity_type = ?", (entity_type,)
                ).fetchone()
                token = f"{entity_type}_{number}"
                nonce, ct = self._encrypt(token, original)
                conn.execute(
                    "INSERT INTO vault_entries VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (token, entity_type, lookup, nonce, ct, self._version, _now()),
                )
                conn.execute("COMMIT")
            except BaseException:
                conn.execute("ROLLBACK")
                raise
        if self._known is not None:
            self._known.append((token, entity_type, original))
        return token

    def reveal(self, token: str) -> str | None:
        with self._db() as conn:
            row = conn.execute(
                "SELECT nonce, ciphertext, key_version FROM vault_entries WHERE token = ?",
                (token,),
            ).fetchone()
        return None if row is None else self._decrypt(token, row[0], row[1], row[2])

    def reidentify(self, text: str) -> str:
        """Replace ``[TOKEN_n]`` with originals; unknown tokens stay as they are."""
        originals: dict[str, str | None] = {}

        def replace(match: re.Match[str]) -> str:
            token = match.group(1)
            if token not in originals:
                originals[token] = self.reveal(token)
            original = originals[token]
            return match.group(0) if original is None else original

        return TOKEN_IN_TEXT.sub(replace, text)

    def known_terms(self) -> list[tuple[str, str, str]]:
        """``(token, entity_type, original)`` for document-level propagation; cached."""
        if self._known is None:
            with self._db() as conn:
                rows = conn.execute(
                    "SELECT token, entity_type, nonce, ciphertext, key_version FROM vault_entries"
                ).fetchall()
            self._known = [(t, e, self._decrypt(t, n, c, v)) for t, e, n, c, v in rows]
        return list(self._known)

    def add_always(self, entity_type: str, term: str) -> None:
        """A term the user always wants pseudonymized (names the detectors miss)."""
        if not TOKEN_TYPE.match(entity_type) or not term.strip():
            raise ValueError("invalid always-pseudonymize entry")
        lookup = self._lookup(entity_type, term)
        nonce, ct = self._encrypt(f"always:{lookup.hex()}", term.strip())
        with self._db() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO always_pseudonymize VALUES (?, ?, ?, ?, ?, ?)",
                (lookup, entity_type, nonce, ct, self._version, _now()),
            )

    def remove_always(self, entity_type: str, term: str) -> None:
        with self._db() as conn:
            conn.execute(
                "DELETE FROM always_pseudonymize WHERE lookup_hash = ?",
                (self._lookup(entity_type, term),),
            )

    def always_terms(self) -> list[tuple[str, str]]:
        with self._db() as conn:
            rows = conn.execute(
                "SELECT lookup_hash, entity_type, nonce, ciphertext, key_version "
                "FROM always_pseudonymize"
            ).fetchall()
        return [(e, self._decrypt(f"always:{h.hex()}", n, c, v)) for h, e, n, c, v in rows]


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")
