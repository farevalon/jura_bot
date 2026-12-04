# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Export a Claude Code session transcript to a curated, redacted Markdown record.

Raw transcripts (``~/.claude/projects/<project>/<session>.jsonl``) are never
committed: they contain local paths, personal data and possibly secrets. This
script extracts what documents the *specification*: the user's prompts
(verbatim), the clarifying questions with the answers chosen, and token usage
and cost for the main session and its subagents
(``<session>/subagents/*.jsonl``). It redacts e-mail addresses,
home-directory paths and key-like strings.

Cost is computed from OpenRouter's public price list
(https://openrouter.ai/api/v1/models) for each model used. The price source and
date are recorded in the output, so a figure can be reproduced later.

Re-running the script keeps the reviewer-edited parts of an existing record
(``outputs``, ``reviewed_by`` and the "Outcome" section).

A human MUST review the output before committing it.

Usage:
    uv run python scripts/export_session.py <session.jsonl> --topic initial-design \
        [--out docs/development/sessions/] [--no-price]
"""

from __future__ import annotations

import argparse
import contextlib
import itertools
import json
import re
import urllib.request
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

OPENROUTER_MODELS_URL = "https://openrouter.ai/api/v1/models"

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

# Token buckets, priced separately
BUCKETS = ("input", "output", "cache_read", "cache_write_5m", "cache_write_1h")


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


Usage = dict[str, dict[str, int]]  # model -> bucket -> tokens


@dataclass
class Session:
    session_id: str = ""
    prompts: list[tuple[str, str]] = field(default_factory=list)  # (timestamp, text)
    questions: list[Question] = field(default_factory=list)
    timestamps: list[datetime] = field(default_factory=list)
    usage: Usage = field(default_factory=lambda: defaultdict(lambda: dict.fromkeys(BUCKETS, 0)))
    subagent_usage: Usage = field(
        default_factory=lambda: defaultdict(lambda: dict.fromkeys(BUCKETS, 0))
    )
    subagents: int = 0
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


_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")  # terminal colour codes


def _user_prompt(rec: dict[str, Any]) -> str | None:
    """Return the text of a genuine, human-typed prompt, or None."""
    # A message typed while the assistant was still working is stored as a
    # queued-command attachment, not as a user record.
    att = rec.get("attachment")
    if rec.get("type") == "attachment" and isinstance(att, dict):
        if (
            att.get("type") == "queued_command"
            and att.get("commandMode") == "prompt"
            and (att.get("origin") or {}).get("kind") == "human"
            and isinstance(att.get("prompt"), str)
        ):
            return f"(sent while the assistant was working) {att['prompt'].strip()}"
        return None
    # isCompactSummary: the summary Claude Code inserts when the context is compacted;
    # it is written by the model, not typed by the user.
    if rec.get("type") != "user" or rec.get("isMeta") or rec.get("isCompactSummary"):
        return None
    content = (rec.get("message") or {}).get("content")
    if not isinstance(content, str):
        return None
    text = content.strip()
    command = re.search(r"<command-name>(/[^<]+)</command-name>", text)
    if command:
        return command.group(1).strip()
    # Harness-generated messages (notifications, reminders, agent hand-backs) and the
    # output of local slash commands such as /permissions (not typed by the user)
    if text.startswith(
        (
            "<task-notification>",
            "<system-reminder>",
            "Another Claude session",
            "<local-command-stdout>",
            "<local-command-stderr>",
            "<local-command-caveat>",
        )
    ):
        return None
    return _ANSI.sub("", text)


def _add_usage(target: Usage, msg: dict[str, Any], seen: set[str]) -> None:
    """Add one assistant message's usage, once per message id (streaming repeats it)."""
    mid, usage, model = msg.get("id"), msg.get("usage"), str(msg.get("model", ""))
    if not mid or mid in seen or not isinstance(usage, dict) or model.startswith("<"):
        return
    seen.add(mid)
    bucket = target[model]
    bucket["input"] += int(usage.get("input_tokens") or 0)
    bucket["output"] += int(usage.get("output_tokens") or 0)
    bucket["cache_read"] += int(usage.get("cache_read_input_tokens") or 0)
    split = usage.get("cache_creation")
    if isinstance(split, dict):
        bucket["cache_write_5m"] += int(split.get("ephemeral_5m_input_tokens") or 0)
        bucket["cache_write_1h"] += int(split.get("ephemeral_1h_input_tokens") or 0)
    else:  # older transcripts: no split, assume the 5-minute cache
        bucket["cache_write_5m"] += int(usage.get("cache_creation_input_tokens") or 0)


def parse(path: Path) -> Session:
    s = Session()
    seen: set[str] = set()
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
        content = msg.get("content") if isinstance(msg, dict) else None
        if rec.get("type") == "assistant" and isinstance(msg, dict):
            _add_usage(s.usage, msg, seen)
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

    # Subagent transcripts live next to the session file: <session>/subagents/*.jsonl
    for sub in sorted((path.parent / path.stem / "subagents").glob("*.jsonl")):
        s.subagents += 1
        for rec in _records(sub):
            msg = rec.get("message") or {}
            if rec.get("type") == "assistant" and isinstance(msg, dict):
                _add_usage(s.subagent_usage, msg, seen)
    return s


def active_hours(stamps: list[datetime]) -> float:
    stamps = sorted(stamps)
    total = 0.0
    for a, b in itertools.pairwise(stamps):
        gap = (b - a).total_seconds() / 60
        if gap <= _ACTIVE_GAP_MINUTES:
            total += gap
    return round(total / 60, 2)


# --------------------------------------------------------------------- pricing
def openrouter_id(model: str) -> str:
    """Map a Claude model id to its OpenRouter slug.

    Example: ``claude-opus-5-5`` -> ``anthropic/claude-opus-5.5``.
    """
    return "anthropic/" + re.sub(r"-(\d+)-(\d+)$", r"-\1.\2", model)


def fetch_prices() -> dict[str, dict[str, float]]:
    with urllib.request.urlopen(OPENROUTER_MODELS_URL, timeout=30) as resp:
        data = json.load(resp)["data"]
    prices: dict[str, dict[str, float]] = {}
    for m in data:
        p = m.get("pricing") or {}

        def num(key: str, p: dict[str, Any] = p) -> float:
            return float(p.get(key) or 0)

        prices[m["id"]] = {
            "input": num("prompt"),
            "output": num("completion"),
            "cache_read": num("input_cache_read"),
            "cache_write_5m": num("input_cache_write"),
            "cache_write_1h": num("input_cache_write_1h") or num("input_cache_write"),
        }
    return prices


def cost(usage: Usage, prices: dict[str, dict[str, float]]) -> tuple[float, list[str]]:
    total, missing = 0.0, []
    for model, buckets in usage.items():
        price = prices.get(openrouter_id(model))
        if price is None:
            missing.append(model)
            continue
        total += sum(buckets[b] * price[b] for b in BUCKETS)
    return total, missing


# --------------------------------------------------------------------- rendering
def _sum(usage: Usage, bucket: str) -> int:
    return sum(b[bucket] for b in usage.values())


def _kept(existing: str | None) -> dict[str, str]:
    """Reviewer-edited parts of an existing record, preserved across re-exports."""
    kept: dict[str, str] = {}
    if not existing:
        return kept
    for key in ("outputs", "reviewed_by"):
        m = re.search(rf"^{key}: (.*)$", existing, re.MULTILINE)
        if m and "TODO" not in m.group(1) and m.group(1).strip() != "[]":
            kept[key] = m.group(1)
    m = re.search(r"\n## Outcome\n(.*)\Z", existing, re.DOTALL)
    if m and "TODO (reviewer)" not in m.group(1):
        kept["outcome"] = m.group(1).strip()
    return kept


def render(
    s: Session,
    topic: str,
    prices: dict[str, dict[str, float]] | None,
    existing: str | None = None,
) -> str:
    start = min(s.timestamps) if s.timestamps else None
    end = max(s.timestamps) if s.timestamps else None
    kept = _kept(existing)
    models = sorted({*s.usage, *s.subagent_usage})

    if prices is not None:
        main_cost, miss1 = cost(s.usage, prices)
        sub_cost, miss2 = cost(s.subagent_usage, prices)
        missing = sorted(set(miss1 + miss2))
        cost_lines = [
            f"cost_usd: {main_cost + sub_cost:.2f}",
            f"cost_usd_main: {main_cost:.2f}",
            f"cost_usd_subagents: {sub_cost:.2f}",
            f"pricing_source: OpenRouter {OPENROUTER_MODELS_URL} "
            f"({', '.join(openrouter_id(m) for m in models)}), "
            f"retrieved {datetime.now(UTC).date().isoformat()}",
        ]
        if missing:
            cost_lines.append(f"pricing_missing: [{', '.join(missing)}]  # not priced")
    else:
        cost_lines = ["cost_usd: TODO  # run without --no-price, or take it from /cost"]

    def tokens(prefix: str, usage: Usage) -> list[str]:
        return [f"{prefix}{b}_tokens: {_sum(usage, b)}" for b in BUCKETS]

    lines = [
        "---",
        f"date: {start.date().isoformat() if start else ''}",
        f"topic: {topic}",
        f"session_id: {s.session_id}",
        f"models: [{', '.join(models)}]",
        f"claude_code_version: {s.version}",
        f"started: {start.isoformat() if start else ''}",
        f"ended: {end.isoformat() if end else ''}",
        f"active_hours: {active_hours(s.timestamps)}",
        *tokens("", s.usage),
        f"subagents: {s.subagents}",
        *tokens("subagent_", s.subagent_usage),
        *cost_lines,
        f"outputs: {kept.get('outputs', '[]  # PRs, commits, ADRs - fill in during review')}",
        f"reviewed_by: {kept.get('reviewed_by', 'TODO')}",
        "---",
        "",
        f"# Session record: {topic}",
        "",
        "> Curated and redacted export of a Claude Code session (`scripts/export_session.py`).",
        "> The user prompts are verbatim: they are the specification. Token counts and cost",
        "> cover the main session and its subagents. The raw transcript is not committed.",
        "",
        "## User prompts (verbatim)",
        "",
    ]
    for i, (ts, text) in enumerate(s.prompts, 1):
        lines += [f"### P{i} — {ts}", "", "```text", redact(text).rstrip(), "```", ""]
    lines += ["## Clarifying questions and decisions", ""]
    if s.questions:
        lines += ["| # | Question | Options offered | Answer |", "|---|---|---|---|"]
        for i, q in enumerate(s.questions, 1):
            opts = "; ".join(q.options).replace("|", "/")
            question = redact(q.question).replace("|", "/")
            lines.append(f"| Q{i} | {question} | {opts} | **{redact(q.answer)}** |")
    else:
        lines.append("_None._")
    outcome = kept.get("outcome", "TODO (reviewer): link the design doc, ADRs, PRs and commits.")
    lines += ["", "## Outcome", "", outcome, ""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("transcript", type=Path)
    parser.add_argument("--topic", required=True)
    parser.add_argument("--out", type=Path, default=Path("docs/development/sessions"))
    parser.add_argument("--no-price", action="store_true", help="skip the OpenRouter price lookup")
    args = parser.parse_args()

    session = parse(args.transcript)
    prices = None if args.no_price else fetch_prices()
    date = min(session.timestamps).date().isoformat() if session.timestamps else "undated"
    args.out.mkdir(parents=True, exist_ok=True)
    target = args.out / f"{date}-{args.topic}.md"
    existing = target.read_text(encoding="utf-8") if target.exists() else None
    target.write_text(render(session, args.topic, prices, existing), encoding="utf-8")
    print(f"Wrote {target} - REVIEW IT before committing (redaction is best-effort).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
