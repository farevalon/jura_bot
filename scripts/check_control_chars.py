# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Fail if a text file contains control characters (pre-commit hook).

Writing code through shell heredocs has turned escapes such as ``\\b`` or ``\\1`` into
real control characters (backspace, U+0001) several times. Tab, newline, carriage
return and form feed are allowed.

Usage: ``python scripts/check_control_chars.py FILE...``
"""

from __future__ import annotations

import sys
from pathlib import Path

ALLOWED = {"\t", "\n", "\r", "\f"}


def bad_lines(path: Path) -> list[int]:
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return []  # binary or unreadable: not this check's business
    return [
        number
        for number, line in enumerate(text.splitlines(), start=1)
        if any((ord(c) < 32 and c not in ALLOWED) or ord(c) == 127 for c in line)
    ]


def main(argv: list[str]) -> int:
    failed = 0
    for name in argv:
        for number in bad_lines(Path(name)):
            print(f"{name}:{number}: control character (use an escape sequence instead)")
            failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
