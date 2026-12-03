# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Export a Claude Code session transcript to a curated, redacted Markdown record.

Raw transcripts (``~/.claude/projects/<project>/<session>.jsonl``) are never
committed: they contain local paths, personal data and possibly secrets. This
script extracts what documents the *specification*: the user's prompts
(verbatim), the clarifying questions with the answers chosen, and token
usage. It redacts e-mail addresses, home-directory paths and key-like strings.

A human MUST review the output before committing it.

Usage:
    uv run python scripts/export_session.py <session.jsonl> --topic initial-design \
        [--out docs/development/sessions/] [--model claude-opus-5-5]
"""

from __future__ import annotations

import argparse
import contextlib
import itertools
import json
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

# --------------------------------------------------------------------- redaction
_REDACTIONS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+"), "<email>"),
    # Windows and POSIX home directories, also JSON-escaped backslashes
    (re.compile(r"[A-Za-z]:(\\\\|\\|/)Users(\\\\|\\|/)[^\\/\s\"']+", re.IGNORECASE), "<home>"),
    (re.compile(r"/(c/)?(Users|home)/[^/\s\"']+"), "<home>"),
    # Common secret formats (OpenRouter/OpenAI/Anthropic, GitHub, AWS, generic bearer)
    (re.compile(r"\b(sk|rk)-[A-Za-z0-9_-]{16,}"), "<secret>"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"), "<secret>"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "<secret>"),
    (re.compile(r"(?i)bearer\s+[A-Za-z0-9._-]{20,}"), "Bearer <secret>"),
]

_ACTIVE_GAP_MINUTES = 30  # gaps longer than this are not counted as active time


def redact(text: str) -> str:
    for pattern, repl in _REDACTIONS:
        text = pattern.sub(repl, text)
    return text


# --------------------------------------------------------------------- parsing
@dataclass
class Question:
    question: str
    options: list[str]
    answer: str = ""


@dataclass
class Session:
    session_id: str = ""
    prompts: list[tuple[str, str]] = field(default_factory=list)  # (timestamp, text)
    questions: list[Question] = field(default_factory=list)
    timestamps: list[datetime] = field(default_factory=list)
    usage: dict[str, int] = field(default_factory=dict)
    models: set[str] = field(default_factory=set)
    version: str = ""


def _records(path: Path) -> Iterator[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(rec, dict):
                yield rec


def _user_prompt(rec: dict[str, Any]) -> str | None:
    """Return the text of a genuine, human-typed prompt, or None."""
    if rec.get("type") != "user" or rec.get("isMeta"):
        return None
    content = (rec.get("message") or {}).get("content")
    if not isinstance(content, str):
        return None
    text = content.strip()
    command = re.search(r"<command-name>(/[^<]+)</command-name>", text)
    if command:
        return command.group(1).strip()
    # Harness-generated messages (notifications, reminders, agent hand-backs)
    if text.startswith(("<task-notification>", "<system-reminder>", "Another Claude session")):
        return None
    return text


def parse(path: Path) -> Session:
    s = Session()
    seen_messages: set[str] = set()
    pending: dict[str, list[Question]] = {}
    for rec in _records(path):
        s.session_id = s.session_id or str(rec.get("sessionId", ""))
        s.version = s.version or str(rec.get("version", ""))
        ts = rec.get("timestamp")
        if isinstance(ts, str):
            with contextlib.suppress(ValueError):
                s.timestamps.append(datetime.fromisoformat(ts.replace("Z", "+00:00")))

        prompt = _user_prompt(rec)
        if prompt:
            s.prompts.append((str(ts), prompt))

        msg = rec.get("message") or {}
        content = msg.get("content")
        if rec.get("type") == "assistant" and isinstance(msg, dict):
            if msg.get("model") and not str(msg["model"]).startswith("<"):
                s.models.add(str(msg["model"]))
            mid = msg.get("id")
            usage = msg.get("usage")
            if mid and mid not in seen_messages and isinstance(usage, dict):
                seen_messages.add(mid)
                for key in (
                    "input_tokens",
                    "output_tokens",
                    "cache_creation_input_tokens",
                    "cache_read_input_tokens",
                ):
                    value = usage.get(key)
                    if isinstance(value, int):
                        s.usage[key] = s.usage.get(key, 0) + value
            if isinstance(content, list):
                for block in content:
                    if block.get("type") == "tool_use" and block.get("name") == "AskUserQuestion":
                        qs = [
                            Question(
                                q.get("question", ""),
                                [o.get("label", "") for o in q.get("options", [])],
                            )
                            for q in (block.get("input") or {}).get("questions", [])
                        ]
                        pending[block.get("id", "")] = qs
        if rec.get("type") == "user" and isinstance(content, list):
            for block in content:
                if block.get("type") != "tool_result" or block.get("tool_use_id") not in pending:
                    continue
                qs = pending.pop(block["tool_use_id"])
                raw = block.get("content")
                result = raw if isinstance(raw, str) else json.dumps(raw, ensure_ascii=False)
                for q in qs:
                    m = re.search(re.escape(f'"{q.question}"="') + r'([^"]*)"', result)
                    q.answer = m.group(1) if m else "(not answered / rejected)"
                s.questions.extend(qs)
    return s


def active_hours(stamps: list[datetime]) -> float:
    stamps = sorted(stamps)
    total = 0.0
    for a, b in itertools.pairwise(stamps):
        gap = (b - a).total_seconds() / 60
        if gap <= _ACTIVE_GAP_MINUTES:
            total += gap
    return round(total / 60, 2)


# --------------------------------------------------------------------- rendering
def render(s: Session, topic: str) -> str:
    start = min(s.timestamps) if s.timestamps else None
    end = max(s.timestamps) if s.timestamps else None
    u = s.usage
    lines = [
        "---",
        f"date: {start.date().isoformat() if start else ''}",
        f"topic: {topic}",
        f"session_id: {s.session_id}",
        f"models: [{', '.join(sorted(s.models))}]",
        f"claude_code_version: {s.version}",
        f"started: {start.isoformat() if start else ''}",
        f"ended: {end.isoformat() if end else ''}",
        f"active_hours: {active_hours(s.timestamps)}",
        f"input_tokens: {u.get('input_tokens', 0)}",
        f"output_tokens: {u.get('output_tokens', 0)}",
        f"cache_creation_input_tokens: {u.get('cache_creation_input_tokens', 0)}",
        f"cache_read_input_tokens: {u.get('cache_read_input_tokens', 0)}",
        "cost_usd: TODO  # from /cost or `npx ccusage session`",
        "outputs: []  # PRs, commits, ADRs - fill in during review",
        "reviewed_by: TODO",
        "---",
        "",
        f"# Session record: {topic}",
        "",
        "> Curated and redacted export of a Claude Code session (`scripts/export_session.py`).",
        "> The user prompts are verbatim: they are the specification. Token counts exclude",
        "> subagents. The raw transcript is not committed.",
        "",
        "## User prompts (verbatim)",
        "",
    ]
    for i, (ts, text) in enumerate(s.prompts, 1):
        lines += [f"### P{i} — {ts}", "", "```text", redact(text), "```", ""]
    lines += ["## Clarifying questions and decisions", ""]
    if s.questions:
        lines += ["| # | Question | Options offered | Answer |", "|---|---|---|---|"]
        for i, q in enumerate(s.questions, 1):
            opts = "; ".join(q.options).replace("|", "/")
            question = redact(q.question).replace("|", "/")
            lines.append(f"| Q{i} | {question} | {opts} | **{redact(q.answer)}** |")
    else:
        lines.append("_None._")
    lines += [
        "",
        "## Outcome",
        "",
        "TODO (reviewer): link the design doc, ADRs, PRs and commits.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("transcript", type=Path)
    parser.add_argument("--topic", required=True)
    parser.add_argument("--out", type=Path, default=Path("docs/development/sessions"))
    args = parser.parse_args()

    session = parse(args.transcript)
    date = min(session.timestamps).date().isoformat() if session.timestamps else "undated"
    args.out.mkdir(parents=True, exist_ok=True)
    target = args.out / f"{date}-{args.topic}.md"
    target.write_text(render(session, args.topic), encoding="utf-8")
    print(f"Wrote {target} - REVIEW IT before committing (redaction is best-effort).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
