# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""SQLite access and the migration runner (issue #6).

Each database kind has its own numbered migrations in
``jura_bot/migrations/<kind>/NNNN_name.sql``. :func:`connect` applies pending ones in
order inside a transaction and records them in ``schema_version``. A database written
by a newer jura_bot (higher version than known) is refused instead of being modified.
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from importlib.resources import files
from pathlib import Path

_MIGRATION = re.compile(r"^(\d{4})_[a-z0-9_]+\.sql$")


class MigrationError(RuntimeError):
    """The migrations or the database schema are inconsistent."""


def migrations(kind: str) -> list[tuple[int, str, str]]:
    """``(version, name, sql)`` for a database kind, sorted, without gaps."""
    folder = files("jura_bot").joinpath("migrations", kind)
    found = []
    for entry in folder.iterdir():
        match = _MIGRATION.match(entry.name)
        if match:
            found.append((int(match.group(1)), entry.name, entry.read_text(encoding="utf-8")))
    found.sort()
    if [v for v, _, _ in found] != list(range(1, len(found) + 1)):
        raise MigrationError(f"migrations for {kind!r} must be numbered 0001, 0002, … without gaps")
    return found


def schema_version(conn: sqlite3.Connection) -> int:
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_version "
        "(version INTEGER PRIMARY KEY, name TEXT NOT NULL, applied_at TEXT NOT NULL)"
    )
    row = conn.execute("SELECT MAX(version) FROM schema_version").fetchone()
    return int(row[0] or 0)


def migrate(conn: sqlite3.Connection, kind: str) -> int:
    """Apply pending migrations; return the resulting schema version."""
    available = migrations(kind)
    current = schema_version(conn)
    if current > len(available):
        raise MigrationError(
            f"{kind} database is at version {current}, newer than this jura_bot "
            f"({len(available)}); upgrade jura_bot instead of downgrading the data"
        )
    for version, name, sql in available[current:]:
        try:
            conn.execute("BEGIN")
            for statement in filter(str.strip, sql.split(";")):
                conn.execute(statement)
            conn.execute(
                "INSERT INTO schema_version VALUES (?, ?, datetime('now'))", (version, name)
            )
            conn.execute("COMMIT")
        except sqlite3.Error as exc:
            conn.execute("ROLLBACK")
            raise MigrationError(f"{kind} migration {name} failed") from exc
    return len(available)


@contextmanager
def connect(path: Path, kind: str) -> Iterator[sqlite3.Connection]:
    """Open a database, bring its schema up to date, close it afterwards."""
    conn = sqlite3.connect(path, isolation_level=None)  # autocommit; explicit transactions
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        migrate(conn, kind)
        yield conn
    finally:
        conn.close()
