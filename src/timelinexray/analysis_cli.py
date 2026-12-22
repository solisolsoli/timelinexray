"""Draft review, scoped questions and a private, bounded operator handoff."""

from __future__ import annotations

import argparse
import sys

from . import cli as _cli
from .analysis.answer import ask
from .analysis.memory import remember
from .analysis.score import AUDIENCES, LIMIT, MEDIA, OBSERVATIONS, SIGNALS, score
from .analysis.source import Source
from .errors import InvalidInput, TxrayError


def save_handoff(source: Source, task: str) -> list[str]:
    try:
        remember(source, task)
    except (TxrayError, OSError):
        return ["Local handoff unchanged or incomplete. Inspect analysis-memory with txray memory."]
    return []


def _rating(data: dict) -> list[str]:
    if data["score"] is None:
        return ["Needs context", data["action"]]
    heading = f"{data['score']:g}/10  {data['verdict'].replace('_', ' ')}"
    if data["score"] != data["potential"]:
        heading += f"  (before risks {data['potential']:g}/10)"
    lines = [heading]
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
    elif args.command == "score":
        if args.stdin and args.draft is not None:
            raise InvalidInput("Provide the draft once, either on stdin or as an argument.")
        text = sys.stdin.read(LIMIT + 1) if args.stdin else args.draft or ""
        data = score(source, text=text, signals=args.signal, observations=args.observe, reviewed=args.reviewed,
                     media=args.media, audience=args.audience)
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

    query = command("ask", "ask a focused question about ranking, visibility or changes")
    query.add_argument("question")
    query.add_argument("--since", help="compare the chosen commit with this earlier pin")
    draft = command("score", "rate one draft out of ten and suggest one edit")
    draft.add_argument("draft", nargs="?", help="draft text, optional for visual observations")
    draft.add_argument("--stdin", action="store_true", help="read text from stdin instead of shell history")
    draft.add_argument("--media", choices=MEDIA, default="none")
    draft.add_argument("--audience", choices=AUDIENCES, default="discovery")
    draft.add_argument("--reviewed", action="store_true", help="all included media were inspected")
    draft.add_argument("--observe", choices=OBSERVATIONS, action="append", help="visible media feature")
    draft.add_argument("--signal", choices=SIGNALS, action="append", help="repeat for each observed feature")
    command("memory", "refresh both local agent guides and show coverage and recent tasks")
