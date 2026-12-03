# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
import sqlite3
from pathlib import Path

import pytest

from jura_bot.storage import db
from jura_bot.storage.audit import AuditContentError, AuditLog
from jura_bot.storage.paths import DataPaths, InvalidUserIdError

pytestmark = pytest.mark.unit


@pytest.fixture
def data(tmp_path: Path) -> DataPaths:
    return DataPaths(tmp_path / "data")


@pytest.mark.security
@pytest.mark.req("REQ-SEC-002")
@pytest.mark.parametrize("bad", ["", "..", "../x", "a/b", "a\\b", "Admin", "x" * 65, "a b", "ü"])
def test_unsafe_user_ids_are_rejected(data: DataPaths, bad: str) -> None:
    with pytest.raises(InvalidUserIdError):
        data.user(bad)


def test_user_layout(data: DataPaths) -> None:
    alice = data.user("alice")
    assert alice.vault_db.parent == data.root / "users" / "alice"
    assert alice.chroma_dir.is_dir()
    # wrapped keys live OUTSIDE the user folder (backup separation, ADR-0009)
    assert alice.wrapped_dek.parent == data.root / "keys"
    assert data.user("bob").root != alice.root


@pytest.mark.parametrize("kind", ["vault", "audit"])
def test_migrations_apply_once_and_record_version(tmp_path: Path, kind: str) -> None:
    path = tmp_path / f"{kind}.db"
    with db.connect(path, kind) as conn:
        first = db.schema_version(conn)
    with db.connect(path, kind) as conn:
        assert db.schema_version(conn) == first == len(db.migrations(kind))
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_newer_database_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "audit.db"
    with db.connect(path, "audit") as conn:
        conn.execute("INSERT INTO schema_version VALUES (99, 'future.sql', 'x')")
    with pytest.raises(db.MigrationError, match="newer"), db.connect(path, "audit"):
        pass


def test_failed_migration_rolls_back(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake = [(1, "0001_ok.sql", "CREATE TABLE t (x)"), (2, "0002_bad.sql", "NOT SQL")]
    monkeypatch.setattr(db, "migrations", lambda kind: fake)
    conn = sqlite3.connect(tmp_path / "x.db", isolation_level=None)
    try:
        with pytest.raises(db.MigrationError):
            db.migrate(conn, "x")
        assert db.schema_version(conn) == 1
    finally:
        conn.close()


def test_migration_files_have_no_semicolons_in_comments() -> None:
    # the runner splits on ";" (executescript would commit outside our transaction)
    for kind in ("vault", "audit"):
        for _, name, sql in db.migrations(kind):
            for line in sql.splitlines():
                if "--" in line:
                    assert ";" not in line.split("--", 1)[1], name


@pytest.mark.privacy
@pytest.mark.req("REQ-PRIV-002")
def test_audit_records_ids_only(data: DataPaths) -> None:
    audit = AuditLog(data)
    audit.record(
        "alice",
        "assessment.created",
        model_id="qwen3:8b",
        prompt_version="1.0.0",
        document_ids=["d1", "d2"],
        counts={"citations": 3},
        duration_ms=1200,
    )
    [event] = audit.events("alice")
    assert event["document_ids"] == ["d1", "d2"]
    assert audit.events("bob") == []
    bad_details: list[dict[str, object]] = [
        {"question": "x"},
        {"status": "Erika Mustermann wohnt in Bochum"},
        {"document_ids": ["Vertrag Mustermann.pdf"]},
        {"counts": {"x": "y"}},
    ]
    for bad in bad_details:
        with pytest.raises(AuditContentError):
            audit.record("alice", "assessment.created", **bad)
