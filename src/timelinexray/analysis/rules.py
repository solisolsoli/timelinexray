"""Connect a rule to its use. Every clause needs all of its evidence, at one pin."""

from __future__ import annotations

from dataclasses import dataclass

from ..span import SpanRead
from .proofs import PROOFS
from .source import Source


@dataclass(frozen=True)
class Rule:
    key: str
    statement: str
    requires: tuple[str, ...]


RULES = (
    Rule("home", "Home can blur a high-precision nudity label for non-authors whose "
         "settings disallow sensitive media. Post date affects the warning.",
         ("blur", "blur_list", "home")),
    Rule("home", "The published media rules include a sensitive or nudity warning for "
         "a high-precision label, with the warning type depending on the post date.",
         ("old_blur", "old_list")),
    Rule("recommendations", "Home recommendations can exclude a post carrying the "
         "high-precision NSFW label for viewers other than the author.",
         ("high", "oon")),
    Rule("soft", "A configurable For You filter can remove out-of-network posts marked "
         "Soft NSFW for certain viewers. It checks consumption history and excludes topic requests.",
         ("soft", "pipeline")),
    Rule("violence", "A high-precision violence label can trigger a Home warning or "
         "exclusion from Home recommendations. The two rules have different conditions.",
         ("graphic", "graphic_drop", "blur_list", "home", "oon")),
    Rule("violence", "The media rules include a violence warning tied to a high-precision label.",
         ("old_gore", "old_list")),
    Rule("search", "Safe search defaults on if viewer identity or preference is absent. "
         "An identified viewer's explicit preference applies. The scoped rules skip "
         "author-only searches and can hide labeled media from other viewers.",
         ("identity", "pref", "viewer", "active", "nsfw", "post", "tabs")),
    Rule("search_violence", "Top, Photos and Videos include an extra violence-topic check. "
         "Latest still includes the common high-precision violence rule.",
         ("violence", "tabs", "post", "active")),
    Rule("spam", "A high-recall spam label can remove a post from search for non-authors.",
         ("spam", "post", "tabs")),
    Rule("spam", "The visibility code defines a drop for a high-recall spam label.",
         ("old_spam",)),
    Rule("copy", "For searches outside a single author, a copypasta label can exclude "
         "the post for everyone in Top, Photos and Videos, and for non-followers in Latest.",
         ("copy", "tabs")),
    Rule("video", "The overlay check can sample eligible videos from a post, quote or "
         "embedded card. Its pipeline includes a separate adult-content check. Sampling "
         "does not establish the sensitivity threshold for still images.",
         ("media", "sample", "overlay")),
    Rule("seen", "The feed checks related post IDs against viewing history. Cross-account "
         "checks have configurable in-network exceptions. This does not prove image matching.",
         ("seen", "seen_use")),
    Rule("seen", "The feed checks related post IDs against viewing history, including Bloom filters.",
         ("old_seen", "old_seen_use")),
)


# A changed group must match its complete reviewed chain. Never combine an
# earlier search condition with a new registration just because both exist.
_REPLACED = {name.removesuffix("_v2") for name in PROOFS if name.endswith("_v2")}
_SEARCH = ("Safe search defaults on if viewer identity or preference is absent. "
           "The post-label helper can hide matching posts from non-authors who use safe search. "
           "That helper has no exception for queries limited to one author.")
RULES += tuple(
    Rule(rule.key, _SEARCH if rule.key == "search" else rule.statement,
         tuple(f"{name}_v2" if name in _REPLACED else name for name in rule.requires))
    for rule in RULES if _REPLACED.intersection(rule.requires)
)


def _locate(source: Source, name: str) -> SpanRead | None:
    path, anchor, offset, count, digest = PROOFS[name]
    lines = source.text(path).split("\n")
    matches = []
    for number, line in enumerate(lines, 1):
        if anchor not in line:
            continue
        first = number - offset
        last = first + count - 1
        if first < 1 or last > len(lines) - int(lines[-1] == ""):
            continue
        span = source.span(path, first, last)
        if span.sha256 == digest:
            matches.append(span)
    return matches[0] if len(matches) == 1 else None


def verified(source: Source, topics: set[str]) -> dict[str, tuple[str, list[SpanRead]]]:
    selected = [r for r in RULES if r.key in topics]
    needed = sorted({name for r in selected for name in r.requires})
    source.load([PROOFS[name][0] for name in needed])
    proof = {name: _locate(source, name) for name in needed}
    answers = {}
    for rule in selected:
        spans = [proof[key] for key in rule.requires if proof[key] is not None]
        if len(spans) == len(rule.requires):
            answers[rule.key] = rule.statement, spans
    return answers
