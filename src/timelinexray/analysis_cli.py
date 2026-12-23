"""Draft review, scoped questions and a private, bounded operator handoff."""

from __future__ import annotations

import argparse
import csv
import io
import sys
from pathlib import Path

from . import cli as _cli
from .analysis.account import MAX_POSTS, account_key, build_profile, evaluate
from .analysis.answer import ask
from .analysis.changes import compare, describe
from .analysis.insights import evidence, interpret, overview
from .analysis.memory import remember
from .analysis.score import AUDIENCES, LIMIT, MEDIA, OBSERVATIONS, SIGNALS
from .analysis.source import Source
from .errors import InvalidInput, TxrayError


def save_handoff(source: Source, task: str) -> list[str]:
    try:
        remember(source, task)
    except (TxrayError, OSError):
        return ["Local handoff unchanged or incomplete. Inspect analysis-memory with txray memory."]
    return []


def example_rows(path: Path) -> list[dict]:
    """A bounded CSV of public examples only. Never send a file path through MCP."""
    aliases = {"post text": "text", "tweet text": "text", "post id": "id",
               "tweet id": "id", "handle": "author", "media type": "media"}
    try:
        if not path.is_file():
            raise InvalidInput("Provide a regular file of public post examples.")
        with path.open("rb") as handle:
            raw = handle.read(1_048_577)
        if len(raw) > 1_048_576:
            raise InvalidInput("Keep the example CSV under one MiB.")
        rows = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        names = [s.strip().lower().replace("_", " ") for s in next(rows, [])]
        fields = [aliases.get(s, s) for s in names]
        if (not fields or len(set(fields)) != len(fields) or
                set(fields) - {"text", "id", "author", "media", "topics", "kind"}):
            raise InvalidInput("Use only text, id, author, media, topics and kind. Omit private columns.")
        posts = []
        for row in rows:
            if not row:
                continue
            if len(fields) != len(row) or len(posts) >= MAX_POSTS:
                raise InvalidInput("Use matching columns and up to 40 rows of recent originals.")
            post = {k: value.strip() for k, value in zip(fields, row) if value.strip()}
            if "topics" in post:
                post["topics"] = post["topics"].split("|")
            posts.append(post)
        return posts
    except (csv.Error, UnicodeError, OSError) as exc:
        raise InvalidInput("Cannot read examples. Use a UTF-8 CSV of authored posts.") from exc


def _rating(data: dict) -> list[str]:
    if data["score"] is None:
        return ["Needs context", data["action"]]
    heading = f"{data['score']:g}/10  {data['verdict'].replace('_', ' ')}"
    if data["score"] != data["potential"]:
        heading += f"  (before risks {data['potential']:g}/10)"
    lines = [heading]
    fit = data["account_fit"]
    if fit["score"] is not None:
        lines[0] = "Algorithm fit  " + heading
        lines.append(f"Account fit  {fit['score']:g}/10  ({fit['sample_size']} posts, "
                     f"{fit['confidence']} support, {fit['weight']:.0%} weight)")
        lines.append(f"Combined     {data['combined_score']:g}/10")
        lines.append(fit["reason"])
        if data["score"] == data["potential"]:
            lines.append(fit["action"])
    else:
        lines.append(fit["action"])
    for sign in (1, -1):
        best = next((f for f in data["factors"] if f["points"] * sign > 0), None)
        if best:
            lines.append(best["reason"])
    if not data["factors"]:
        lines.append("Neutral starting point. Supply specific observations for a stronger assessment.")
    lines.extend([data["action"], data["limitations"][0]])
    return lines


