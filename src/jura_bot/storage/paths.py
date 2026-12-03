# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""The ONLY place that resolves storage paths (CLAUDE.md, data_model.md).

Layout under ``DATA_DIR``::

    users/<user_id>/meta.db     document metadata (pseudonymized titles)
    users/<user_id>/vault.db    token <-> original, values AES-GCM encrypted
    users/<user_id>/chroma/     vector store (pseudonymized chunks only)
    keys/<user_id>.dek          the user's data key, wrapped by the KEK
    audit.db                    metadata-only audit log
    usage.db                    token/cost ledger

Wrapped data keys live in ``keys/``, **outside** the user directories, so that data
backups can exclude them. Deleting a wrapped key then makes the vault unreadable in
data backups too (crypto-shredding, ADR-0009).
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

USER_ID_PATTERN = re.compile(r"^[a-z0-9_-]{1,64}$")
LOCAL_USER = "local"


class InvalidUserIdError(ValueError):
    """The user id is not a safe directory name."""


def _private_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    if os.name == "posix":
        path.chmod(0o700)
    # On Windows, %LOCALAPPDATA% is already private to the account.
    return path


@dataclass(frozen=True)
class DataPaths:
    """Paths shared by all users."""

    data_dir: Path

    @property
    def root(self) -> Path:
        return _private_dir(self.data_dir.expanduser().resolve())

    @property
    def keys_dir(self) -> Path:
        return _private_dir(self.root / "keys")

    @property
    def audit_db(self) -> Path:
        return self.root / "audit.db"

    @property
    def usage_db(self) -> Path:
        return self.root / "usage.db"

    def user(self, user_id: str) -> UserPaths:
        return UserPaths(self, user_id)


@dataclass(frozen=True)
class UserPaths:
    """Paths of one user. Every storage call goes through this."""

    data: DataPaths
    user_id: str

    def __post_init__(self) -> None:
        if not USER_ID_PATTERN.fullmatch(self.user_id):
            raise InvalidUserIdError("user id must match [a-z0-9_-]{1,64}")

    @property
    def root(self) -> Path:
        base = self.data.root / "users"
        path = (base / self.user_id).resolve()
        if not path.is_relative_to(base.resolve()):  # defence in depth; the regex prevents this
            raise InvalidUserIdError("user id escapes the data directory")
        return _private_dir(path)

    @property
    def meta_db(self) -> Path:
        return self.root / "meta.db"

    @property
    def vault_db(self) -> Path:
        return self.root / "vault.db"

    @property
    def chroma_dir(self) -> Path:
        return _private_dir(self.root / "chroma")

    @property
    def wrapped_dek(self) -> Path:
        return self.data.keys_dir / f"{self.user_id}.dek"
