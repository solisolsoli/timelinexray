"""Rebuild a small comparison from immutable endpoints. No fetch, index or LLM."""

from __future__ import annotations

from collections import Counter

from ..errors import InvalidInput
from .insights import interpret, overview
from .rules import RULES, verified
from .source import Source, WEIGHTS

# Broad path coverage is deliberately separate from the narrower proof checks.
AREAS = (
    ("visibility", ("visibility-filtering", "abuse-enforcement-service/", "safety-label")),
    ("media", ("grox/", "pnsfwmedia/", "home-mixer/filters/video")),
    ("ranking", ("xai-value-model/", "vm-ranker/", "home-mixer/scorers/")),
    ("recommendations", ("home-mixer/", "phoenix/", "thunder/")),
)


def _area(path: str) -> str:
    if "test" in path.split("/") or path.endswith(("_test.rs", "_tests.rs", "_test.py")):
        return "tests"
    return next((area for area, roots in AREAS if path.startswith(roots)), "other")


def compare(before: Source, after: Source) -> dict:
    if before.pin.upstream_url != after.pin.upstream_url:
        raise InvalidInput("Choose two commits of the same upstream.")
    old = {e.path: e.oid for e in before.manifest.entries}
    new = {e.path: e.oid for e in after.manifest.entries}
    paths = [path for path in old.keys() | new.keys() if old.get(path) != new.get(path)]
    areas = dict(sorted(Counter(map(_area, paths)).items()))
    changes = []
    spans = []
    for signal, name in WEIGHTS.items():
        after.check()
        left, right = before.weight(signal), after.weight(signal)
        if left and right and float(left.literal) != float(right.literal):
            changes.append(f"{name} {left.literal} → {right.literal}")
            spans.extend([left.spans[0], right.spans[0]])
        elif bool(left) != bool(right):
            changes.append(name + (" trace available" if right else " trace needs review"))
            spans.append((right or left).spans[0])
    topics = {rule.key for rule in RULES}
    previous, current = verified(before, topics), verified(after, topics)
    hold = sorted(previous.keys() - current.keys())
    added = sorted(current.keys() - previous.keys())
    revised = sorted(k for k in previous.keys() & current.keys()
                     if previous[k][0] != current[k][0])
    for key in added + revised + hold:
        for checks in (previous, current):
            if key in checks:
                spans.extend(checks[key][1])
    info = interpret(after, before)
    info["rules"] = {key: dict(previous=previous[key][0] if key in previous else None,
                                current=current[key][0] if key in current else None)
                     for key in sorted(set(added + revised + hold))}
    return dict(previous=before.commit, head=after.commit, changed_files=len(paths), areas=areas,
                interpretation=info,
                weight_changes=changes, review=hold, available=added, revised=revised,
                evidence=after.evidence(spans), scope="Two snapshots. Public defaults only. "
                "Trace coverage is not a change in enforcement.")


def describe(delta: dict) -> str:
    if not delta["changed_files"]:
        return "No source file differences between these snapshots. " + overview(delta["interpretation"])
    counts = ", ".join(f"{k} {v}" for k, v in delta["areas"].items())
    lines = [f"{delta['changed_files']} changed paths ({counts})."]
    if delta["weight_changes"]:
        lines.append("Ranking traces (public defaults) — " +
                     ", ".join(delta["weight_changes"]) + ".")
    for field, intro in (("review", "Recheck before relying on"),
                         ("revised", "Changed explanation"),
                         ("available", "Now traceable")):
        if delta[field]:
            lines.append(intro + " — " + ", ".join(delta[field]) + ".")
    info = delta["interpretation"]
    if info["terms"] and not delta["weight_changes"]:
        lines.append(f"No default changed across {len(info['terms'])} verified additive terms.")
    lines.extend(info["movements"])
    for key in delta["revised"]:
        lines.append(info["rules"][key]["current"])
    lines.append(overview(info))
    return " ".join(lines)
