# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""CI doc gate.

If a change touches the privacy, LLM, RAG or prompt code, it must also update
the risk register, the system card, or add an ADR. See CONTRIBUTING.md.

Usage:
    uv run python scripts/check_docs.py --base origin/main
"""

from __future__ import annotations

import argparse
import subprocess
import sys

GUARDED = (
    "src/jura_bot/privacy/",
    "src/jura_bot/llm/",
    "src/jura_bot/rag/",
    "src/jura_bot/prompts/",
)
DOCS = (
    "docs/governance/risk_register.md",
    "docs/ai/system_card.md",
    "docs/architecture/adr/",
)


def changed_files(base: str) -> list[str]:
    out = subprocess.run(
        ["git", "diff", "--name-only", f"{base}...HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return [line.strip() for line in out.splitlines() if line.strip()]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="origin/main", help="git ref to compare against")
    args = parser.parse_args()

    files = changed_files(args.base)
    guarded = [f for f in files if f.startswith(GUARDED)]
    if not guarded:
        print("doc gate: no guarded paths changed - OK")
        return 0
    docs = [f for f in files if f.startswith(DOCS)]
    if docs:
        print(f"doc gate: guarded changes accompanied by {', '.join(docs)} - OK")
        return 0
    print("doc gate FAILED: these files change privacy/LLM/RAG/prompt behaviour:")
    for f in guarded:
        print(f"  - {f}")
    print("Update docs/governance/risk_register.md or docs/ai/system_card.md, or add an ADR.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
