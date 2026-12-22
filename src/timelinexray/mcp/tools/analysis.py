"""Read-only analysis for a host that can inspect its own attachments."""

from __future__ import annotations

from ...analysis.answer import MAX_QUESTION, ask
from ...analysis.score import AUDIENCES, LIMIT, MEDIA, OBSERVATIONS, SIGNALS, score
from ...analysis.source import Source
from ...digest.update import state_path
from .. import schema as S
from ..context import ToolContext
from .base import Registry, Tool, ToolResult

OPTIONS = {"commit": S.COMMIT_FULL, "details": {"type": "boolean"}}
REF = S.obj({
    "commit": S.COMMIT_FULL, "path": S.string(4096), "start_line": S.LINE, "end_line": S.LINE,
    "span_sha256": S.SHA256, "blob_oid": S.OID, "url": S.nullable(S.string(16384)),
})
COMMON = {"commit": S.COMMIT_FULL, "notice": S.string(500, min_length=0), "evidence": S.array(REF, 32)}
RATING = S.nullable({"type": "number", "minimum": 0, "maximum": 10})
CUE = S.obj({
    "cue": S.string(50), "points": {"type": "number", "minimum": -6, "maximum": 1.5},
    "reason": S.string(500), "origin": S.string(40), "basis": S.string(40), "signal": S.string(60),
})


def _source(ctx: ToolContext, args: dict) -> Source:
    ctx.guard.inside(state_path(ctx.store), "the update state")
    ctx.guard.inside(ctx.index.path, "the index database")
    return Source(ctx.store, args.get("commit"), check=ctx.check_deadline, guard_pin=ctx.pin)


def _result(data: dict, args: dict) -> ToolResult:
    if not args.get("details"):
        data["evidence"] = []
    trim = len(data["evidence"]) > 32
    data["evidence"] = data["evidence"][:32]
    return ToolResult(data, commit=data["commit"], source_text=bool(data["evidence"] or "answer" in data),
                      truncated=trim, warnings=["TRUNCATED to 32 references. Use the CLI for all."] if trim else [])


def _ask(ctx: ToolContext, args: dict) -> ToolResult:
    source = _source(ctx, args)
    before = source.previous(args["since"]) if "since" in args else None
    return _result(ask(source, args["question"], before), args)


def _score(ctx: ToolContext, args: dict) -> ToolResult:
    fields = {k: v for k, v in args.items() if k not in OPTIONS}
    return _result(score(_source(ctx, args), **fields), args)


def register(registry: Registry) -> None:
    registry.add(Tool(
        name="ask_algorithm", title="Ask about the algorithm",
        description="Ranking, visibility or changes at the accepted local pin. Optional since for a diff, "
                    "details for evidence. Answer briefly in the user's language. Keep unknowns explicit.",
        input_schema=S.obj({**OPTIONS, "question": S.string(MAX_QUESTION), "since": S.COMMIT_FULL},
                           required=["question"]),
        data_schema=S.obj({**COMMON, "previous": S.nullable(S.COMMIT_FULL), "topic": S.string(30),
                           "answer": S.string(8192), "limitation": S.string(1024),
                           "status": S.string(32), "evidence_class": S.string(32)}),
        handler=_ask,
    ))
    registry.add(Tool(
        name="score_post", title="Rate a draft out of ten",
        description="Editorial potential and risk. Inspect all attachments yourself. Set media, reviewed "
                    "and observations. Add editorial signals. Use text for the draft only. No files or URLs "
                    "are opened. Show the score, main reason and one edit. Repeat per variant. "
                    "Use details for evidence. No live reach prediction.",
        input_schema=S.obj({
            **OPTIONS, "text": S.string(LIMIT, min_length=0),
            "media": {"type": "string", "enum": list(MEDIA)},
            "audience": {"type": "string", "enum": list(AUDIENCES)},
            "reviewed": {"type": "boolean", "description": "All included media inspected"},
            "observations": S.array({"type": "string", "enum": list(OBSERVATIONS)}, 40),
            "signals": S.array({"type": "string", "enum": list(SIGNALS)}, 40),
        }, required=[]),
        data_schema=S.obj({**COMMON, "score": RATING, "potential": RATING, "rubric": S.string(40),
                           "verdict": S.string(50), "action": S.string(500), "media": S.string(40),
                           "audience": S.string(40), "factors": S.array(CUE, 10),
                           "limitations": S.array(S.string(500), 10)}),
        handler=_score,
    ))
