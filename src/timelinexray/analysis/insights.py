"""Interpret traced additive terms at a pin. Keep inferred tests separate from facts."""

from __future__ import annotations

from .proofs import PROOFS
from .rules import _locate
from .source import WEIGHTS, Source

SCOPE = ("Directions apply to a positive model input at the public base default, holding "
         "other terms fixed. Reply and dwell can have candidate adjustments. Other scoring "
         "modes, eligibility and live settings can change the outcome. Never multiply event "
         "counts by these values or interpret them as reach.")
NETWORK = ("Six in-network terms cover favorite, dwell, large dwell, large favorite, repost "
           "and favorite-or-repost. Their helper requires an in-network candidate. All six "
           "VM defaults and Home bindings are zero here. No automatic bonus follows.")
_NETWORK_CHECKS = ("in_gate", "in_route", "in_product", "in_terms", "in_defaults", "in_binding", "in_home")


def network_terms(source: Source) -> list:
    source.load([PROOFS[name][0] for name in _NETWORK_CHECKS])
    spans = [_locate(source, name) for name in _NETWORK_CHECKS]
    return spans if all(spans) else []


def _direction(value: float) -> str:
    return "positive" if value > 0 else "negative" if value < 0 else "zero"


def _movement(previous: float, current: float) -> str:
    if current == previous:
        return "unchanged"
    if not current:
        return "base contribution now zero"
    if not previous:
        return "base contribution now " + _direction(current)
    if (previous < 0) != (current < 0):
        return "sign reversed to " + _direction(current)
    if current > 0:
        return "stronger positive contribution" if current > previous else "weaker positive contribution"
    return "stronger penalty" if current < previous else "weaker penalty"


def interpret(source: Source, before: Source | None = None) -> dict:
    groups = {k: [] for k in ("positive", "negative", "zero", "unresolved")}
    readings = {}
    moves = []
    for name in WEIGHTS:
        source.check()
        left = before.weight(name) if before else None
        right = source.weight(name)
        if not right:
            groups["unresolved"].append(name)
            if left:
                moves.append(f"Recheck {name}. Its previous scoring path no longer verifies.")
            continue
        value = float(right.literal)
        direction = _direction(value)
        groups[direction].append(name)
        state = "snapshot"
        if left:
            state = _movement(float(left.literal), value)
            if state != "unchanged":
                moves.append(f"{name} ({left.literal} to {right.literal}) — {state}.")
        elif before:
            state = "newly verified"
            moves.append(f"{name} is now traceable with a {direction} default. Prior contribution unknown.")
        readings[name] = dict(default=right.literal, previous=left.literal if left else None,
                              direction=direction, movement=state)
    network = network_terms(source)
    prior = network_terms(before) if before else []
    if before and bool(network) != bool(prior):
        moves.append("The six in-network terms can now be verified at zero." if network else
                     "Recheck the six in-network terms. Their zero-default explanation no longer verifies.")
    ideas = []
    if "share" in groups["positive"] and "report" in groups["negative"]:
        ideas.append("Test a useful, specific takeaway against a vague promise. "
                     "A positive share term can coexist with a negative report term.")
    if "dwell" in groups["positive"] and "not_dwelled" in groups["negative"]:
        ideas.append("Compare two openings with the same subject. Let one reveal the subject sooner "
                     "and retain a detail worth reading twice. Check both attention and early exits.")
    if "video_open" in groups["zero"] and "post_video" in groups["positive"]:
        ideas.append("Keep video opens separate from the post-video prediction. "
                     "A zero opening coefficient alone gives no reason to abandon video.")
    return dict(directions=groups, terms=readings, movements=moves, experiments=ideas,
                conditional=NETWORK if network else None, scope=SCOPE,
                conditional_evidence=source.evidence(network))


def overview(info: dict) -> str:
    groups = info["directions"]
    if not info["terms"]:
        return "No complete ranking paths verified. Withhold conclusions about direction."
    lines = ["Public additive terms for a positive model input at base defaults."]
    for group, label in (("positive", "Adds"), ("negative", "Subtracts"), ("zero", "Zero at base"),
                         ("unresolved", "Unverified")):
        if groups[group]:
            lines.append(label + " — " + ", ".join(k.replace("_", " ") for k in groups[group]) + ".")
    if info["conditional"]:
        lines.append(info["conditional"])
    if info["experiments"]:
        lines.append("Editorial experiment — " + info["experiments"][0])
    return " ".join(lines)


def evidence(source: Source) -> list[dict]:
    spans = [span for name in WEIGHTS if (term := source.weight(name)) for span in term.spans]
    return source.evidence(spans + network_terms(source))