def _run(args: argparse.Namespace) -> int:
    source = Source(_cli._store(args), args.commit)
    warnings = []
    if args.command == "ask":
        data = ask(source, args.question, source.previous(args.since) if args.since else None)
        task = data["topic"]
        lines = [data["answer"], data["limitation"]]
        if data["evidence_class"] == "INFERENCE" and data["status"] != "NOT_FOUND":
            lines[0] = "Editorial suggestion — " + lines[0]
    elif args.command == "brief":
        before = source.previous(args.since)
        if before:
            data = compare(before, source)
            lines = [describe(data)]
        else:
            data = dict(head=source.commit, previous=None, interpretation=interpret(source), evidence=[])
            lines = ["Single snapshot. No comparison available.", overview(data["interpretation"])]
        info = data["interpretation"]
        if args.details:
            data["evidence"].extend(evidence(source))
        lines.append(info["scope"])
        task = "changes" if before else "ranking"
    elif args.command == "score":
        if args.stdin and args.draft is not None:
            raise InvalidInput("Provide the draft once, either on stdin or as an argument.")
        text = sys.stdin.read(LIMIT + 1) if args.stdin else args.draft or ""
        profile = None
        if args.examples:
            if not args.account:
                raise InvalidInput("Identify the publishing account with --account before loading examples.")
            account_key(args.account)
            profile = build_profile(args.account, example_rows(args.examples), "csv")
        data = evaluate(source, text=text, signals=args.signal, observations=args.observe, reviewed=args.reviewed,
                        media=args.media, audience=args.audience, topics=args.topic,
                        account=args.account, profile=profile)
        task = "score"
        lines = _rating(data)
    else:
        data = remember(source, "memory", write=not args.no_memory)
        task = "memory"
        lines = [f"{len(data['traced'])} ranking terms, {len(data['topics'])} visibility checks.",
                 "Recent work", *data["recent"]]
        if data["written"]:
            lines.append("Updated AGENTS.md and CLAUDE.md in the store's analysis-memory directory.")
    if task != "memory" and not args.no_memory:
        warnings = save_handoff(source, task)
    if args.json:
        _cli._emit_json(args.command, {"outcome": "ok", "data": data, "warnings": warnings})
        return 0
    if source.notice:
        lines.append(source.notice)
    if args.details:
        for item in data.get("factors", []):
            lines.append(f"{item['points']:+g}  {item['cue']} ({item['origin']}, {item['basis']})")
        lines.extend(data.get("limitations", [])[1:])
        for ref in data.get("evidence", []):
            lines.append(ref["url"] or f"{ref['path']} L{ref['start_line']}-{ref['end_line']}")
    if args.details or task != "score":
        if data.get("previous"):
            lines.append(f"Previous  {data['previous']}")
        lines.append(f"Snapshot  {source.commit}")
    _cli._write("\n".join(_cli._display(line) for line in [*lines, *warnings]) + "\n")
    return 0


def register(commands, common: argparse.ArgumentParser) -> None:
    def command(name: str, summary: str) -> argparse.ArgumentParser:
        parser = commands.add_parser(name, parents=[common], help=summary, description=summary)
        parser.add_argument("--commit", help="local snapshot (default the accepted update)")
        parser.add_argument("--details", action="store_true", help="show factors and source links")
        parser.add_argument("--no-memory", action="store_true", help="leave the local handoff untouched")
        parser.set_defaults(handler=_run)
        return parser

    brief = command("brief", "interpret the latest public scoring terms and rule changes")
    brief.add_argument("--since", help="compare with this earlier pin instead of the last change")
    query = command("ask", "ask a focused question about ranking, visibility or changes")
    query.add_argument("question")
    query.add_argument("--since", help="compare the chosen commit with this earlier pin")
    draft = command("score", "rate one draft out of ten and suggest one edit")
    draft.add_argument("draft", nargs="?", help="draft text, optional for visual observations")
    draft.add_argument("--stdin", action="store_true", help="read text from stdin instead of shell history")
    draft.add_argument("--account", help="publishing X handle or public profile URL")
    draft.add_argument("--examples", type=Path, help="local CSV of public post examples for this account")
    draft.add_argument("--topic", action="append", help="repeat for each observed subject")
    draft.add_argument("--media", choices=MEDIA, default="none")
    draft.add_argument("--audience", choices=AUDIENCES, default="discovery")
    draft.add_argument("--reviewed", action="store_true", help="all included media were inspected")
    draft.add_argument("--observe", choices=OBSERVATIONS, action="append", help="visible media feature")
    draft.add_argument("--signal", choices=SIGNALS, action="append", help="repeat for each observed feature")
    command("memory", "refresh both local agent guides and show coverage and recent tasks")
