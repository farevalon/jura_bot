# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Development metrics for CHANGELOG.md.

Combines two sources:
* the curated session records in docs/development/sessions/*.md (front matter:
  active_hours, token counts, cost_usd);
* git history: commit count and an estimate of coding hours from commit
  timestamps (commits less than 2 h apart are one work block; each block
  counts its span plus 30 min of lead-in time).

Usage:
    uv run python scripts/dev_metrics.py [--since v0.1.0] [--until HEAD]
Prints a Markdown table to paste into the CHANGELOG release section.
"""

from __future__ import annotations

import argparse
import itertools
import re
import subprocess
from datetime import datetime
from pathlib import Path

SESSIONS = Path("docs/development/sessions")
MAX_GAP_H = 2.0
LEAD_IN_H = 0.5


def git_hours(rev_range: str) -> tuple[int, float]:
    out = subprocess.run(
        ["git", "log", "--format=%cI", rev_range],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.split()
    stamps = sorted(datetime.fromisoformat(s) for s in out)
    if not stamps:
        return 0, 0.0
    hours = LEAD_IN_H
    for a, b in itertools.pairwise(stamps):
        gap = (b - a).total_seconds() / 3600
        hours += gap if gap <= MAX_GAP_H else LEAD_IN_H
    return len(stamps), round(hours, 1)


def session_totals(since: str | None) -> dict[str, float]:
    totals: dict[str, float] = {}
    buckets = ("input", "output", "cache_read", "cache_write_5m", "cache_write_1h")
    keys = (
        "active_hours",
        "cost_usd",
        *(f"{prefix}{b}_tokens" for prefix in ("", "subagent_") for b in buckets),
    )
    for path in sorted(SESSIONS.glob("*.md")):
        if since and path.name[:10] < since:
            continue
        front = path.read_text(encoding="utf-8").split("---")[1]
        totals["sessions"] = totals.get("sessions", 0) + 1
        for key in keys:
            m = re.search(rf"^{key}:\s*([0-9.]+)", front, re.MULTILINE)
            if m:
                totals[key] = totals.get(key, 0.0) + float(m.group(1))
    return totals


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--since", help="git tag/ref of the previous release")
    parser.add_argument("--until", default="HEAD")
    parser.add_argument(
        "--sessions-since", help="YYYY-MM-DD; only count session records from this date"
    )
    args = parser.parse_args()

    rev_range = f"{args.since}..{args.until}" if args.since else args.until
    commits, hours = git_hours(rev_range)
    t = session_totals(args.sessions_since)

    def tok(bucket: str) -> int:
        return int(t.get(f"{bucket}_tokens", 0) + t.get(f"subagent_{bucket}_tokens", 0))

    tokens_in = tok("input") + tok("cache_read") + tok("cache_write_5m") + tok("cache_write_1h")
    cost = f"{t['cost_usd']:.2f}" if "cost_usd" in t else "n/a"
    print("| Metric | Value |")
    print("|---|---|")
    print(f"| Commits | {commits} |")
    print(f"| Coding hours (git estimate) | {hours} |")
    print(f"| Claude Code sessions | {int(t.get('sessions', 0))} |")
    print(f"| Claude Code active hours | {t.get('active_hours', 0):.1f} |")
    tokens_out = tok("output")
    print(f"| Claude tokens in (incl. cache) / out | {tokens_in:,} / {tokens_out:,} |")
    print(f"| Claude cost (USD, OpenRouter list prices, incl. subagents) | {cost} |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
