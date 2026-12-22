"""A local editorial rubric. Points are project choices, never X coefficients."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from ..errors import InvalidInput
from .rules import verified
from .source import Source

MEDIA = ("none", "photo", "carousel", "video", "quote_video", "card_video")
AUDIENCES = ("discovery", "followers", "search")
LIMIT = 12000
RUBRIC = "editorial-1"
NOTICE = "Editorial estimate only. X supplies neither this rating nor a reach forecast."


@dataclass(frozen=True)
class Cue:
    group: str
    points: float
    signal: str
    reason: str
    action: str


# Within a group use the strongest cue. Repeating bait or stacking keywords
# must not earn points. Only an intact, positive public term unlocks a bonus.
CUES = {
    "clear_focus": Cue("attention", 1, "dwell", "The subject reads at a glance.",
                       "Lead with a single recognizable subject."),
    "second_read": Cue("depth", 1.5, "dwell", "A second look reveals another meaning.",
                       "Keep the detail that rewards a second look."),
    "rewatch": Cue("depth", 1.5, "dwell", "The sequence rewards replay.",
                   "Keep the visual payoff in the sequence."),
    "useful": Cue("share", 1, "share", "There is a concrete takeaway worth sending on.",
                  "Include a usable detail."),
    "emotional_pull": Cue("share", 1, "retweet", "The moment gives someone a reason to share.",
                          "Keep the gesture that carries the feeling."),
    "original_angle": Cue("response", 1, "quote", "A distinct angle invites a response.",
                          "Show what changes the usual reading."),
    "conversation": Cue("response", 0.75, "reply", "There is a specific point to discuss.",
                        "Invite a specific response."),
    "audience_fit": Cue("fit", 0.5, "favorite", "A clear fit for the intended audience.",
                        "Keep the reference your audience recognizes."),
    "specific_detail": Cue("attention", 0.5, "dwell", "The opening names a concrete detail.",
                           "Move the detail into the opening."),
    "contrast": Cue("depth", 0.75, "dwell", "The text sets up a comparison.",
                    "Make the difference easy to see."),
    "steps": Cue("share", 0.5, "share", "The draft gives readers a sequence to try.",
                 "Keep the steps in a usable order."),
    "unclear": Cue("attention", -1, "not_interested", "The point is hard to find.",
                   "Lead with the one detail a reader should remember."),
    "misleading": Cue("trust", -3, "report", "The opening promises something the post does not deliver.",
                      "Make the opening match the evidence."),
    "reaction_bait": Cue("trust", -1.5, "not_interested", "The request for engagement crowds out the idea.",
                           "Replace the engagement request with the actual observation."),
    "repetition": Cue("trust", -1, "mute_author", "Repeated text makes the point harder to read.",
                      "Keep one version of the repeated line."),
    "copy_spam": Cue("trust", -2.5, "mute_author", "The supplied observation flags copied spam.",
                     "Remove the repeated solicitation and add original context."),
    "suggestive": Cue("media", -1, "soft", "Suggestive framing may narrow discovery.",
                      "Check the framing and audience context before deciding."),
    "nudity": Cue("media", -3, "home", "Visible nudity may warrant a content warning.",
                  "Check whether the image needs a sensitive-media label."),
    "explicit": Cue("media", -5, "home", "Explicit content raises a substantial distribution risk.",
                    "Check the applicable content policy and label before posting."),
    "graphic_violence": Cue("media", -4, "violence", "Graphic injury may trigger a warning or exclusion.",
                            "Check the need for a graphic-content warning."),
}
# Literal observations from a person or a vision-capable host. The engine,
# rather than the caller, chooses the risk level. A red background is no signal.
VISUAL_FEATURES = {
    "intimate_framing": "suggestive", "exposed_intimate_area": "nudity",
    "sexual_activity": "explicit", "graphic_injury": "graphic_violence",
}
OBSERVATIONS = (*VISUAL_FEATURES, "uncertain", "none_seen")
VISUAL = {"nudity", "graphic_violence", "suggestive", "explicit", "rewatch"}
SIGNALS = tuple(CUES)
BAIT = re.compile(
    r"\b(?:like and (?:share|retweet|follow|repost)|follow for follow|rt if you agree|"
    r"(?:retweet|repost) to win|begeniye begeni|takibe takip|begen ve (?:paylas|takip et))\b"
)
COMPARISON = re.compile(r"\b(before\b.{1,140}\bafter|once\b.{1,140}\bsonra|"
                        r"from \d+.{1,40}\bto \d+|versus|vs|oysa|unlike)\b")
DIRECT = re.compile(r"\b(how|why|which|what|where|would|can|nasil|neden|hangi|nerede|sizce|ne)\b")


def fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold().replace("\u0131", "i"))
                   if not unicodedata.combining(c))


def text_cues(text: str) -> set[str]:
    """Conservative structural hints only. Never label an image from its caption."""
    clean = re.sub(r"https?://\S+|(?<!\w)[@#]\w+", " ", fold(text))
    lines = [" ".join(line.split()) for line in clean.splitlines() if line.strip()]
    plain = " ".join(lines)
    words = re.findall(r"\b\w{2,}\b", plain)
    found = set()
    if BAIT.search(plain) and not re.search(r"\b(no|never|avoid|dont|don't|not)\b.{0,25}" +
                                           BAIT.pattern, plain):
        found.add("reaction_bait")
    if len([s for s in lines if len(s) >= 12]) > len({s for s in lines if len(s) >= 12}):
        found.add("repetition")
    if len(set(words)) >= 6:
        if re.search(r"\b\d+(?:[.,]\d+)?\s*(?:years?|days?|hours?|minutes?|seconds?|"
                     r"yil|gun|saat|dakika|saniye|cm|km|mm|kg|%)", plain[:140]):
            found.add("specific_detail")
        if (re.search(r"\b(first|ilk olarak|once)\b.{5,180}\b(then|next|sonra|ardindan)\b", plain)
                and re.search(r"\b(add|press|select|open|set|mix|turn|ekle|bas|sec|ac|ayarla|karistir)\b", plain)):
            found.add("steps")
        if COMPARISON.search(plain):
            found.add("contrast")
        if "?" in plain and DIRECT.search(plain) and "reaction_bait" not in found:
            found.add("conversation")
    return found


def score(source: Source, *, text: str = "", media: str = "none", reviewed: bool = False,
          signals: list[str] | None = None, observations: list[str] | None = None,
          audience: str = "discovery") -> dict:
    if media not in MEDIA or audience not in AUDIENCES:
        raise InvalidInput("Unknown media type or audience.")
    if not isinstance(text, str) or len(text) > LIMIT:
        raise InvalidInput("Use a single draft of at most 12000 characters.")
    supplied = set(signals or ())
    seen = set(observations or ())
    if seen.difference(OBSERVATIONS) or (seen and media == "none"):
        raise InvalidInput("Use documented observations with a media type.")
    if "none_seen" in seen and (len(seen) > 1 or supplied & (VISUAL - {"rewatch"})):
        raise InvalidInput("Resolve contradictory media observations.")
    detected_visual = {VISUAL_FEATURES[k] for k in seen if k in VISUAL_FEATURES}
    if supplied.difference(CUES) or not isinstance(reviewed, bool):
        raise InvalidInput("Use documented observations and a boolean review flag.")
    if media == "none" and (reviewed or supplied & VISUAL):
        raise InvalidInput("Visual observations require a media type.")
    if "rewatch" in supplied and "video" not in media:
        raise InvalidInput("Replay requires video.")
    if supplied & VISUAL and not reviewed:
        raise InvalidInput("Inspect the media before supplying visual observations.")
    if "unclear" in supplied and "clear_focus" in supplied:
        raise InvalidInput("Resolve the conflicting focus observations.")
    if not text.strip() and media == "none" and not supplied:
        raise InvalidInput("Provide a draft, reviewed observations or a media type.")
    result = dict(commit=source.commit, rubric=RUBRIC, media=media, audience=audience,
                  score=None, potential=None, verdict="needs_context", factors=[], evidence=[],
                  action="", limitations=[NOTICE], notice=source.notice)
    if media != "none" and (not reviewed or "uncertain" in seen):
        result["action"] = "Inspect every attachment first. A caption cannot establish visual safety."
        return result
    if not supplied and not text.strip() and not detected_visual:
        result["action"] = "Describe at least one observed strength or risk."
        return result

    detected = text_cues(text)
    cues = supplied | detected | detected_visual
    if "unclear" in cues:
        cues -= {"specific_detail", "clear_focus"}
    if "reaction_bait" in cues:
        cues.discard("conversation")
    winners: dict[str, str] = {}
    missing = False
    for name in sorted(cues):
        cue = CUES[name]
        if cue.points > 0:
            term = source.weight(cue.signal)
            if not term or float(term.literal) <= 0:
                missing = True
                continue
        prev = winners.get(cue.group)
        if prev is None or abs(CUES[prev].points) < abs(cue.points):
            winners[cue.group] = name

    # Do not infer content severity from words, or equate observed features with labels.
    topics = set()
    if "media" in winners:
        topics.add(CUES[winners["media"]].signal)
        if audience == "search":
            topics.add("search_violence" if winners["media"] == "graphic_violence" else "search")
        if audience == "discovery" and winners["media"] in ("nudity", "explicit"):
            topics.add("recommendations")
    if "copy_spam" in cues:
        topics.add("copy")
    checks = verified(source, topics)
    spans = [span for _, proof in checks.values() for span in proof]
    if topics - checks.keys():
        result["limitations"].append("Some visibility rules are unconfirmed at this pin. "
                                     "Any related caution is editorial only.")
    if media != "none":
        if len(cues & (VISUAL - {"rewatch"})) > 1:
            result["limitations"].append("Several risks observed. Only the strongest media penalty counts.")
        result["limitations"].append("Visual observations supplied by the caller. No platform label inferred.")
    elif not supplied:
        result["limitations"].append("Text-only cues. Audience fit and visual quality are unknown.")
    # Require a working source trace even for a baseline. No evidence-free 10/10.
    reference = source.weight("dwell") or source.weight("favorite")
    if not reference or float(reference.literal) <= 0:
        result["action"] = "No verified ranking trace at this pin. Inspect the updated scorer before rating."
        return result
    spans.extend(reference.spans)
    for group, name in sorted(winners.items()):
        cue = CUES[name]
        points = cue.points
        basis = "editorial"
        if group == "media":
            if cue.signal in checks:
                basis = "conditional rule"
            if audience == "discovery" and cue.signal in checks and "recommendations" in checks:
                points -= 0.5
            if (audience == "search" and cue.signal in checks and name != "suggestive" and
                    ("search" in checks or "search_violence" in checks)):
                points -= 0.5
        else:
            trace = source.weight(cue.signal)
            if trace:
                spans.extend(trace.spans)
            if trace and float(trace.literal) * points > 0:
                basis = "public term"
        result["factors"].append(dict(cue=name, points=points, reason=cue.reason,
                                      origin="visual observation" if name in detected_visual else
                                      "observed" if name in supplied else "text heuristic",
                                      basis=basis, signal=cue.signal))
    if missing:
        result["limitations"].append("A positive cue was withheld because its public term changed or is missing.")
    factors = result["factors"]
    positive = sum(f["points"] for f in factors if f["points"] > 0)
    negative = sum(f["points"] for f in factors if f["points"] < 0)
    potential = 5 + positive
    total = max(0, min(10, potential + negative))
    strongest = min(factors, key=lambda f: f["points"]) if negative else None
    if not factors:
        result["limitations"].append("No distinguishing evidence. Five is a starting point only.")
    if strongest:
        action = CUES[strongest["cue"]].action
    elif not factors:
        action = "Identify what stands out, who it is for and why someone might pass it on."
    elif "depth" not in winners:
        action = "Show the specific detail that changes the first impression."
    elif "share" not in winners:
        action = "Make the takeaway clear enough to pass on in one sentence."
    else:
        action = "Keep the strongest detail visible in the opening."
    result.update(score=total, potential=potential, action=action, evidence=source.evidence(spans),
                  verdict="review" if negative else "strong" if total >= 8 else
                  "promising" if total >= 6 else "limited_evidence")
    factors.sort(key=lambda f: (-abs(f["points"]), f["cue"]))
    return result
