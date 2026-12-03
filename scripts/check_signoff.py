# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""commit-msg hook: reject commits without a DCO ``Signed-off-by:`` line."""

import sys
from pathlib import Path

message = Path(sys.argv[1]).read_text(encoding="utf-8")
if not any(line.startswith("Signed-off-by: ") for line in message.splitlines()):
    sys.stderr.write(
        "Commit rejected: add a DCO sign-off with `git commit -s` (see CONTRIBUTING.md).\n"
    )
    sys.exit(1)
