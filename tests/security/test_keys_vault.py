# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Envelope encryption and vault guarantees (ADR-0009). Synthetic values only."""

import json
import os
import sqlite3
from pathlib import Path

import pytest

from jura_bot.privacy.keys import (
    FileKekProvider,
    InMemoryKekProvider,
    Kek,
    KeyManagementError,
    KeyManager,
)
from jura_bot.privacy.types import PrivacyViolationError
from jura_bot.privacy.vault import Vault
from jura_bot.storage.paths import DataPaths

pytestmark = [pytest.mark.security, pytest.mark.req("REQ-SEC-004")]

NAME = "Erika Mustermann"


@pytest.fixture
def data(tmp_path: Path) -> DataPaths:
    return DataPaths(tmp_path / "data")


@pytest.fixture
def keys(data: DataPaths) -> KeyManager:
    return KeyManager(data, InMemoryKekProvider())


def test_tokens_are_consistent_and_reidentifiable(data: DataPaths, keys: KeyManager) -> None:
    vault = Vault(data.user("alice"), keys)
    token = vault.token_for("PERSON", NAME)
    assert token == "PERSON_1"
    assert vault.token_for("PERSON", "  erika   MUSTERMANN ") == token  # normalised lookup
    assert vault.token_for("PERSON", "Max Mustermann") == "PERSON_2"
    assert vault.token_for("ORG", NAME) == "ORG_1"  # type is part of the lookup
    assert vault.reidentify(f"[{token}] gegen [PERSON_2], [PERSON_9]") == (
        f"{NAME} gegen Max Mustermann, [PERSON_9]"
    )


def test_originals_are_not_stored_in_clear(data: DataPaths, keys: KeyManager) -> None:
    vault = Vault(data.user("alice"), keys)
    vault.token_for("PERSON", NAME)
    vault.add_always("PERSON", "Lieschen Müller")
    raw = data.user("alice").vault_db.read_bytes()
    for wal in data.user("alice").root.glob("vault.db-*"):
        raw += wal.read_bytes()
    assert b"Mustermann" not in raw
    assert "Müller".encode() not in raw
    assert "Mustermann" not in repr(vault)


@pytest.mark.req("REQ-PRIV-003")
def test_other_user_cannot_reidentify(data: DataPaths, keys: KeyManager) -> None:
    alice = Vault(data.user("alice"), keys)
    bob = Vault(data.user("bob"), keys)
    token = alice.token_for("PERSON", NAME)
    assert bob.reidentify(f"[{token}]") == f"[{token}]"


@pytest.mark.req("REQ-PRIV-003")
def test_row_copied_to_another_vault_or_token_fails(data: DataPaths, keys: KeyManager) -> None:
    alice = Vault(data.user("alice"), keys)
    alice.token_for("PERSON", NAME)
    alice.token_for("PERSON", "Max Mustermann")
    row = _row(data, "alice", "PERSON_1")
    # same token in Bob's vault: Bob's key and AAD differ
    bob = Vault(data.user("bob"), keys)
    bob.token_for("PERSON", "Hans Beispiel")
    _set(data, "bob", "PERSON_1", row)
    with pytest.raises(PrivacyViolationError):
        bob.reveal("PERSON_1")
    # swap ciphertexts between two of Alice's tokens: AAD binds the token
    _set(data, "alice", "PERSON_2", row)
    with pytest.raises(PrivacyViolationError):
        alice.reveal("PERSON_2")


def test_kek_rotation_keeps_vaults_readable(data: DataPaths) -> None:
    provider = InMemoryKekProvider()
    keys = KeyManager(data, provider)
    Vault(data.user("alice"), keys).token_for("PERSON", NAME)
    old = provider.load()
    new_id = keys.rotate_kek()
    assert old is not None and new_id != old.kek_id
    wraps = json.loads(data.user("alice").wrapped_dek.read_text())["wraps"]
    assert list(wraps) == [new_id]
    assert Vault(data.user("alice"), keys).reveal("PERSON_1") == NAME
    # the old KEK no longer opens anything
    with pytest.raises(KeyManagementError):
        KeyManager(data, InMemoryKekProvider(old)).get_dek("alice")


def test_wrong_kek_and_swapped_key_files_fail(data: DataPaths, keys: KeyManager) -> None:
    keys.get_dek("alice")
    keys.get_dek("bob")
    stranger = KeyManager(data, InMemoryKekProvider(Kek.generate()))
    with pytest.raises(KeyManagementError):
        stranger.get_dek("alice")
    alice_file = data.user("alice").wrapped_dek
    record = json.loads(alice_file.read_text())
    record["user_id"] = "bob"
    data.user("bob").wrapped_dek.write_text(json.dumps(record))
    with pytest.raises(KeyManagementError):  # AAD binds the user id
        keys.get_dek("bob")


@pytest.mark.req("REQ-PRIV-003")
def test_shredding_makes_the_vault_unreadable(data: DataPaths, keys: KeyManager) -> None:
    Vault(data.user("alice"), keys).token_for("PERSON", NAME)
    backup = data.user("alice").vault_db.read_bytes()
    keys.shred_user("alice")
    assert not data.user("alice").wrapped_dek.exists()
    data.user("alice").vault_db.write_bytes(backup)  # restored data backup without keys/
    with pytest.raises(PrivacyViolationError):
        Vault(data.user("alice"), keys).reveal("PERSON_1")


def test_secrets_never_in_repr(data: DataPaths, keys: KeyManager) -> None:
    kek = Kek.generate()
    dek = keys.get_dek("alice")
    assert kek.key.hex() not in repr(kek)
    assert dek.key.hex() not in repr(dek)
    assert str(list(dek.key)) not in repr(dek)


def test_file_kek_provider_round_trip_and_permissions(tmp_path: Path) -> None:
    path = tmp_path / "kek"
    provider = FileKekProvider(path)
    assert provider.load() is None
    kek = Kek.generate()
    provider.save(kek)
    assert provider.load() == kek
    if os.name == "posix":
        assert path.stat().st_mode & 0o777 == 0o600
        path.chmod(0o644)
        with pytest.raises(KeyManagementError):
            provider.load()
    with pytest.raises(KeyManagementError):
        Kek.parse("not a key")


def test_recovery_key_restores_access(data: DataPaths, keys: KeyManager) -> None:
    Vault(data.user("alice"), keys).token_for("PERSON", NAME)
    recovered = KeyManager(data, InMemoryKekProvider(Kek.parse(keys.export_recovery_key())))
    assert Vault(data.user("alice"), recovered).reveal("PERSON_1") == NAME


def test_always_list_round_trip(data: DataPaths, keys: KeyManager) -> None:
    vault = Vault(data.user("alice"), keys)
    vault.add_always("PERSON", "Lieschen Müller")
    assert vault.always_terms() == [("PERSON", "Lieschen Müller")]
    vault.remove_always("PERSON", "lieschen müller")
    assert vault.always_terms() == []


def _row(data: DataPaths, user: str, token: str) -> tuple[bytes, bytes, int]:
    with sqlite3.connect(data.user(user).vault_db) as conn:
        row = conn.execute(
            "SELECT nonce, ciphertext, key_version FROM vault_entries WHERE token = ?", (token,)
        ).fetchone()
    return row[0], row[1], row[2]


def _set(data: DataPaths, user: str, token: str, row: tuple[bytes, bytes, int]) -> None:
    with sqlite3.connect(data.user(user).vault_db) as conn:
        conn.execute(
            "UPDATE vault_entries SET nonce = ?, ciphertext = ?, key_version = ? WHERE token = ?",
            (*row, token),
        )
