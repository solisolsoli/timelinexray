"""Compare a draft with observed publishing habits. No network or persistent profiles."""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from dataclasses import dataclass
from statistics import median

from ..errors import InvalidInput
from .score import LIMIT, MEDIA, fold, score
from .source import Source

QUESTION = "Which X account will publish this? Share its @handle or public profile URL."
COLLECT = ("Inspect the public profile and 20 to 40 recent original posts with the host. "
           "If unavailable, ask for examples or a CSV of authored posts. Never request credentials.")
SOURCES = ("public_profile", "examples", "csv")
MIN_POSTS = 5
MAX_POSTS = 40
MAX_TOPICS = 8
MAX_TOPIC = 48
_HANDLE = re.compile(r"(?:@|https://(?:(?:www|mobile)\.)?(?:x|twitter)\.com/)?"
                     r"([a-z0-9_]{1,15})/?", re.ASCII | re.I)
_RESERVED = {"home", "explore", "search", "settings", "messages", "i", "intent", "share",
             "notifications", "compose", "login", "signup", "hashtag"}
_LINK = re.compile(r"https?://\S+", re.I)
_STOP = set("about after again also and are been before but can could did for from have here how "
            "into its just like more now our out over than that the their then there these they this "
            "those was were what when where which who will with would you your bir gibi icin daha "
            "olan ama ile kadar cok yok nasil her degil birsey sonra".split())


def _digest(value: str) -> bytes:
    return hashlib.sha256(value.encode("utf-8")).digest()


def account_key(account: str) -> bytes:
    match = _HANDLE.fullmatch(account.strip())
    if (not match or match[1].lower() in _RESERVED
            or (account.strip().endswith("/") and "://" not in account)):
        raise InvalidInput("Supply an X handle or a direct HTTPS profile URL without parameters.")
    return _digest(match[1].lower())


def _words(text: str) -> set[bytes]:
    plain = re.sub(r"(?<!\w)@\w+", "", fold(text))
    return {_digest(word) for word in re.findall(r"\b[^\W\d_]{3,40}\b", plain) if word not in _STOP}


def _labels(topics: list[str]) -> set[bytes]:
    if len(topics) > MAX_TOPICS:
        raise InvalidInput("Use at most eight short topic labels.")
    labels = set()
    for topic in topics:
        label = " ".join(fold(topic).split())
        if not label or len(topic) > MAX_TOPIC:
            raise InvalidInput("Use nonempty topic labels of at most 48 characters.")
        labels.add(_digest(label))
    return labels


def _style(text: str) -> tuple[bool, ...]:
    return ("?" in text or "？" in text, bool(_LINK.search(text)), "\n" in text.strip(),
            bool(re.search(r"(?<!\w)#\w+", text)), bool(re.search(r"[\U0001f300-\U0001faff]", text)))


@dataclass(frozen=True)
class Profile:
    publisher: bytes
    origin: str
    size: int
    excluded: int
    formats: Counter[str]
    lengths: tuple[int, ...]
    styles: tuple[float, ...]
    terms: Counter[bytes]
    topics: Counter[bytes]
    labeled: int
    bio_terms: frozenset[bytes]


def build_profile(account: str, posts: list[dict], origin: str, bio: str = "") -> Profile:
    """The host attests authorship when a row has no author. Count a term once per post."""
    publisher = account_key(account)
    if origin not in SOURCES or len(posts) > MAX_POSTS or len(bio) > 500:
        raise InvalidInput("Supply a known source, a short bio and up to 40 posts.")
    formats: Counter[str] = Counter()
    terms: Counter[bytes] = Counter()
    topics: Counter[bytes] = Counter()
    lengths, styles = [], []
    ids, unique = set(), set()
    labeled = 0
    for post in posts:
        text = post.get("text", "").strip()
        media = post.get("media")
        if len(text) > LIMIT or (media is not None and media not in MEDIA):
            raise InvalidInput("Invalid example length or media format.")
        if "author" in post and account_key(post["author"]) != publisher:
            continue
        if post.get("kind", "original") != "original" or re.match(r"^(?:RT\s+)?@\w+", text, re.I):
            continue
        labels = _labels(post.get("topics", []))
        body = _LINK.sub("", text).strip()
        identity = " ".join(fold(body).split())
        post_id = post.get("id", "").strip()
        if not identity and not (labels and media and media != "none" and post_id):
            continue
        key = ("caption", identity) if identity else ("media", post_id)
        if key in unique or (post_id and post_id in ids):
            continue
        unique.add(key)
        if post_id:
            ids.add(post_id)
        if media is not None:
            formats[media] += 1
        if body:
            lengths.append(len(body))
            styles.append(_style(text))
            terms.update(_words(body))
        if labels:
            labeled += 1
            topics.update(labels)
    # Retain only aggregate features. A bio can corroborate a recurring theme,
    # but cannot create one without independent examples.
    recurring = Counter({k: v for k, v in terms.items() if v >= 2})
    labels = Counter({k: v for k, v in topics.items() if v >= 2})
    return Profile(publisher, origin, len(unique), len(posts) - len(unique), formats, tuple(sorted(lengths)),
                   tuple(sum(column) / len(styles) for column in zip(*styles)), recurring, labels,
                   labeled, frozenset(_words(_LINK.sub("", bio)).intersection(recurring)))


