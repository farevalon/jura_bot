# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Upload validation: type by content (magic bytes), size, and a safe title.

The uploaded file name is **never** used as a path. Only its extension selects the
loader, and its stem becomes the document title, which is pseudonymized before it is
stored. Error messages carry a code, never content.
"""

from __future__ import annotations

import hashlib
import unicodedata
from dataclasses import dataclass, field
from pathlib import PurePath
from typing import Literal

Kind = Literal["pdf", "txt"]

PDF_MAGIC = b"%PDF-"
# Binary formats that must not pass as text (zip/office, PE, ELF, images, gzip, 7z, rar)
_BINARY_MAGIC = (
    b"PK\x03\x04",
    b"MZ",
    b"\x7fELF",
    b"\x89PNG",
    b"\xff\xd8\xff",
    b"GIF8",
    b"\x1f\x8b",
    b"7z\xbc\xaf",
    b"Rar!",
    PDF_MAGIC,
)
TEXT_ENCODINGS = ("utf-8-sig", "cp1252")
MAX_TITLE_CHARS = 200


class UploadError(ValueError):
    """The upload was rejected. ``code`` says why; the message contains no content."""

    def __init__(self, code: str) -> None:
        super().__init__(f"upload rejected: {code}")
        self.code = code


@dataclass(frozen=True)
class Upload:
    kind: Kind
    data: bytes = field(repr=False)
    title: str = field(repr=False)  # original data: pseudonymize before storing
    sha256: str
    size: int


def validate_upload(name: str, data: bytes, *, max_bytes: int) -> Upload:
    if not data:
        raise UploadError("empty")
    if len(data) > max_bytes:
        raise UploadError("too_large")
    suffix = PurePath(name.replace("\\", "/")).suffix.lower()
    if suffix == ".pdf":
        # The PDF standard allows a little junk before the header; readers accept 1 KiB.
        if PDF_MAGIC not in data[:1024]:
            raise UploadError("not_a_pdf")
        kind: Kind = "pdf"
    elif suffix == ".txt":
        if data.startswith(_BINARY_MAGIC) or b"\x00" in data[:8192]:
            raise UploadError("not_text")
        if decode_text(data) is None:
            raise UploadError("unknown_encoding")
        kind = "txt"
    else:
        raise UploadError("unsupported_type")
    return Upload(
        kind=kind,
        data=data,
        title=safe_title(name),
        sha256=hashlib.sha256(data).hexdigest(),
        size=len(data),
    )


def decode_text(data: bytes) -> str | None:
    for encoding in TEXT_ENCODINGS:
        try:
            text = data.decode(encoding)
        except UnicodeDecodeError:
            continue
        # cp1252 decodes almost anything; reject control characters other than whitespace
        if all(c in "\t\n\r\f" or unicodedata.category(c) != "Cc" for c in text):
            return text
    return None


def safe_title(name: str) -> str:
    """The file stem as readable text: no directories, separators become spaces."""
    stem = PurePath(name.replace("\\", "/")).stem
    text = "".join(c if unicodedata.category(c)[0] != "C" else " " for c in stem)
    text = " ".join(text.replace("_", " ").split())
    return text[:MAX_TITLE_CHARS] or "Untitled"