def _support(size: int) -> tuple[str, float]:
    if size >= 20:
        return "broad", 0.35
    if size >= 10:
        return "moderate", 0.25
    return ("limited", 0.15) if size >= MIN_POSTS else ("insufficient", 0.0)


def summary(account: str | None, profile: Profile | None) -> dict:
    result = dict(status="needs_account", sample_size=0, excluded=0, source=None,
                  confidence="insufficient", typical_media=None, median_chars=None, action=QUESTION)
    if account is None:
        return result
    publisher = account_key(account)
    if profile is None or profile.publisher != publisher:
        return dict(result, status="needs_posts", action=COLLECT)
    result.update(source=profile.origin, sample_size=profile.size, excluded=profile.excluded)
    if profile.size < MIN_POSTS:
        return dict(result, status="needs_posts",
                    action="Collect at least five distinct original posts by the publisher. " + COLLECT)
    if len(profile.lengths) >= MIN_POSTS:
        result["median_chars"] = round(median(profile.lengths))
    if profile.formats.total() >= MIN_POSTS:
        top, count = profile.formats.most_common(1)[0]
        if count * 2 > profile.formats.total():
            result["typical_media"] = top
    return dict(result, status="ready", confidence=_support(profile.size)[0],
                action="Score the draft with the same account and consistent topic labels.")


def _affinity(keys: set[bytes], counts: Counter[bytes], size: int,
              bio: frozenset[bytes] = frozenset()) -> float:
    """Up to two distinct matches. Rare matches contribute less than recurring ones."""
    strengths = sorted((min(1.0, (counts[key] + int(key in bio)) / max(2, size * 0.4))
                        for key in keys), reverse=True)
    return 10 * sum(strengths[:2]) / min(2, len(strengths))


def measure(profile: Profile, text: str, media: str, labels: set[bytes]) -> dict:
    body = _LINK.sub("", text).strip()
    dims: dict[str, float] = {}
    weights = {"topics": 0.5, "format": 0.25, "length": 0.15, "style": 0.1}
    n = len(profile.lengths)
    m = profile.formats.total()
    # Use the number of observations behind each dimension, never the number
    # of rows submitted. A sparse sample cannot buy a large coefficient.
    supports = []
    terms = _words(body)
    if labels and profile.labeled >= MIN_POSTS and profile.topics:
        dims["topics"] = _affinity(labels, profile.topics, profile.labeled)
        supports.append(profile.labeled)
    elif terms and n >= MIN_POSTS and profile.terms:
        dims["topics"] = _affinity(terms, profile.terms, n, profile.bio_terms)
        supports.append(n)
    if m >= MIN_POSTS:
        dims["format"] = 10 * profile.formats[media] / max(profile.formats.values())
        supports.append(m)
    if body and n >= MIN_POSTS:
        mid = median(profile.lengths)
        dims["length"] = 10 * min(len(body), mid) / max(len(body), mid)
        dims["style"] = 10 * (1 - sum(abs(int(bit) - rate) for bit, rate in
                                     zip(_style(text), profile.styles)) / len(profile.styles))
        supports.append(n)
    if len(dims) < 2 or not ({"topics", "format"} & dims.keys()):
        return dict(status="needs_context", action="Add comparable topics, known media formats or caption examples.",
                    confidence="insufficient")
    coverage = sum(weights[k] for k in dims)
    value = sum(weights[k] * v for k, v in dims.items()) / coverage
    confidence, weight = _support(min(supports))
    if "topics" not in dims:
        confidence, weight = "limited", 0.15
    weakest = min(dims, key=dims.get)
    strongest = max(dims, key=dims.get)
    actions = {
        "topics": "Connect the subject to a recurring theme if the connection is genuine.",
        "format": "Compare with a version in the usual media format.",
        "length": f"Try a caption near the sample median of {round(median(profile.lengths)) if n else 0} characters.",
        "style": "Compare the use of questions, links, line breaks, hashtags and emoji.",
    }
    action = actions[weakest] if dims[weakest] < 7 else "Keep the strongest match and compare one variation."
    return dict(status="scored", score=round(value, 2), confidence=confidence, weight=weight,
                dimensions={k: round(v, 2) for k, v in dims.items()},
                reason=f"Closest match by {strongest} ({dims[strongest]:.1f}/10).", action=action)


def evaluate(source: Source, *, account: str | None = None, profile: Profile | None = None,
             topics: list[str] | None = None, **draft) -> dict:
    """Keep the legacy rating intact. Apply every original risk after blending strengths."""
    result = score(source, **draft)
    fit = dict(summary(account, profile), score=None, weight=0.0, dimensions={}, reason="")
    result.update(algorithm_score=result["score"], account_fit=fit, combined_score=None)
    labels = _labels(topics or [])
    if fit["status"] != "ready" or profile is None:
        return result
    if result["score"] is None:
        fit.update(status="needs_context", action=result["action"])
        return result
    fit.update(measure(profile, draft.get("text", ""), result["media"], labels))
    if fit["score"] is None:
        return result
    result["limitations"].append("Account similarity describes publishing habits only. It cannot predict response.")
    factors = result["factors"]
    base = result["potential"] - sum(f["points"] for f in factors if f["cue"] == "audience_fit")
    penalties = sum(f["points"] for f in factors if f["points"] < 0)
    weighted = (1 - fit["weight"]) * base + fit["weight"] * fit["score"] + penalties
    ceiling = result["score"] if penalties else 10
    result["combined_score"] = round(max(0, min(ceiling, weighted)), 2)
    return result
